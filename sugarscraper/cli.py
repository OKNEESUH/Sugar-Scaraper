"""Command line interface: sugar login | scrape | sync | run | list | download."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from . import (browser, collect, download as downloader, firefox, history, remote, store)

DEFAULT_USERNAME = "angelina.zhq"
BROWSERS = ("firefox", "chromium")


def add_scrape_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-u", "--username", default=DEFAULT_USERNAME)
    parser.add_argument("--browser", choices=BROWSERS, default="firefox")
    parser.add_argument("--headless", action="store_true", help="Run the browser without a window")
    parser.add_argument("--max-scrolls", type=int, default=600)
    parser.add_argument(
        "--posts",
        action="store_true",
        help="Also collect regular posts (photo posts and carousels), not only reels",
    )
    parser.add_argument("--debug", action="store_true", help="Print API/DOM harvesting details")


def add_count_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-n",
        "--count",
        type=int,
        default=None,
        help="Optional cap on new reels (default: all new until a stored link)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sugar",
        description="Collect Instagram reel links (newest first) and download them.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    login = sub.add_parser("login", help="Reuse the Instagram session from your Firefox profile")
    login.add_argument("--browser", choices=BROWSERS, default="firefox")
    login.add_argument(
        "--force",
        action="store_true",
        help="Open the automation browser instead of importing Firefox cookies",
    )
    login.set_defaults(func=cmd_login)

    scrape = sub.add_parser("scrape", help="Collect every reel link for a profile")
    add_scrape_options(scrape)
    scrape.set_defaults(func=cmd_scrape)

    sync = sub.add_parser(
        "sync",
        help="Login, then scrape new reels until a stored link is reached",
    )
    add_scrape_options(sync)
    add_count_option(sync)
    sync.set_defaults(func=cmd_sync)

    run = sub.add_parser(
        "run",
        help="Login, scrape new reels, then download only those new links",
    )
    add_scrape_options(run)
    add_count_option(run)
    run.add_argument("-o", "--output", default=None, help="Output directory")
    run.set_defaults(func=cmd_run)

    listing = sub.add_parser("list", help="Show the saved links, newest first")
    listing.add_argument("-u", "--username", default=None, help="Account to show (default: last used)")
    listing.add_argument("-n", "--limit", type=int, default=None)
    listing.set_defaults(func=cmd_list)

    fetch = sub.add_parser("download", help="Download one or more saved reels")
    fetch.add_argument(
        "selection",
        nargs="?",
        help="Number (1 = newest), comma list, range (1-5), 'all', or a full reel URL",
    )
    fetch.add_argument("-u", "--username", default=None, help="Account to use (default: last used)")
    fetch.add_argument("-o", "--output", default=None, help="Output directory")
    fetch.add_argument(
        "--audio",
        action="store_true",
        help="Download only the audio (mp3) into the account's audio folder",
    )
    fetch.add_argument(
        "--images",
        action="store_true",
        help="Download only photos (every carousel slide) into the account's images folder",
    )
    fetch.add_argument(
        "--video",
        action="store_true",
        help="Download only the video (mp4) into the account's video folder",
    )
    fetch.add_argument(
        "--both",
        action="store_true",
        help="Download both: the video of each reel and the photos of each post, in one run",
    )
    fetch.add_argument(
        "--force",
        action="store_true",
        help="Skip the \"already downloaded\" question and download anyway",
    )
    fetch.set_defaults(func=cmd_download)

    remembered = sub.add_parser(
        "history", help="Show what has already been downloaded"
    )
    remembered.add_argument(
        "-u", "--username", default=None, help="Account to show (default: last used)"
    )
    remembered.add_argument(
        "--forget", default=None, metavar="SHORTCODE", help="Forget one item"
    )
    remembered.add_argument(
        "--clear", action="store_true", help="Forget everything for this account"
    )
    remembered.set_defaults(func=cmd_history)

    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


def cmd_login(args: argparse.Namespace) -> None:
    if not ensure_login(args.browser, force=args.force):
        sys.exit(1)


def cmd_scrape(args: argparse.Namespace) -> None:
    scrape_and_save(
        args, limit=None, stop_on_known=False, include_posts=getattr(args, "posts", False)
    )


def cmd_sync(args: argparse.Namespace) -> None:
    if not ensure_login(args.browser):
        sys.exit(1)
    scrape_and_save(
        args,
        limit=args.count,
        stop_on_known=not getattr(args, "posts", False),
        include_posts=getattr(args, "posts", False),
    )


def cmd_run(args: argparse.Namespace) -> None:
    if not ensure_login(args.browser):
        sys.exit(1)

    reels = scrape_and_save(
        args,
        limit=args.count,
        stop_on_known=not getattr(args, "posts", False),
        include_posts=getattr(args, "posts", False),
    )
    pulled_urls = list(getattr(args, "pulled_urls", None) or [])
    urls = [reel.url for reel in reels] + pulled_urls
    if not urls:
        print("No new reels. Nothing to download.")
        return

    out_dir = (
        Path(args.output).expanduser()
        if args.output
        else browser.account_download_dir(args.username)
    )
    cookie = browser.COOKIE_FILE if browser.COOKIE_FILE.exists() else None
    if cookie is None:
        print("No exported cookies found; trying without a session (public reels often work).")

    failures = download_many(urls, out_dir, cookie)
    if failures:
        print(
            f"\n{failures}/{len(urls)} download(s) failed. "
            "Run `sugar login` if Instagram asked for a login."
        )
        sys.exit(1)
    print(f"\nDone. Downloaded {len(urls)} new reel(s) to {out_dir}.")


def ensure_login(engine: str, *, force: bool = False) -> bool:
    browser.ensure_dirs()

    if not force:
        session = firefox.find_session()
        if session is not None:
            path = browser.write_netscape(session.cookies, browser.COOKIE_FILE)
            print("Found an Instagram login in your Firefox profile:")
            print(f"  {session.profile}")
            if path is not None:
                print(f"Exported {len(session.cookies)} Instagram cookies to {path}")
            return True
        print("No Instagram session found in Firefox; opening a login window instead.")

    print(f"Using the {engine} automation profile: {browser.profile_dir(engine)}")
    print("Log in, then return here and press Enter.")
    with browser.browser_context(
        headless=False,
        engine=engine,
        import_firefox=not force,
    ) as ctx:
        page = browser.open_page(ctx)
        page.goto("https://www.instagram.com/accounts/login/", wait_until="domcontentloaded")
        try:
            input("\nPress Enter once you are logged in... ")
        except (EOFError, KeyboardInterrupt):
            print()
        if browser.has_session(ctx):
            print(f"Session saved. Cookies written to {browser.COOKIE_FILE}")
            return True
        print("No Instagram session cookie found. Try again, or log in to Instagram in Firefox.")
        return False


def scrape_and_save(
    args: argparse.Namespace,
    *,
    limit: int | None,
    stop_on_known: bool,
    include_posts: bool = False,
    only_new: bool | None = None,
) -> list[collect.Reel]:
    if only_new is None:
        only_new = stop_on_known
    browser.ensure_dirs()
    payload = store.load(args.username)
    pulled_urls: list[str] = []
    if only_new:
        pulled_urls = _pull_shared(args.username, payload)
        if pulled_urls:
            payload = store.load(args.username)
    setattr(args, "pulled_urls", pulled_urls)
    backfill = include_posts and not collect.posts_backfilled(args.username)
    effective_stop = (stop_on_known or include_posts) and not backfill
    known = store.shortcodes(payload) if (only_new or effective_stop) else set()
    label = "new" if effective_stop else "all"
    with browser.browser_context(
        headless=args.headless,
        engine=args.browser,
        import_firefox=True,
    ) as ctx:
        if browser.LAST_IMPORTED_PROFILE is not None:
            print(f"Using the Instagram session from Firefox: {browser.LAST_IMPORTED_PROFILE}")
        if not browser.has_session(ctx):
            sys.exit(
                "Not logged in. Log in to Instagram in Firefox and rerun, "
                "or run `sugar login --force`."
            )
        kind_note = "reels and posts" if include_posts else "reel(s)"
        if backfill:
            print("First posts run: scrolling the whole grid once so older posts are found too.")
        print(
            f"Collecting {label} {kind_note} for @{args.username} ... "
            "(this can take a few minutes)"
        )
        reels = collect.collect_reels(
            ctx,
            args.username,
            max_scrolls=args.max_scrolls,
            limit=limit,
            known=known,
            stop_on_known=effective_stop,
            include_posts=include_posts,
            debug=args.debug,
        )
        if only_new and known and not stop_on_known:
            reels = [reel for reel in reels if reel.shortcode not in known]

    if include_posts and reels:
        collect.mark_posts_backfilled(args.username)

    if not reels:
        if only_new:
            print("\nNothing new found.")
            return []
        sys.exit(
            "Nothing found. The account may have none, or Instagram changed its markup. "
            "Try the browser snippet in browser-snippet.js as a fallback."
        )

    paths = store.save(reels, args.username, merge=only_new)
    _publish_shared(args.username)
    dated = sum(1 for reel in reels if reel.taken_at is not None)
    estimated = sum(1 for reel in reels if reel.estimated)
    noun = "link(s)" if include_posts else "reel(s)"
    print(f"\nScraped {len(reels)} {'new ' if only_new else ''}{noun}")
    if estimated:
        print(
            f"Dates resolved for {dated}/{len(reels)} {noun} "
            f"({estimated} estimated from shortcodes, shown with ~)."
        )
    else:
        print(f"Dates resolved for {dated}/{len(reels)} {noun}.")
    if only_new:
        saved = store.load(args.username)
        if saved:
            total = saved.get("count", len(saved.get("reels", [])))
            print(f"Archive now has {total} link(s).")
    for path in paths:
        print(f"  {path}")
    print("\nNewest 5:")
    print(store.format_table([reel.to_dict() for reel in reels], limit=5))
    return reels


def _pull_shared(username: str, payload: dict | None) -> list[str]:
    """Merge the shared feed into the local archive; return newly pulled URLs."""
    if not remote.enabled_for(username):
        return []
    try:
        shared = remote.pull(username)
    except remote.RemoteError as exc:
        print(f"Shared feed skipped: {exc}")
        return []
    if not shared:
        return []
    before = store.shortcodes(payload)
    merged = store.merge_remote(payload, shared, username)
    fresh = [
        record
        for record in merged.get("reels", [])
        if str(record.get("shortcode") or "") not in before
    ]
    if not fresh:
        return []
    store.save_payload(merged, username)
    print(f"Pulled {len(fresh)} new link(s) from the shared feed.")
    return [str(record.get("url")) for record in fresh if record.get("url")]


def _publish_shared(username: str) -> None:
    if not remote.enabled_for(username):
        return
    try:
        result = remote.publish(username, store.load(username))
    except remote.RemoteError as exc:
        print(f"Share skipped: {exc}")
        return
    print(f"Shared feed updated: added {result.added}, now {result.total} reels.")


def cmd_list(args: argparse.Namespace) -> None:
    payload = store.load(getattr(args, "username", None))
    if not payload:
        sys.exit("Nothing saved yet. Run `sugar scrape` first.")
    reels = payload.get("reels", [])
    print(f"@{payload.get('username')} - {len(reels)} reels, scraped {payload.get('scraped_at')}\n")
    print(store.format_table(reels, limit=args.limit))


def cmd_download(args: argparse.Namespace) -> None:
    modes = [
        flag
        for flag, enabled in (
            ("--video", args.video),
            ("--audio", args.audio),
            ("--images", args.images),
            ("--both", getattr(args, "both", False)),
        )
        if enabled
    ]
    if len(modes) > 1:
        sys.exit(f"Choose only one of {', '.join(modes)}.")
    payload = store.load(getattr(args, "username", None))
    username = getattr(args, "username", None)
    if not username and payload:
        username = payload.get("username")
    if args.selection and args.selection.startswith("http"):
        urls = [args.selection]
    else:
        if not payload:
            sys.exit("Nothing saved yet. Run `sugar scrape` first.")
        reels = payload.get("reels", [])
        if not reels:
            sys.exit("The saved list is empty. Run `sugar scrape` again.")
        if args.selection:
            urls = select(args.selection, reels)
        else:
            print(store.format_table(reels))
            try:
                raw = input("\nPick a number (Enter = 1, 'all' = everything): ").strip()
            except (EOFError, KeyboardInterrupt):
                sys.exit("\nCancelled.")
            urls = select(raw or "1", reels)

    if not username and urls:
        match = re.search(r"instagram\.com/([^/]+)/reel/", urls[0])
        if match:
            username = match.group(1)

    account = username or "unfiled"
    if not getattr(args, "force", False):
        wanted = "images" if args.images else ("audio" if args.audio else "video")
        keep: list[str] = []
        repeat: list[str] = []
        for url in urls:
            code = downloader.shortcode_from_url(url) or ""
            mode = wanted
            if not args.images and not args.audio and "/p/" in url:
                mode = "images"
            if code and history.has(account, code, mode):
                repeat.append(url)
            else:
                keep.append(url)
        if repeat:
            print(f"{len(repeat)} of {len(urls)} item(s) are already in the history.")
            answer = "n"
            if sys.stdin.isatty():
                try:
                    answer = input("Download them again? [y/N] ").strip().lower()
                except (EOFError, KeyboardInterrupt):
                    answer = "n"
            if answer in ("y", "yes"):
                keep.extend(repeat)
            else:
                print("Keeping the downloaded copies; nothing was fetched again.")
        urls = keep
        if not urls:
            print("Everything in that selection is already downloaded.")
            return

    out_dir = (
        Path(args.output).expanduser()
        if args.output
        else browser.account_download_dir(
            username or "unfiled",
            audio=args.audio,
            images=args.images,
        )
    )
    cookie = browser.COOKIE_FILE if browser.COOKIE_FILE.exists() else None
    if cookie is None:
        print("No exported cookies found; trying without a session (public reels often work).")

    failures = download_many(
        urls,
        out_dir,
        cookie,
        audio=args.audio,
        images=args.images,
        video=args.video,
        both=getattr(args, "both", False),
        account=account,
    )
    if failures:
        print(
            f"\n{failures}/{len(urls)} download(s) failed. "
            "If Instagram asked for login, run `sugar login`."
        )
        sys.exit(1)
    if getattr(args, "both", False):
        print(
            f"\nDone. Videos in {out_dir} and photos in {out_dir.parent / 'images'}"
        )
    elif args.images:
        print(f"\nDone. Photos saved to {out_dir}")


def download_many(
    urls: list[str],
    out_dir: Path,
    cookie: Path | None,
    *,
    audio: bool = False,
    images: bool = False,
    video: bool = False,
    both: bool = False,
    account: str | None = None,
) -> int:
    with downloader.render_session():
        failures = 0
        for url in urls:
            print(f"\nDownloading {url}")
            is_post = "/p/" in url
            if images:
                wants_images = True
            elif audio:
                wants_images = False
            elif both:
                # Both: reels save their video, posts save their photos, in one run.
                wants_images = is_post
            else:
                # A photo post has no video stream, so it always saves its photos,
                # even when --video was asked for.
                wants_images = is_post
            if video and is_post:
                print("  note: photo post, saving its photos instead of a video")
            if wants_images and not images:
                # Default layout is <account>/video next to <account>/images; when the
                # caller pointed somewhere else (--output), keep the photos inside it.
                sibling = out_dir.name in ("video", "audio")
                target_dir = (out_dir.parent / "images") if sibling else (out_dir / "images")
            else:
                target_dir = out_dir
            saved: list[Path] = []
            try:
                if wants_images:
                    target_dir.mkdir(parents=True, exist_ok=True)
                    paths = downloader.download_images(url, target_dir, cookie)
                    for path in paths:
                        print(f"  saved to {path}")
                    saved = [Path(str(path)) for path in paths]
                else:
                    path = downloader.download(url, out_dir, cookie, audio=audio)
                    print(f"  saved to {path}")
                    saved = [Path(str(path))]
            except downloader.DownloadFailed as exc:
                failures += 1
                print(f"  failed: {exc}")
            if saved:
                code = downloader.shortcode_from_url(url) or ""
                history.add(
                    account or "unfiled",
                    {
                        "shortcode": code,
                        "kind": collect.KIND_POST if is_post else collect.KIND_REEL,
                        "url": url,
                    },
                    saved,
                    mode="images" if wants_images else ("audio" if audio else "video"),
                )
    return failures


def cmd_history(args: argparse.Namespace) -> None:
    payload = store.load(getattr(args, "username", None))
    account = getattr(args, "username", None) or (payload or {}).get("username") or "unfiled"
    if args.clear:
        removed = history.clear(account)
        print(f"Cleared {removed} history entr(y/ies) for @{account}.")
        return
    if args.forget:
        removed = history.forget(account, args.forget)
        print(f"Forgot {removed} entr(y/ies) for {args.forget}.")
        return
    items = history.load(account)
    if not items:
        print(f"No downloads recorded yet for @{account}.")
        return
    print(f"@{account} - {len(items)} remembered download(s), newest first\n")
    for item in items:
        when = str(item.get("at") or "").replace("T", " ")[:16]
        kind = "post" if item.get("kind") == collect.KIND_POST else "reel"
        count = item.get("count") or len(item.get("files") or [])
        print(
            f"  {when}  {kind:>4}  {item.get('mode', 'video'):<6}  "
            f"{count:>2} file(s)  {item.get('shortcode')}  {item.get('url')}"
        )


def select(selection: str, reels: list[dict]) -> list[str]:
    value = selection.strip().lower()
    if value in ("all", "*"):
        return [reel["url"] for reel in reels]
    if value in ("latest", "newest"):
        return [reels[0]["url"]]

    picked: list[int] = []
    for token in value.split(","):
        token = token.strip()
        if not token:
            continue
        if "-" in token:
            start, _, end = token.partition("-")
            picked.extend(range(_index(start, reels), _index(end, reels) + 1))
        else:
            picked.append(_index(token, reels))

    ordered = sorted(set(picked))
    if not ordered:
        raise SystemExit("No valid selection.")
    return [reels[index - 1]["url"] for index in ordered]


def _index(token: str, reels: list[dict]) -> int:
    try:
        index = int(token)
    except ValueError:
        raise SystemExit(f"Not a number: {token!r}") from None
    if not 1 <= index <= len(reels):
        raise SystemExit(f"Index {index} is out of range 1..{len(reels)}")
    return index
