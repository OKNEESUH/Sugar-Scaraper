# Sugar Scraper

One window for one Instagram profile. It walks the profile, keeps a local archive of every
reel and post it finds, shows you the covers, and saves the files into folders you can
actually open.

> **Built on [`lem0nbleach/sugar-scraper`](https://github.com/lem0nbleach/sugar-scraper).**
> The collector, the Firefox-session import, the archive format and the command line come
> from [@lem0nbleach](https://github.com/lem0nbleach). This fork adds the desktop UI and
> the rest of the profile. It is not affiliated with or endorsed by the original author.

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-4B5563)](#install)
[![License: MIT](https://img.shields.io/badge/license-MIT-FB7299)](LICENSE)
[![Release](https://img.shields.io/badge/release-0.2.14-FB7299)](CHANGELOG.md)

| Light | Dark |
| --- | --- |
| ![Main window, light theme](docs/window-light.png) | ![Main window, dark theme](docs/window-dark.png) |

| Download history | Posting calendar |
| --- | --- |
| ![History window with cover thumbnails](docs/history.png) | ![Calendar of posting days](docs/calendar.png) |

## What you get

- **Collect** — every reel link, and with one checkbox every regular post too. Ordered by
  post date, newest first, de-duplicated by shortcode, safe to run again.
- **See** — 48x72 covers in the list, a 260x400 preview beside it, a posting calendar, and
  a search box that filters as you type.
- **Keep** — video as `.mp4`, audio as `.mp3`, every photo of a post (all carousel slides)
  as `.jpg`, in `downloads/<handle>/video|audio|images`.
- **Remember** — what you already downloaded, and which handles you have worked with, so a
  second pass does not start from scratch.

## Install

### Windows installer (recommended)

Download `sugarScraper-Setup.exe` from the [latest release](https://github.com/OKNEESUH/Sugar-scraper/releases/latest)
and run it. It installs per user into `%LOCALAPPDATA%\Programs\sugarScraper`, so no
administrator rights are needed, and it puts **Sugar Scraper** in the start menu.

The setup prepares a private Python environment for the app: it reuses a Python 3.12 that
is already on the machine when it can find one, otherwise it downloads the official
installer (with a mirror fallback), then installs the dependencies and the Playwright
browser used for the fallback reader. Run the setup from a local folder such as
`Downloads`; launching it from a OneDrive-synced folder can make Windows refuse the
temporary directory it needs.

### Portable zip

Unzip the release zip, then:

```bash
python -m pip install -r requirements.txt
python -m playwright install firefox
python -m sugarscraper.gui
```

### From source

```bash
git clone https://github.com/OKNEESUH/Sugar-scraper.git
cd Sugar-scraper
python -m venv .venv
.venv/Scripts/python -m pip install -e .
.venv/Scripts/python -m playwright install firefox
.venv/Scripts/sugar-gui
```

Linux works the same way (`bin/sugar`, `bin/sugar-gui`, or `nix develop` with the bundled
flake).

## First run

1. Type a handle in **ACCOUNT** (or paste a profile link) and press Enter or **Load**.
2. Press **Sync**. If you also want photo posts and carousels, tick **Also collect posts**
   first. The first posts run scrolls the whole grid once so older posts are found.
3. **Videos · N** and **Posts · N** are two tabs; check rows, or use **Select videos** /
   **Select images** to mark a whole tab at once.
4. Pick a mode under **Download only** and press the big button. A mixed selection becomes
   `Download video + images`.
5. **History** lists what was saved earlier, **Calendar** shows which days have posts, and
   **Recent** brings back a handle you used before.

## Download modes

| Mode | Saves | Folder |
| --- | --- | --- |
| Video | the reel's `.mp4` | `downloads/<handle>/video/` |
| Audio | the reel's `.mp3` (192 kbps) | `downloads/<handle>/audio/` |
| Images | every photo of a post, every carousel slide | `downloads/<handle>/images/` |
| Video + images | both of the above in one run | both folders |

Reels save video, posts save photos, and a post always ends up as photos even if the mode
says video. Audio is the only mode that never falls back to images.

## Quality

- **Video**: the largest pair of separate video and audio streams Instagram offers, muxed
  to mp4 with the bundled ffmpeg. When a reel carries a 1080x1920 DASH variant that is what
  you get, not the pre-merged 720p file.
- **Photos**: the widest candidate the post advertises, so a carousel slide lands as the
  3024 px original instead of a 150 px thumbnail.
- **Audio**: mp3 at 192 kbps, extracted with the same bundled ffmpeg.

## Download history

Every successful save is recorded in `~/.sugar-scraper/data/history.json`, per account and
per mode. Rows you already saved show a green check in front of the date and are dimmed.
Selecting them again is allowed: the app asks before it downloads them a second time, and
**History** offers *Download again*, *Open file*, *Open folder* and *Forget*.

The same data drives `sugar history` and `sugar download --force` on the command line. It
never scans the download folders; it only knows what this app saved.

## Remembered accounts

Handles you load or sync are remembered in `~/.sugar-scraper/data/searches.json` (last 30,
most recent first). The **RECENT** section shows the last three as one-click chips, and
**Manage recent…** opens the full list with *Use*, *✕* and *Clear all*. Nothing is copied
from disk; the list is this app's own history.

## Command line

```bash
sugar login                      # reuse the Instagram session from Firefox
sugar scrape --posts             # collect every reel and post link
sugar sync                       # scrape until a known link is reached
sugar run --posts -n 5           # scrape new links, then download five
sugar list                       # newest first
sugar download 1-5 --video       # video of the five newest
sugar download all --images      # photos of every post in the archive
sugar download all --both        # reel videos and post photos in one run
sugar history --forget ABC123    # forget one saved item
sugar history --clear            # forget the account's history
```

`--video`, `--audio` and `--images` are mutually exclusive (`--both` is the exception);
each writes to its own folder. `--force` skips the "already downloaded" question.

## Where things live

| Path | What |
| --- | --- |
| `~/.sugar-scraper/cookies.txt` | the Instagram session imported from Firefox (sensitive) |
| `~/.sugar-scraper/data/<handle>/links.json` | the archive: shortcode, url, kind, posted_at |
| `~/.sugar-scraper/data/history.json` | what was downloaded, per account and mode |
| `~/.sugar-scraper/data/searches.json` | remembered handles |
| `~/.sugar-scraper/data/posts-backfill.json` | one-time marker for the unrestricted posts sweep |
| `~/.sugar-scraper/thumbnails/` | compressed covers, 48x72 and 260x400 |
| `~/.sugar-scraper/profiles/firefox/` | the Playwright profile used for the fallback reader |
| `downloads/<handle>/video\|audio\|images/` | the files |

## Performance

The window is built for a 500+ row archive on a laptop:

- Thumbnails and previews decode on worker threads, never on the UI thread. Rendering 556
  rows with real covers used to block for about **1.07 s**; it now returns in **59 ms** and
  fills the covers as they arrive (48 decodes in flight, viewport rows first).
- The search box coalesces keystrokes for 120 ms, so typing five characters rebuilds the
  list once instead of five times.
- Cover caches survive a refresh, so a sync no longer re-decodes the grid.
- A batch of downloads shares one Playwright browser (about 2.4 s saved per extra post) and
  carousel slides are fetched five at a time.
- Light/dark swaps the palette in place in about 50 ms.

## Limits and privacy

- Instagram's Terms of Use prohibit automated scraping. Use this on an account you own or
  have permission for, and do not re-publish other people's media.
- Everything stays on this machine: the archive, the covers, the history and the session
  file. The app talks to Instagram, and to GitHub only when you press **Update**.
- Rate limits happen. When the private API answers with an empty body, the post is opened in
  a real browser and read from the page's own JSON; when even that fails, the log says so
  instead of pretending to have saved a file.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `Log in, then return here and press Enter.` | Press **Login**, finish the sign-in, come back. |
| `No cover saved yet` | Press **Fetch previews** or **Fetch cover**. |
| Download says `0 file(s) saved` | The post may be private or the session expired; press **Login** and retry. |
| Installer exits instantly, no log | Run it from `Downloads` or another local folder, not from OneDrive. |
| `Python Launcher ... No Python at ...` | The install folder was moved or cleaned; reinstall over it. |

## Project layout

```
sugarscraper/      collector, downloader, archive, history, search history, Tk UI
installer/         Inno Setup script and the Python bootstrap
worker/            the optional shared feed on Cloudflare Workers
feeds/             a published archive used as an offline seed
bin/               launcher scripts
tests/             offline unit tests (42)
docs/              screenshots used by this README
```

## Credits

| Role | Credit |
| --- | --- |
| Original project | [lem0nbleach/sugar-scraper](https://github.com/lem0nbleach/sugar-scraper) |
| Collector, archive format, Firefox import | lem0nbleach |
| Desktop UI, posts, images, history, calendar | this fork |

## License

The additions in this repository are MIT (see [`LICENSE`](LICENSE)). The upstream project
does not carry a license, so its code stays all rights reserved by its author; see
[`NOTICE`](NOTICE) for the details.
