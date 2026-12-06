# Sugar Scraper

> **Built on [`lem0nbleach/sugar-scraper`](https://github.com/lem0nbleach/sugar-scraper).**
> The original concept, the collector, the Firefox-session import, the archive format and
> most of this README come from [@lem0nbleach](https://github.com/lem0nbleach). This
> repository is an independent continuation: same skeleton, more of the profile — posts as
> well as reels, photos as well as video, one window instead of a command line.
> Not affiliated with, nor endorsed by, the original author.

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-4B5563)](#install)
[![License: MIT](https://img.shields.io/badge/license-MIT-FB7299)](LICENSE)
[![Changelog](https://img.shields.io/badge/changelog-0.2.12-FB7299)](CHANGELOG.md)

A small, local machine for one Instagram profile's media: it walks the profile, remembers
what it saw, and leaves the files where you can find them.

For one handle:

1. **Collect** every reel link and, with `--posts`, the profile's regular posts (`/p/`) —
   ordered by post date, newest first, deduplicated by shortcode.
2. **Preview** them as compressed covers: 48×72 in the list, 260×400 in the side pane.
3. **Download** what you pick — `.mp4` video, `.mp3` audio, or every photo of a post
   (including every carousel slide) — into `downloads/<handle>/video|audio|images`.

Default target: `angelina.zhq`. Type any other handle into the
**ACCOUNT** field (or paste a profile URL) and press Enter or **Load**.

| Light theme | Dark theme |
| --- | --- |
| ![Main window, light](docs/window-light.png) | ![Main window, dark](docs/window-dark.png) |

![Posting calendar](docs/calendar.png)

---

## Read this first

- Instagram's Terms of Use prohibit automated scraping. This also applies to public
  profiles. Only run this against an account you own or have explicit permission for, and
  do not re-publish other people's media.
- `~/.sugar-scraper/` stores a real browser profile and cookie jar. Treat it like a
  password: keep it private, never commit it, never zip it into a release.
- The tool never asks for your Instagram password. It reads the `instagram.com` cookies
  your own Firefox already has, and only those.

## What this fork changes

| | Upstream | This fork |
| --- | --- | --- |
| Collection | `/reel/` links | reels **and** `--posts` (`/p/` photo posts, carousels) |
| Download formats | video, audio | video, audio, **images** (all carousel slides), **`--both`** |
| Lists | one table | **two tabs** — `Videos` and `Posts` — over one archive |
| Theme | dark only | **light / dark**, remembered in `~/.sugar-scraper/ui.json` |
| UI | sharp edges | rounded pills, softer cards, quieter palette (`#FB7299` accent) |
| Installer | — | reuses an existing Python 3.12 instead of a no-op bootstrapper, and falls back to a mirror when python.org is unreachable |

Everything else — the collector, shortcode timestamp decoding, the Firefox cookie import,
the archive layout, the shared feed and the updating machinery — is the original author's
work. See [Credits](#credits).

## Requirements

- **Python 3.10+** (the Windows installer brings its own 3.12; on Linux/Nix it comes from
  the flake).
- **Firefox**, logged in to Instagram, for the session import — or use the GUI's **Login**
  button once.
- Internet on first run: the installer downloads Python and the Python packages, and
  covers are fetched to your machine, not shipped in the repo.

## Install

### Windows installer (recommended)

1. Grab `sugarScraper-Setup.exe` from the latest release, or build it yourself:

   ```powershell
   installer\build-installer.bat
   ```

2. Run it from a **local** folder (Downloads, Desktop). Running it straight out of a
   OneDrive-synced folder can fail with
   `Setup was unable to create the directory ...\Temp\is-XXXX.tmp. Error 5: 拒绝访问` —
   that is the sync client, not the installer.

The installer is per-user (no UAC), creates Start Menu + desktop shortcuts, downloads
Python 3.12 and the packages, and registers an uninstaller. It is not code-signed, so
SmartScreen may ask: **More info → Run anyway**.

Uninstalling keeps `downloads\` and `%USERPROFILE%\.sugar-scraper`. Re-running the
installer is an upgrade, not a second copy.

### Portable zip (Windows)

1. Install **Python 3.10+** from <https://www.python.org/downloads/windows/> and tick
   *Add python.exe to PATH*.
2. Unzip the project folder.
3. Double-click **`install.bat`** once — it creates `.venv`, installs the packages and
   downloads Playwright's Firefox build.
4. Log in to Instagram in Firefox (your password manager works), or use the GUI's
   **Login** button.
5. Double-click **`sugar-gui.bat`**.

### Linux / Nix

```bash
direnv allow          # or: nix develop
sugar-gui             # the same UI
sugar sync            # the CLI
```

On NixOS, flakes must be enabled: `nix.settings.experimental-features = [ "nix-command" "flakes" ];`

### From source (any OS)

```bash
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e .
playwright install firefox
sugar-gui
```

## First run

1. **ACCOUNT** — the handle is pre-filled; type another one, or paste a profile URL, then
   press Enter or **Load**. Saved archives per handle are kept apart.
2. **Sync** — walks the profile newest-first and stops at the first link already stored,
   so it only adds new ones. Tick **Also collect posts** to include `/p/` posts; the scan
   then keeps scrolling through known reels instead of stopping early.
3. **Tabs** — `Videos · N` and `Posts · M` are two views over the same archive. Checkboxes,
   search, sorting and the preview all follow the tab you are on.
4. **Download only** — one radio group picks the format, and the single primary button
   follows it:

   | Radio | Button | What happens |
   | --- | --- | --- |
   | **Video** | `Download video (N)` | reels save `.mp4`; photo posts still save their photos |
   | **Images** | `Download images (N)` | every photo of every selected item, all carousel slides |
   | **Both** | `Download video + images (N)` | reels → video, posts → photos, in one run |
   | **Audio** | `Download audio (N)` | `.mp3` only |

   Files land in `downloads/<handle>/video`, `/audio`, `/images`. A post is never sent to
   yt-dlp as a video: it has no video formats, so its photos are saved instead.
5. **Select videos / Select images** mark only that kind of row (and jump to its tab);
   **Clear selection** empties both.
6. **Calendar** opens a month-by-month view of when things were posted — hover a day for
   the count, click a day to filter the list to it.
7. **Fetch all covers** backfills previews for the bundled 556-link archive; it is
   resumable and skips covers that already exist.
8. **Dark theme / Light theme** swaps the palette in place in about 55 ms; the choice is stored in
   `~/.sugar-scraper/ui.json`.

Keyboard and mouse: **Space** toggles the checkbox on the focused row, **Ctrl+C** copies
the selected links, **double-click** opens the post, right-click gives
copy / download video / download audio / download images / open.

## CLI

The `sugar` command is a thin wrapper around `python -m sugarscraper`; both forms work.

| Command | What it does |
| --- | --- |
| `sugar login [--browser firefox\|chromium] [--force]` | Import the Firefox session, or log in inside the automation browser |
| `sugar scrape` | Collect every reel link (and posts with `--posts`), newest first |
| `sugar sync [-n N] [--posts]` | Login, then collect only new links until a stored one is reached |
| `sugar run [-n N] [--posts] [-o DIR]` | Same as `sync`, then download only the new links |
| `sugar list [-u HANDLE] [-n N]` | Print the stored links |
| `sugar history [-u HANDLE] [--forget SHORTCODE] [--clear]` | Show what has already been downloaded |
| `sugar download [SELECTION] [--force]` | Download saved items (`--force` skips the “already downloaded” question) |

`scrape`, `sync` and `run` share these options: `-u/--username`, `--browser`,
`--headless`, `--max-scrolls` (default 600), `--posts`, `--debug`.

```bash
# One command: login -> scrape new links -> download them.
sugar run

# Reels only, five at most.
sugar sync -n 5

# Include regular posts (photo posts and carousels) as well as reels.
sugar sync --posts

# If yt-dlp is handed an empty reply, the post is opened in a real browser and read from the page's own JSON (`PolarisPostRootQuery`) instead — that still carries the video and every carousel photo while the private API is rate limited.
# Download modes are mutually exclusive; each writes to its own folder.
sugar download 1 --video        # mp4 only          -> video/
sugar download 1 --images       # photos only       -> images/
sugar download 1 --audio        # mp3 only          -> audio/
sugar download all --both       # reel videos + post photos in one run

# Any selection form works: 1, 1-5, all, or a full post URL.
sugar download https://www.instagram.com/angelina.zhq/reel/DgdAa94Rnv5/

# Any handle works; archives never mix.
sugar scrape -u some.friend
sugar list -u some.friend
sugar download -u some.friend 1
```

With no format flag, a reel saves as video and a `/p/` post saves as photos.
Asking for two formats at once is refused: `Choose only one of --video, --images.`

## Download history

Sugar Scraper remembers what it has already saved, so a second pass over the same profile
does not download the same reel twice. The record lives in
`~/.sugar-scraper/data/history.json` and is written when a download finishes — it is built
from the app's own links, never by listing the downloads folder.

- Rows that are already in the history show a `✓` in front of the date and are dimmed.
- **Select videos** / **Select images** still select everything. When you press the download
  button, a dialog says how many of the picked items were saved before and asks whether to
  fetch them again — **Yes** re-downloads them, **No** cancels and touches nothing.
- **History** (top bar) opens the list with a **cover thumbnail on every row**: download again,
  open the file or its folder, or forget an entry.
- A download runs in the background: the window stays usable, **Open downloads** works while it
  runs, and the ACTIVITY strip grows a progress bar that names the item being fetched
  (`Downloading 3 / 12 · DgdAa94Rnv5 · 64%`).
- The CLI asks the same question (`Download them again? [y/N]`); `--force` skips the question.
  `sugar history` prints the list, `--forget` / `--clear` prune it.

![Download history window](docs/history.png)

**Quality is the maximum the post offers.** Video is fetched as the largest
separate video+audio pair (1080p DASH where the reel has it) and muxed to mp4 with
the bundled ffmpeg; photos use the widest `image_versions2` candidate (3024×4032 on
a typical post); audio is the best stream transcoded to 192 kbps mp3.

## How the ordering works

The collector opens the profile in a logged-in browser, scrolls until the grid stops
growing, and records the shortcode of every link as it appears — `/reel/` links always,
`/p/` links when posts are included. Instagram's own XHR/fetch responses are parsed
alongside, which gives each shortcode an upload timestamp. The list is sorted by timestamp
descending.

Sorting by timestamp rather than screen position matters because **pinned posts** stay at
the top of the grid regardless of age. If a timestamp is missing, the link falls back to
grid order and lands after the dated entries.

Instagram does not always include `taken_at`. When it is missing the timestamp is derived
from the shortcode: shortcodes are base64-encoded media IDs whose upper bits are the
upload time. Those dates are marked with `~` and stored with `"estimated": true`. The
derived values are monotonic with upload order, so newest-first stays correct.

Every save deduplicates by shortcode. `sync` uses that same key as a stopping rule:
because the grid is newest-first, reaching a stored link means the older ones are already
in the archive. With **Also collect posts** that stopping rule is disabled, because posts
are interleaved with reels in one timeline — the scan goes on, then known reels are
filtered out of the result.

## Posts and images

Instagram labels reels with `product_type: "clips"` and everything else (`feed`,
`carousel_container`) is a regular post. Only reels are collected by default; `--posts` /
**Also collect posts** widens the net to `/p/` links, which is where photo posts and
carousels live.

Downloading images never goes through yt-dlp's video path — an image post has no video
formats, and yt-dlp correctly reports `There is no video in this post`. Instead:

1. If the post is a carousel that yt-dlp can describe, its per-slide metadata is used.
2. Otherwise the post is opened in a real browser and the **widest** candidate in each
   `image_versions2` set wins, with `display_url` and finally `og:image` as fallbacks.

Photos are written as `<shortcode>.jpg` (single) or `<shortcode>_01.jpg`, `_02`, …
(carousel), deduplicated by content hash and size-capped at 24 MB per file.

## Previews

Covers are never committed to the repo. For each reel or post the GUI asks Instagram's
oEmbed endpoint for a 640 px thumbnail; if that fails it uses the URL captured during sync,
and for older links without one it falls back to yt-dlp's thumbnail-only mode.

Every cover is re-encoded with Pillow into a 48×72 list thumbnail and a preview capped at
260×400, JPEG quality 72 and 64. A typical preview is 8–15 KB, so the 556-link archive is
roughly 5–8 MB of cache. Previews live under `~/.sugar-scraper/thumbnails/`; the archive
itself never contains image files. Failures go into a 6-hour backoff.

## Shared feed (optional)

Friends can share one archive automatically. Sharing is on for `angelina.zhq` only; other
handles stay local. For that account each sync first pulls the shared list and merges it by
shortcode, then pushes the local archive back. GitHub is the storage, but anonymous writes
are refused, so a small Cloudflare Worker holds the token — see
[`worker/README.md`](worker/README.md).

- Override the endpoint with `SUGARSCRAPER_FEED_URL` or
  `~/.sugar-scraper/remote.json` (`{"feed_url": "...", "key": "..."}`).
- `SUGARSCRAPER_NO_REMOTE=1` disables sharing on a machine.
- Pulls and publishes are best-effort: if the Worker is down, sync still works.

## Updating

The installed Windows app only talks to GitHub when you press **Check for updates**. Nothing is
checked on launch and nothing installs by itself. If a newer release exists the dialog offers to
download and install it; **No** keeps the version you have and the button returns to
*Check for updates*, so you can update another day (or never). Accepting downloads the installer,
runs it silently, and reopens the app. From v0.1.13 on the helper waits for the app to exit and
verifies the new version. User data in `%USERPROFILE%\.sugar-scraper\` and `downloads\` is
never touched.

Releases are read from **this** repository — `sugarscraper/updater.py` names
`OKNEESUH/Sugar-scraper` and expects an asset called `sugarScraper-Setup.exe` on the latest
release. To publish one: tag `vX.Y.Z`, then attach the built `sugarScraper-Setup.exe`.

Portable copies do not auto-update: replace the folder, then run `install.bat` again.

## Where things live

| Path | Contents |
| --- | --- |
| `~/.sugar-scraper/profiles/firefox/` | Playwright Firefox profile |
| `~/.sugar-scraper/cookies.txt` | Netscape cookie jar imported from Firefox, used by yt-dlp |
| `~/.sugar-scraper/thumbnails/` | compressed JPEG covers, fetched on your machine |
| `~/.sugar-scraper/data/<username>/links.json` | per-account newest-first list with timestamps |
| `~/.sugar-scraper/data/<username>/links.txt` / `.csv` | plain URL list / spreadsheet export |
| `~/.sugar-scraper/data/state.json` | last account used |
| `~/.sugar-scraper/ui.json` | `{"theme": "light"}` or `{"theme": "dark"}` |
| `~/.sugar-scraper/remote.json` | optional shared-feed URL and publish key |
| `sugarscraper/seed/links.json` | bundled archive used until `angelina.zhq` is first saved |
| `./downloads/<username>/video/` | downloaded `.mp4` files |
| `./downloads/<username>/audio/` | downloaded `.mp3` files |
| `./downloads/<username>/images/` | downloaded post photos |

Override the app directory with `SUGARSCRAPER_HOME`, the download directory with
`SUGARSCRAPER_DOWNLOADS`. On the CLI, `-o` overrides the per-account folder.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| "Not logged in" every time | Log in to Instagram in Firefox, then `sugar login`. Firefox's cookie DB can be locked while it runs — close it, or use `sugar login --force`. |
| **Also collect posts** finds nothing new | The scan now runs the whole timeline; give it longer (`--max-scrolls 200`) and check the log for `Found N new link(s)`. If the count is 0, the account may genuinely have no `/p/` posts. |
| Images mode "saved 0 photo(s)" | That post has no photo payload the page exposes (deleted media / age-gated). Try the post URL directly with `--images`; if it still fails, the post needs a fresh session. |
| `There is no video in this post` | Expected for photo posts: they have no video formats. The GUI routes them to images automatically; on the CLI use `--images` or `--both`. |
| Dates show `unknown` or the list is short | `sugar scrape --debug` prints the parsed responses, date fields and counts. `~` marks estimates derived from the shortcode. |
| `sugar scrape` finds 0 reels | The profile may have no reels, or Instagram changed its markup. Try `browser-snippet.js`; if that finds none either, open the tab manually. |
| Download says login required | Session expired. Re-run `sugar login`; `cookies.txt` is rewritten on every browser run. |
| `Executable doesn't exist` from Playwright | Run `direnv allow` (or `nix develop`) so `PLAYWRIGHT_BROWSERS_PATH` is set; for pip installs run `playwright install firefox`. |
| Installer exits instantly, no log | You ran it from a OneDrive-synced path. Copy it to `Downloads` and run it there. |
| App starts, then the launcher cannot find Python | The install directory was deleted or moved after setup. Re-run the installer into a stable path such as `%LOCALAPPDATA%\Programs\sugarScraper`. |

## Project layout

```
sugar-scraper/
├── sugarscraper/
│   ├── browser.py      # Playwright profiles + cookie export
│   ├── firefox.py      # reads cookies.sqlite from your real Firefox
│   ├── collect.py      # scrolling, response capture, reels + posts, date ordering
│   ├── download.py     # yt-dlp video/audio wrapper + image downloader
│   ├── thumbs.py       # cover-only fetch + JPEG compression
│   ├── store.py        # JSON / CSV / TXT output + bundled seed fallback
│   ├── history.py      # what was already downloaded, per account
│   ├── remote.py       # shared feed pull/publish + sanitizing
│   ├── updater.py      # GitHub release check + silent installer handoff
│   ├── gui.py          # Tkinter desktop UI (light/dark, tabs, calendar)
│   └── seed/links.json # shipped scraped archive
├── worker/             # Cloudflare Worker that merges feeds into GitHub
├── installer/          # Inno Setup wizard + hidden Python/PyPI/browser setup
├── tools/              # Windows update diagnostics
├── docs/               # screenshots used by this README
├── tests/              # offline unit tests (unittest, no network)
├── .github/            # CI matrix, installer workflow, issue templates
├── browser-snippet.js  # no-install console version
├── CHANGELOG.md
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── .editorconfig
├── LICENSE             # MIT, for the changes in this fork
├── NOTICE
├── SECURITY.md
└── README.zh-CN.md     # 中文说明
```

## Credits

| | |
| --- | --- |
| **Original project** | [`lem0nbleach/sugar-scraper`](https://github.com/lem0nbleach) — collector, response parsing, shortcode timestamp decoding, Firefox cookie import, archive layout, shared feed, Inno Setup scaffolding, and the README this one is modelled on. |
| **This fork** | post (`/p/`) collection, photo downloads, `--video` / `--audio` / `--images` / `--both`, Videos/Posts tabs, light & dark themes, posting calendar, rounder UI, installer fixes (reuse an existing Python 3.12, mirror fallback when python.org is blocked). |

If you use this project, please credit the original author too — see [NOTICE](NOTICE).

## License

Everything added in this fork is **MIT licensed** — see [LICENSE](LICENSE). That covers the
post collector, the photo downloader, the tabbed UI, the themes, the calendar, the download
history, the installer fixes and this documentation.

The original project (`lem0nbleach/sugar-scraper`) ships **no license file**, which means
those parts remain all rights reserved by their author; nothing here grants you rights to
redistribute the upstream code on its own. [NOTICE](NOTICE) spells out the split. If the
upstream author later adds a license, their license governs the parts they wrote.

---

[中文说明](README.zh-CN.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md)
