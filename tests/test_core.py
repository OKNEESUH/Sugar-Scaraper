"""Offline tests: no browser, no network, no Tk window.

Run with:  python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

os.environ.setdefault("SUGARSCRAPER_NO_REMOTE", "1")

from sugarscraper import (  # noqa: E402
    browser,
    cli,
    collect,
    download,
    remote,
    searches,
    store,
)


class KindParsing(unittest.TestCase):
    def test_link_kind(self) -> None:
        self.assertEqual(
            collect.kind_from_href("https://www.instagram.com/someone/reel/DgdAa94Rnv5/"),
            (collect.KIND_REEL, "DgdAa94Rnv5"),
        )
        self.assertEqual(
            collect.kind_from_href("https://www.instagram.com/someone/reels/DgdAa94Rnv5/"),
            (collect.KIND_REEL, "DgdAa94Rnv5"),
        )
        self.assertEqual(
            collect.kind_from_href("https://www.instagram.com/p/DfNS14Eksao/"),
            (collect.KIND_POST, "DfNS14Eksao"),
        )
        self.assertIsNone(collect.kind_from_href("https://www.instagram.com/someone/"))
        self.assertIsNone(collect.kind_from_href("https://example.com/p/abcdef/"))

    def test_product_type_kind(self) -> None:
        self.assertEqual(collect.kind_from_meta({"product_type": "clips"}), collect.KIND_REEL)
        self.assertEqual(collect.kind_from_meta({"product_type": "feed"}), collect.KIND_POST)
        self.assertEqual(
            collect.kind_from_meta({"product_type": "carousel_container"}), collect.KIND_POST
        )
        self.assertEqual(collect.kind_from_meta({"__typename": "GraphSidecar"}), collect.KIND_POST)
        self.assertEqual(collect.kind_from_meta({"is_video": False}), collect.KIND_POST)
        self.assertEqual(collect.kind_from_meta({"is_video": True}), collect.KIND_REEL)
        self.assertIsNone(collect.kind_from_meta({"code": "x"}))

    def test_record_shape(self) -> None:
        reel = collect.Reel("someone", "DgdAa94Rnv5", 1796229658, False, None, collect.KIND_REEL)
        post = collect.Reel("someone", "DfNS14Eksao", 1796140157, True, None, collect.KIND_POST)
        self.assertTrue(reel.url.endswith("/reel/DgdAa94Rnv5/"))
        self.assertTrue(post.url.endswith("/p/DfNS14Eksao/"))
        self.assertEqual(post.to_dict()["kind"], collect.KIND_POST)
        self.assertEqual(reel.to_dict()["kind"], collect.KIND_REEL)

    def test_shortcode_timestamp_survives(self) -> None:
        stamp = collect.timestamp_from_shortcode("DgdAa94Rnv5")
        self.assertIsNotNone(stamp)
        self.assertEqual(collect.parse_timestamp(stamp), stamp)


class ImageScanning(unittest.TestCase):
    PAGE = json.dumps(
        {
            "image_versions2": {
                "candidates": [
                    {"width": 640, "height": 640, "url": "https://cdn.example.com/a_640.jpg"},
                    {"width": 1440, "height": 1440, "url": "https://cdn.example.com/a_1440.jpg"},
                ]
            }
        }
    )

    def test_widest_candidate_wins(self) -> None:
        urls = download._scan_page_images(self.PAGE)
        self.assertEqual(urls, ["https://cdn.example.com/a_1440.jpg"])

    def test_shortcode_from_url(self) -> None:
        self.assertEqual(
            download.shortcode_from_url("https://www.instagram.com/p/DfNS14Eksao/?x=1"),
            "DfNS14Eksao",
        )
        self.assertIsNone(download.shortcode_from_url("https://example.com/nope/"))

    def test_filters_non_photo_urls(self) -> None:
        self.assertFalse(download._is_photo_url("https://scontent.cdninstagram.com/v/t51.2885-19/a.jpg"))
        self.assertFalse(download._is_photo_url("https://cdn.example.com/a.mp4"))
        self.assertTrue(download._is_photo_url("https://cdn.example.com/a.jpg"))


class Archive(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.env = {key: os.environ.get(key) for key in ("SUGARSCRAPER_HOME", "SUGARSCRAPER_DOWNLOADS")}
        os.environ["SUGARSCRAPER_HOME"] = str(self.home)
        os.environ["SUGARSCRAPER_DOWNLOADS"] = str(self.home / "downloads")
        import importlib

        import sugarscraper.browser as browser

        importlib.reload(browser)
        importlib.reload(store)

    def tearDown(self) -> None:
        for key, value in self.env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.tmp.cleanup()

    def test_save_and_merge(self) -> None:
        reels = [
            collect.Reel("someone", "AAAAAAAAAAA", 1700000000, False, None, collect.KIND_REEL),
            collect.Reel("someone", "BBBBBBBBBBB", 1700000001, False, None, collect.KIND_POST),
        ]
        store.save(reels, "someone")
        payload = store.load("someone")
        self.assertEqual(payload["count"], 2)
        self.assertEqual(store.shortcodes(payload), {"AAAAAAAAAAA", "BBBBBBBBBBB"})

        newer = [collect.Reel("someone", "CCCCCCCCCCC", 1700000002, False, None, collect.KIND_REEL)]
        store.save(newer, "someone", merge=True)
        merged = store.load("someone")
        self.assertEqual(merged["count"], 3)
        # newest first
        self.assertEqual(merged["reels"][0]["shortcode"], "CCCCCCCCCCC")
        self.assertEqual(merged["reels"][1]["kind"], collect.KIND_POST)

        store.save(reels, "someone")
        self.assertEqual(store.load("someone")["count"], 2)


class SweepPolicy(unittest.TestCase):
    """The posts sweep rule from the upstream architecture, in one place."""

    def test_reels_only_stops_at_known(self) -> None:
        stop, backfill = collect.plan_sweep(
            "someone", include_posts=False, stop_on_known=True
        )
        self.assertTrue(stop)
        self.assertFalse(backfill)

    def test_first_posts_sweep_backfills_once(self) -> None:
        stop, backfill = collect.plan_sweep(
            "someone", include_posts=True, stop_on_known=True
        )
        self.assertFalse(stop)
        self.assertTrue(backfill)

        collect.mark_posts_backfilled("someone")
        stop, backfill = collect.plan_sweep(
            "someone", include_posts=True, stop_on_known=True
        )
        self.assertTrue(stop)
        self.assertFalse(backfill)

    def test_posts_keeps_stopping_after_the_backfill(self) -> None:
        collect.mark_posts_backfilled("someone")
        stop, backfill = collect.plan_sweep(
            "someone", include_posts=True, stop_on_known=False
        )
        self.assertTrue(stop)
        self.assertFalse(backfill)


class CommandLine(unittest.TestCase):
    def test_download_formats(self) -> None:
        parser = cli.build_parser()
        for flag in ("--video", "--audio", "--images", "--both"):
            args = parser.parse_args(["download", "1", flag])
            self.assertTrue(getattr(args, flag[2:]))
            for other in ("video", "audio", "images", "both"):
                if other != flag[2:]:
                    self.assertFalse(getattr(args, other))

    def test_posts_flag(self) -> None:
        parser = cli.build_parser()
        for command in ("scrape", "sync", "run"):
            args = parser.parse_args([command, "--posts"])
            self.assertTrue(args.posts)
            self.assertFalse(parser.parse_args([command]).posts)

    def test_default_account(self) -> None:
        self.assertEqual(cli.DEFAULT_USERNAME, "angelina.zhq")

    def test_download_modes_are_exclusive(self) -> None:
        parser = cli.build_parser()
        with self.assertRaises(SystemExit):
            parser.parse_args(["download", "1", "--video", "--images"])
        with self.assertRaises(SystemExit):
            parser.parse_args(["download", "1", "--audio", "--both"])


class Sharing(unittest.TestCase):
    def test_only_the_configured_account_is_shared(self) -> None:
        self.assertTrue(remote.is_shared("angelina.zhq"))
        self.assertTrue(remote.is_shared("Angelina.ZHQ"))
        self.assertFalse(remote.is_shared("someone.else"))

    def test_sanitize_drops_unknown_fields(self) -> None:
        payload = {
            "username": "angelina.zhq",
            "count": 1,
            "reels": [
                {
                    "shortcode": "AAAAAAAAAAA",
                    "url": "https://www.instagram.com/angelina.zhq/reel/AAAAAAAAAAA/",
                    "taken_at": 1700000000,
                    "secret": "should not survive",
                }
            ],
        }
        clean = remote.sanitize("angelina.zhq", payload)
        self.assertIsNotNone(clean)
        self.assertNotIn("secret", json.dumps(clean))
        self.assertEqual(clean["reels"][0]["shortcode"], "AAAAAAAAAAA")


class VideoPageParsing(unittest.TestCase):
    def test_video_url_field(self) -> None:
        page = '{"video_url":"https:\\/\\/example.com\\/clip.mp4","x":1}'
        self.assertEqual(download._video_from_page(page), "https://example.com/clip.mp4")

    def test_video_versions_picks_widest(self) -> None:
        page = (
            '{"video_versions":['
            '{"width":320,"url":"https://cdn.small.mp4"},'
            '{"width":1080,"url":"https://cdn.big.mp4"}]}'
        )
        self.assertEqual(download._video_from_page(page), "https://cdn.big.mp4")

    def test_og_video_fallback(self) -> None:
        page = '<meta property="og:video" content="https://cdn/og.mp4">'
        self.assertEqual(download._video_from_page(page), "https://cdn/og.mp4")

    def test_photo_page_has_no_video(self) -> None:
        page = '{"image_versions2":{"candidates":[{"width":10,"url":"https://cdn/a.jpg"}]}}'
        self.assertIsNone(download._video_from_page(page))

    def test_download_falls_back_to_the_page(self) -> None:
        with mock.patch.object(download, "_download_with_ytdlp", side_effect=download.DownloadFailed("boom")), \
                mock.patch.object(download, "_download_from_page", return_value=Path("ok.mp4")) as fallback:
            self.assertEqual(download.download("https://instagram.com/reel/x/", Path(".")), Path("ok.mp4"))
        fallback.assert_called_once()


class QualityPreference(unittest.TestCase):
    """The downloader must ask yt-dlp for the best stream it can merge."""

    def test_video_selector_prefers_separate_streams(self):
        self.assertTrue(download.VIDEO_FORMAT.startswith("bestvideo+bestaudio"))
        self.assertIn("bestvideo*+bestaudio", download.VIDEO_FORMAT)

    def test_audio_selector_prefers_best_audio(self):
        self.assertTrue(download.AUDIO_FORMAT.startswith("bestaudio"))

    def test_best_video_breaks_ties_by_bitrate(self):
        nodes = [
            {
                "video_versions": [
                    {"width": 720, "height": 1280, "bitrate": 900, "url": "https://cdn.example/low.mp4"},
                    {"width": 720, "height": 1280, "bitrate": 1600, "url": "https://cdn.example/high.mp4"},
                ]
            }
        ]
        self.assertEqual(download._best_video(nodes), "https://cdn.example/high.mp4")

    def test_best_video_prefers_the_larger_frame(self):
        nodes = [
            {
                "video_versions": [
                    {"width": 720, "height": 1280, "bitrate": 9000, "url": "https://cdn.example/small.mp4"},
                    {"width": 1080, "height": 1920, "bitrate": 1200, "url": "https://cdn.example/big.mp4"},
                ]
            }
        ]
        self.assertEqual(download._best_video(nodes), "https://cdn.example/big.mp4")


if __name__ == "__main__":
    unittest.main()


class DownloadHistory(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.env = {key: os.environ.get(key) for key in ("SUGARSCRAPER_HOME", "SUGARSCRAPER_DOWNLOADS")}
        os.environ["SUGARSCRAPER_HOME"] = str(self.home)
        os.environ["SUGARSCRAPER_DOWNLOADS"] = str(self.home / "downloads")
        import importlib

        import sugarscraper.browser as browser
        import sugarscraper.history as history

        importlib.reload(browser)
        importlib.reload(history)
        self.history = history
        self.reel = {
            "shortcode": "AAAAAAAAAAA",
            "kind": collect.KIND_REEL,
            "url": "https://www.instagram.com/someone/reel/AAAAAAAAAAA/",
            "posted_at": "2026-12-02T16:40:00+00:00",
        }
        self.post = {
            "shortcode": "BBBBBBBBBBB",
            "kind": collect.KIND_POST,
            "url": "https://www.instagram.com/p/BBBBBBBBBBB/",
            "posted_at": "2026-12-01T15:49:00+00:00",
        }

    def tearDown(self) -> None:
        for key, value in self.env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.tmp.cleanup()

    def test_saved_item_is_remembered(self) -> None:
        self.assertFalse(self.history.has("someone", "AAAAAAAAAAA", "video"))
        self.history.add("someone", self.reel, ["C:/x/AAAAAAAAAAA.mp4"], mode="video")
        self.assertTrue(self.history.has("someone", "AAAAAAAAAAA", "video"))
        self.assertFalse(self.history.has("someone", "AAAAAAAAAAA", "images"))
        self.assertFalse(self.history.has("someone", "BBBBBBBBBBB"))

    def test_photo_post_is_remembered_as_images(self) -> None:
        self.history.add("someone", self.post, ["C:/x/BBBBBBBBBBB_01.jpg", "C:/x/BBBBBBBBBBB_02.jpg"], mode="images")
        self.assertTrue(self.history.has("someone", "BBBBBBBBBBB", "images"))
        self.assertFalse(self.history.has("someone", "BBBBBBBBBBB", "video"))
        entry = self.history.entries("someone", mode="images")[0]
        self.assertEqual(entry["count"], 2)
        self.assertEqual(entry["kind"], collect.KIND_POST)

    def test_same_item_is_stored_once(self) -> None:
        self.history.add("someone", self.reel, ["C:/x/a.mp4"], mode="video", at="2026-12-01T00:00:00+00:00")
        self.history.add("someone", self.reel, ["C:/x/b.mp4"], mode="video", at="2026-12-02T00:00:00+00:00")
        entries = self.history.entries("someone")
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["files"], ["C:\\x\\b.mp4"] if os.name == "nt" else ["C:/x/b.mp4"])
        self.assertEqual(entries[0]["at"], "2026-12-02T00:00:00+00:00")

    def test_entries_are_newest_first_across_modes(self) -> None:
        self.history.add("someone", self.reel, ["C:/x/a.mp4"], mode="video", at="2026-12-01T00:00:00+00:00")
        self.history.add("someone", self.post, ["C:/x/b.jpg"], mode="images", at="2026-12-03T00:00:00+00:00")
        self.assertEqual([item["shortcode"] for item in self.history.entries("someone")], ["BBBBBBBBBBB", "AAAAAAAAAAA"])

    def test_forget_and_clear(self) -> None:
        self.history.add("someone", self.reel, ["C:/x/a.mp4"], mode="video")
        self.history.add("someone", self.post, ["C:/x/b.jpg"], mode="images")
        self.assertEqual(self.history.forget("someone", "AAAAAAAAAAA"), 1)
        self.assertFalse(self.history.has("someone", "AAAAAAAAAAA"))
        self.assertEqual(self.history.total("someone"), 1)
        self.assertEqual(self.history.clear("someone"), 1)
        self.assertEqual(self.history.total("someone"), 0)
        self.assertFalse(self.history.current_path().exists() and self.history.load("someone"))


class RenderedPageParsing(unittest.TestCase):
    """The page's own JSON still carries the media when the HTML shell does not."""

    def build(self, payload: dict) -> str:
        import html
        import json

        blob = json.dumps(payload)
        return (
            "<html><body><video></video>"
            f'<script type="application/json">{html.escape(blob)}</script>'
            "</body></html>"
        )

    def test_reads_the_widest_video(self) -> None:
        page = self.build(
            {
                "data": {
                    "node": {
                        "code": "ABC",
                        "video_versions": [
                            {"width": 480, "height": 854, "url": "https://cdn/x-480.mp4"},
                            {"width": 1080, "height": 1920, "url": "https://cdn/x-1080.mp4"},
                        ],
                    }
                }
            }
        )
        media = download.media_from_rendered(page, "ABC")
        self.assertEqual(media["video"], "https://cdn/x-1080.mp4")
        self.assertEqual(media["code"], "ABC")

    def test_reads_every_carousel_slide(self) -> None:
        page = self.build(
            {
                "items": [
                    {
                        "code": "PHOTOS",
                        "carousel_media": [
                            {
                                "image_versions2": {
                                    "candidates": [
                                        {"width": 640, "url": "https://cdn/a-640.jpg"},
                                        {"width": 1440, "url": "https://cdn/a-1440.jpg"},
                                    ]
                                }
                            },
                            {
                                "image_versions2": {
                                    "candidates": [{"width": 1440, "url": "https://cdn/b-1440.jpg"}]
                                }
                            },
                        ],
                    }
                ]
            }
        )
        media = download.media_from_rendered(page, "PHOTOS")
        self.assertIsNone(media["video"])
        self.assertEqual(media["images"], ["https://cdn/a-1440.jpg", "https://cdn/b-1440.jpg"])

    def test_ignores_pages_without_media_json(self) -> None:
        media = download.media_from_rendered("<html><body>nothing</body></html>", "ABC")
        self.assertIsNone(media["video"])
        self.assertEqual(media["images"], [])


class OriginalImageSize(unittest.TestCase):
    """Photos must come from the biggest candidate the page advertises."""

    def test_widest_candidate_wins(self) -> None:
        block = {
            "candidates": [
                {"width": 640, "height": 640, "url": "https://cdn/small.jpg?stp=s640x640"},
                {"width": 2643, "height": 3524, "url": "https://cdn/orig.jpg?stp=cmp1"},
                {"width": 1080, "height": 1440, "url": "https://cdn/mid.jpg?stp=s1080x1440"},
            ]
        }
        self.assertEqual(download._widest_image(block), "https://cdn/orig.jpg?stp=cmp1")

    def test_signed_url_is_left_alone(self) -> None:
        url = "https://scontent.cdninstagram.com/v/t51/x.jpg?stp=dst-jpg_e35_s640x640&_nc_ht=host&oe=ABC"
        block = {"candidates": [{"width": 2643, "height": 3524, "url": url}]}
        self.assertEqual(download._widest_image(block), url)

    def test_candidates_without_height_still_compare_by_width(self) -> None:
        block = {
            "candidates": [
                {"width": 640, "url": "https://cdn/small.jpg"},
                {"width": 1440, "url": "https://cdn/big.jpg"},
            ]
        }
        self.assertEqual(download._widest_image(block), "https://cdn/big.jpg")

class KindSurvivesTheArchive(unittest.TestCase):
    """A post must stay a post: /p/ URL, kind kept, merges included."""

    def setUp(self) -> None:
        self.home = tempfile.mkdtemp(prefix="sugar-kind-")
        self.env = mock.patch.dict(os.environ, {"SUGARSCRAPER_HOME": self.home})
        self.env.start()

    def tearDown(self) -> None:
        self.env.stop()

    def test_canonical_keeps_kind(self) -> None:
        post = {"shortcode": "DfNS14Eksao", "kind": "post", "taken_at": 1796000000}
        reel = {"shortcode": "DgdAa94Rnv5", "kind": "reel", "taken_at": 1796000000}
        self.assertEqual(store.canonical_kind(post), "post")
        self.assertEqual(store.canonical_kind(reel), "reel")
        self.assertEqual(
            store.canonical_url(post, "someone", "DfNS14Eksao"),
            "https://www.instagram.com/someone/p/DfNS14Eksao/",
        )
        self.assertEqual(
            store.canonical_url(reel, "someone", "DgdAa94Rnv5"),
            "https://www.instagram.com/someone/reel/DgdAa94Rnv5/",
        )

    def test_save_and_reload_keep_posts_as_posts(self) -> None:
        records = [
            collect.Reel("someone", "DfNS14Eksao", 1796000000, False, None, collect.KIND_POST),
            collect.Reel("someone", "DgdAa94Rnv5", 1795900000, False, None, collect.KIND_REEL),
        ]
        store.save(records, "someone")
        payload = store.load("someone")
        by_code = {row["shortcode"]: row for row in payload["reels"]}
        self.assertEqual(by_code["DfNS14Eksao"]["kind"], "post")
        self.assertIn("/p/DfNS14Eksao/", by_code["DfNS14Eksao"]["url"])
        self.assertEqual(by_code["DgdAa94Rnv5"]["kind"], "reel")
        self.assertIn("/reel/DgdAa94Rnv5/", by_code["DgdAa94Rnv5"]["url"])

    def test_shared_feed_keeps_kind(self) -> None:
        payload = {
            "username": "someone",
            "reels": [
                {"shortcode": "DfNS14Eksao", "kind": "post", "url": "https://x/p/DfNS14Eksao/"},
                {"shortcode": "DgdAa94Rnv5", "kind": "reel", "url": "https://x/reel/DgdAa94Rnv5/"},
            ],
        }
        cleaned = remote.sanitize_records("someone", payload)
        by_code = {row["shortcode"]: row for row in cleaned}
        self.assertEqual(by_code["DfNS14Eksao"]["kind"], "post")
        self.assertIn("/p/DfNS14Eksao/", by_code["DfNS14Eksao"]["url"])
        self.assertEqual(by_code["DgdAa94Rnv5"]["kind"], "reel")


class PostsBackfillMarker(unittest.TestCase):
    def test_marker_round_trip(self) -> None:
        home = tempfile.mkdtemp(prefix="sugar-marker-")
        original = collect.browser.DATA_DIR
        collect.browser.DATA_DIR = Path(home)
        try:
            self.assertFalse(collect.posts_backfilled("someone"))
            collect.mark_posts_backfilled("someone")
            self.assertTrue(collect.posts_backfilled("SOMEONE"))
            self.assertTrue(collect.backfill_marker().is_file())
            collect.mark_posts_backfilled("someone")
            self.assertEqual(json.loads(collect.backfill_marker().read_text())["accounts"], ["someone"])
        finally:
            collect.browser.DATA_DIR = original


class CookieScope(unittest.TestCase):
    def test_only_instagram_hosts_get_the_cookie(self) -> None:
        for url in (
            "https://www.instagram.com/api/v1/media/1/info/",
            "https://scontent.cdninstagram.com/v/t51/1.mp4",
            "https://scontent.fbcdn.net/v/t51/1.jpg",
        ):
            self.assertTrue(download._allowed_media_host(url), url)
        for url in (
            "https://example.com/steal.jpg",
            "https://notinstagram.com/x.jpg",
            "http://www.instagram.com/api/v1/media/1/info/",
            "not a url",
            "",
        ):
            self.assertFalse(download._allowed_media_host(url), url)

class ParallelImageFetch(unittest.TestCase):
    """Slides come down concurrently but are named in page order."""

    def setUp(self) -> None:
        self.home = tempfile.mkdtemp(prefix="sugar-parallel-")
        self.out = Path(tempfile.mkdtemp(prefix="sugar-parallel-out-"))
        self.urls = [
            "https://cdn.example/a.jpg",
            "https://cdn.example/b.jpg",
            "https://cdn.example/c.jpg",
        ]
        self.patches = [
            mock.patch.object(download, "_collect_image_urls", lambda *a, **k: list(self.urls)),
            mock.patch.object(download, "_fetch_image", self._fetch),
            mock.patch.dict(os.environ, {"SUGARSCRAPER_HOME": self.home}),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self) -> None:
        for item in reversed(self.patches):
            item.stop()

    def _fetch(self, url: str, cookie: str | None):
        # Later slides answer first, so a sequential loop would reorder them.
        time.sleep({"a": 0.06, "b": 0.03, "c": 0.0}[url.rsplit("/", 1)[-1][0]])
        return url.encode(), "image/jpeg"

    def test_slides_keep_their_order(self) -> None:
        paths = download.download_images("https://www.instagram.com/p/XYZ123/", self.out)
        self.assertEqual([path.name for path in paths], ["XYZ123_01.jpg", "XYZ123_02.jpg", "XYZ123_03.jpg"])
        self.assertEqual([path.read_bytes()[:1] for path in paths], [b"h", b"h", b"h"])

    def test_one_failure_still_saves_the_rest(self) -> None:
        calls = {"n": 0}
        original = self._fetch

        def flaky(url: str, cookie: str | None):
            calls["n"] += 1
            if url.endswith("b.jpg"):
                raise download.DownloadFailed("boom")
            return original(url, cookie)

        with mock.patch.object(download, "_fetch_image", flaky):
            paths = download.download_images("https://www.instagram.com/p/XYZ123/", self.out)
        self.assertEqual([path.name for path in paths], ["XYZ123_01.jpg", "XYZ123_02.jpg"])


class RememberedAccounts(unittest.TestCase):
    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp(prefix="sugar-searches-"))
        self.patches = [
            mock.patch.object(browser, "DATA_DIR", self.home),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self) -> None:
        for item in reversed(self.patches):
            item.stop()

    def test_recency_and_dedupe(self) -> None:
        searches.remember("Angelina.ZHQ")
        searches.remember("someone_else")
        searches.remember("@angelina.zhq")
        self.assertEqual(searches.names(), ["angelina.zhq", "someone_else"])
        self.assertTrue(searches.last_used("ANGELINA.ZHQ"))

    def test_forget_and_clear(self) -> None:
        for name in ("one", "two", "three"):
            searches.remember(name)
        searches.forget("TWO")
        self.assertEqual(searches.names(), ["three", "one"])
        searches.clear()
        self.assertEqual(searches.names(), [])
