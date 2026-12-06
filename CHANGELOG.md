# Changelog

All notable changes to this fork. The upstream project's own history (0.1.0 – 0.1.22) is
not repeated here — see [lem0nbleach/sugar-scraper](https://github.com/lem0nbleach/sugar-scraper).

Versions follow `0.MINOR.PATCH`; the Windows installer's `FileVersion` mirrors them.

## 0.2.13

- Video now comes from the largest separate video+audio pair Instagram serves
  (1080p DASH where the reel has it) instead of the pre-merged 720p HLS file;
  the pair is muxed to mp4 with the bundled ffmpeg. On the same reel this took
  the file from 3.86 MB of 720p to 5.63 MB of 1080p.
- The rendered-page fallback picks a video by frame area and then by bitrate, so
  two variants of the same size no longer resolve by document order.

## 0.2.12

- Photos are saved from the **widest** candidate the post advertises, so a carousel slide
  lands as the 3024 px original instead of a 150 px thumbnail (the CDN URLs are signed, so
  the `stp` parameter is left untouched).
- **History** rows carry a cover thumbnail, fetched in the background and cached next to
  the list thumbnails.

## 0.2.11

- Read the post in a real browser when Instagram answers plain HTTP with an
  empty body: the page's own `PolarisPostRootQuery` JSON still carries the
  video and every carousel photo, so `Download video` and `Download images`
  keep working while the private API is rate limited.
- yt-dlp's own `ERROR:` lines no longer leak into the activity log — the
  fallback's outcome is what gets reported.

## 0.2.10

- **Downloads survive Instagram's empty replies.** When yt-dlp gets a blank body
  ("Failed to parse JSON"), the post page is read directly and its `video_url` /
  `video_versions` / `og:video` URL is fetched instead, with the same progress
  reporting. Audio mode converts that download to mp3 with ffmpeg.
- **Switching light/dark is instant.** The window is recoloured in place instead
  of being destroyed and rebuilt: about 55 ms instead of roughly 380 ms, and the
  scroll position and selection survive the switch.

## 0.2.9

- **Already-downloaded items are picked again, with a question.** `Select videos` / `Select images`
  now select everything; pressing download reports how many of the picked items are in the
  history and asks whether to fetch them again. No means nothing is written.
- **Downloads no longer freeze the window.** Browsing, previews, the calendar, the history window
  and `Open downloads` keep working while a download runs.
- **A real progress bar in ACTIVITY.** It names the item being fetched and fills from the
  per-item counter plus yt-dlp's byte counter; the log still shows one line per download.
- **Updates only when you ask.** The launch-time check is gone: nothing touches GitHub until you
  press *Check for updates*, and declining keeps the version you are on.

## 0.2.8

- **Download history.** Every finished download is recorded in
  `~/.sugar-scraper/data/history.json` (shortcode, kind, url, mode, files, time) — it comes
  from the app's own records, not from listing the downloads folder.
- **Select videos / Select images skip what is already downloaded.** Rows that are in the
  history show `✓` in front of the date and are dimmed; the log says how many were skipped.
  `sugar download` follows the same rule and takes `--force` to fetch them again.
- **History window** (top bar, next to Refresh): every remembered download, newest first, with
  *Download again*, *Open file*, *Open folder* and *Forget*.
- `sugar history [-u HANDLE] [--forget SHORTCODE] [--clear]` prints the same list in a
  terminal.

## 0.2.7

- **Typography.** Two optical faces (Segoe UI Variable *Display* for headings, *Text* for
  body), one named scale (`f_brand` / `f_h1` / `f_h2` / `f_body` / `f_caps` / `f_mono`), the
  brand at 15 pt, section labels tracked out, a chip for the version, a 92 px list row and
  roomier table headings. Fallbacks cover macOS and Linux (`SF Pro Display`, `Inter`,
  `DejaVu Sans`).
- **Updates now come from this fork.** `sugarscraper/updater.py` points at
  `OKNEESUH/Sugar-scraper`, and the debug helper, the worker's `GITHUB_REPO` and its README
  follow. Press **Update** in the app and it reads this repository's latest release.

## 0.2.6

- **Fixed: "Also collect posts" found nothing.** `sync` always stopped at the first
  already-stored reel, and the Posts timeline interleaves new posts behind those reels, so
  the scan quit after one screen. With posts enabled the scan now keeps scrolling and
  filters known reels out of the result instead; the CLI follows the same rule
  (`scrape_and_save(only_new=...)`).
- The `☐ Also collect posts` mark is clickable, not just the label.

## 0.2.5

- **Select videos** and **Select images** replace the single "select all": each marks only
  its own kind and jumps to the matching tab, and each replaces the previous pick.
  **Clear selection** empties both.

## 0.2.4

- Rounded UI: `RoundButton` (Canvas-drawn, hover/disabled states, pill radius), rounded
  thumbnails and preview via a Pillow mask, softer cards.
- Layout fixes: the account `Load` button no longer clips the handle; the tools row was
  reduced to two buttons and **Updates** moved to the top bar.

## 0.2.3

- The sidebar download-mode switch is gone. The tab you are on decides the format:
  Videos → `Download video`, Posts → `Download images`, mixed → `Download video + images`.
  Audio stays available from the context menu and `--audio`.

## 0.2.2

- Buttons rearranged: the account box moved into the sidebar **ACCOUNT** section
  (`Load`, `Log in`, `Sync`), the top bar keeps only Refresh and the theme switch, and the
  preview card ends in three equal small buttons (**Fetch cover**, **Copy link**, **Open**).

## 0.2.1

- **Light / dark theme switch** in the top bar, persisted in `~/.sugar-scraper/ui.json`.
- The main button follows the selection: picking only photo posts shows
  `Download images` even while the format switch says Video.

## 0.2.0

- First public release of the fork's redesign: Bilibili-like light layout, top bar with
  brand/search, sidebar sections (CAPTURE / SELECT / tools), pill tabs over the list,
  cleaner Treeview, empty states.

## 0.1.29

- Reels and Posts became **two tabs** instead of two sections in one table, with a shared
  selection and independent scroll positions.

## 0.1.28

- A post always saves its photos, even when Video is requested: an image post has no video
  formats, so routing it to yt-dlp only produced `There is no video in this post`.

## 0.1.27

- The list is grouped into Videos and Posts sections (superseded by tabs in 0.1.29).

## 0.1.26

- A single **Download only** radio group (Video / Images / Audio) replaced three stacked
  buttons, and the primary button's label follows the choice.

## 0.1.25

- New `--video` flag: "video only", mutually exclusive with `--images` and `--audio`.
- Installer fixes: reuse an existing Python 3.12 instead of letting the bootstrapper exit 0
  without installing, and fall back to `registry.npmmirror.com` when python.org is
  unreachable.

## 0.1.24

- New `--posts` collection: regular posts (`/p/`) and carousels, not only `/reel/` links.
  Reels are labelled `product_type: "clips"`; the rest are `feed` / `carousel_container`.
- The GUI gained **Also collect posts**; `kind` ("reel" / "post") is stored in the archive.

## 0.1.23

- New `--images` download: every photo of a post, every carousel slide, saved into
  `images/`. Reads `image_versions2` candidates from the post page, with yt-dlp metadata
  and `og:image` fallbacks.
