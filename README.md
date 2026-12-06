# Sugar Scraper

<p align="center"><em>One profile. Every reel and post. On your disk, at the size Instagram serves.</em></p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows-0078D4">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-2ea44f">
  <img alt="Changelog" src="https://img.shields.io/badge/changelog-0.2.14-555">
</p>

Sugar Scraper is a small Windows desktop app that keeps a copy of **one public Instagram profile**: it collects the links once, remembers which ones you already saved, and downloads the videos and photos you pick — no browser extension, no cloud, no account of ours.

The whole loop is four ideas:

1. **Collect** — a real browser opens the profile grid and records every `/reel/` and `/p/` link, newest first.
2. **Browse** — the app shows those links with their covers, dates, and a search box, so you can see what you have before you download anything.
3. **Download** — one button for the current tab, or right-click for a specific format; files land in a folder per account.
4. **Remember** — the archive keeps growing, the download history keeps the app from saving twice, and "Recent" keeps the handles you use.

| | |
| --- | --- |
| **Collect** | Reels only, or reels + photo posts (`--posts`). Scrolls the grid itself, skips pinned duplicates, stops early when it reaches links it already has. |
| **Browse** | Two tabs (*Videos* / *Posts*), covers decoded in the background, search, sort by post date or collection order, checkboxes, keyboard `Space` / `Return`. |
| **Download** | Video (mp4), audio (mp3), photos (every carousel slide), or video + photos in one pass. Up to the largest rendition Instagram serves. |
| **Remember** | Download history with ✓ marks and a confirm dialog; *Recent* accounts; a posting calendar; a shared feed you can pull from. |
| **Stay out of the way** | Downloads run in worker threads with a progress bar, the window stays usable, and nothing is written outside `~/.sugar-scraper` + your downloads folder. |

---

## Install

### Windows installer (recommended)

Download **`sugarScraper-Setup.exe`** from the [latest release](https://github.com/OKNEESUH/Sugar-scraper/releases/latest) and run it **from a local folder** such as *Downloads* — running it out of a OneDrive-synced folder can block its temp directory.

- Installs per user, no admin rights, `%LOCALAPPDATA%\Programs\sugarScraper`.
- Bundles Python 3.12 and ffmpeg, so a clean machine needs nothing else.
- Start menu entry: **Sugar Scraper**.

### Portable zip

Grab `sugar-scraper-<version>.zip`, unzip anywhere, and run:

```bash
python -m pip install -r requirements.txt
python -m playwright install firefox
python -m sugarscraper.gui
```

### From source

```bash
git clone https://github.com/OKNEESUH/Sugar-scraper
cd Sugar-scraper
python -m pip install -e .
python -m playwright install firefox
sugar-gui        # or: sugar --help
```

Python 3.10 or newer. On Linux/macOS, Playwright needs its own system packages (`playwright install-deps`).

---

## Quick start

```text
1. Open the app → Log in (opens Firefox on instagram.com; log in there, come back).
2. Type the handle (or pick one under RECENT) → press Sync.
3. The grid is collected; covers fill in; the counter says how many links you have.
4. Pick the Videos or Posts tab, check what you want, press the pink button.
5. Files are in Downloads → <handle> → video / audio / images.
```

---

## The window, in one pass

![Main window, light theme](docs/window-light.png)

- **Top bar** — brand, search, *Update* (checks only when you click), *History*, *Refresh*, theme toggle.
- **ACCOUNT** — the handle field, *Load*, *Log in*, *Sync*. Sync is the one that talks to Instagram.
- **RECENT** — the last few handles as chips; *Manage recent…* opens the full list.
- **CAPTURE / SELECT** — *Also collect posts*, *Fetch all covers*, *Select videos*, *Select images*, *Clear selection*.
- **TOOLS** — *Calendar* (posting calendar) and *Downloads* (opens the folder).
- **The list** — two tabs, one row per link, cover + date + link + copy cell. `✓` means it is already in your history.
- **Preview card** — cover, date, link, the main download button, and *Fetch cover / Copy link / Open*.
- **ACTIVITY** — a log with a progress bar: `Downloading 7 / 12 · DgdAa94Rnv5 · 64%`.

Dark theme is a different palette, not a different layout:

![Main window, dark theme](docs/window-dark.png)

---

## Downloading

### The tab picks the format

There is no global format switch any more. A row selected in **Videos** downloads a video; a row selected in **Posts** downloads its photos; a mixed selection becomes **Download video + images**. The button text always tells you what will happen and how many rows are included.

Audio is still one right-click away (*Download audio*), or `--audio` on the CLI.

### Quality

- **Video** — yt-dlp is asked for `bestvideo+bestaudio`, so it picks the largest *separate* video stream and muxes it with the best audio in the bundled ffmpeg. In practice that is **1080×1920** for reels (a plain progressive download tops out at 720p). Example: 5,625,848 B / 1080×1920 / 1647 kb/s for one 26 s reel.
- **Photos** — the photo URLs are read from the post page's own JSON and the *widest* candidate wins, so carousel slides land as the original (3024×4032 in our test post, ~1.9–2.1 MB each).
- **Fallback** — if the private API answers with an empty body, the post is opened in a real browser and the media is read from the rendered page JSON. Cookies are only ever attached to `instagram.com`, `cdninstagram.com`, `fbcdn.net`.

### Reels, posts, carousels

- Reels are `/reel/<code>/`, product type `clips`, one video.
- Photo posts are `/p/<code>/`, either one photo or a carousel (2–20 slides, `carousel_media[]`).
- Mixed carousels exist; `--images` takes the photos, `--video` takes the clip only.
- The **first** sweep with *Also collect posts* walks the whole grid once (so older photo posts behind known reels are found); after that, Sync stops as soon as it reaches links it already has.

### History

![Download history](docs/history.png)

Every save is recorded in `~/.sugar-scraper/data/history.json` (shortcode, kind, mode, files, timestamp). The list shows `✓` for those rows, and *Select videos* / *Select images* still selects them — if you press download with already-saved rows in the selection, the app asks first:

> 3 of the 12 selected items are already in your download history. Download them again?

*Cancel* leaves everything alone; *Yes* re-downloads. The **History** window shows the entries with their covers and offers *Download again / Open file / Open folder / Forget*.

### Recent accounts

![Recent accounts](docs/recent.png)

Handles you load are remembered in `~/.sugar-scraper/data/searches.json` (max 30, newest first). The sidebar shows the last three as chips; **Manage recent…** lists all of them with *Use* and *✕*, plus *Clear all*. Nothing is read from your downloads folder.

---

## Posting calendar

![Posting calendar](docs/calendar.png)

*Calendar* opens a month grid coloured by how many links were posted that day. Hover for the count, click a day to copy its links (or to filter the list to that day, depending on where you click). Years with no links do not appear.

---

## Command line

Everything the window does is a subcommand; the CLI is handy for cron jobs and for scripted cleanup.

```text
sugar login                  log in to Instagram once, saving cookies
sugar scrape [-u NAME]       collect links (add --posts for photo posts too)
sugar sync [-u NAME]         collect, then fetch the newest ones
sugar run [-u NAME] [-n N]   collect → fetch → download in one go
sugar list [-u NAME]         print the archive as a table
sugar download <link>…       download specific links
sugar history [-u NAME]      show / --forget / --clear the download history
```

Useful flags:

| Flag | Meaning |
| --- | --- |
| `--posts` | include photo posts and carousels, not only reels |
| `--video` / `--images` / `--both` | restrict or combine the formats (mutually exclusive on the download command) |
| `--audio` | download only the audio track (mp3) |
| `--force` | download even links already in the history |
| `-o/--output DIR` | where files go for this run |
| `-n/--count N` | how many new links `run` should fetch |

Examples:

```bash
sugar sync -u angelina.zhq                     # collect new reels
sugar sync -u angelina.zhq --posts             # … including photo posts
sugar download https://www.instagram.com/reel/DgdAa94Rnv5/ --video
sugar download https://www.instagram.com/p/DfNS14Eksao/ --images -o D:\media
sugar download all --both                      # every reel + every post photo
```

---

## Where things live

| Path | Contents |
| --- | --- |
| `%LOCALAPPDATA%\Programs\sugarScraper` | installed app (installer) |
| `~/.sugar-scraper/cookies.txt` | the Firefox session imported by Playwright (treat as a password) |
| `~/.sugar-scraper/data/<handle>/links.json` | the archive per account (`links.csv` / `links.txt` alongside) |
| `~/.sugar-scraper/data/history.json` | download history |
| `~/.sugar-scraper/data/searches.json` | remembered handles |
| `~/.sugar-scraper/thumbnails/` | covers, compressed to 48×72 (list) and 260×400 (preview) |
| `./downloads/<handle>/video` `audio` `images` | the files, one folder per format |

Set `SUGARSCRAPER_HOME` / `SUGARSCRAPER_DOWNLOADS` to move the app data or the output folder.

---

## Performance notes

Numbers measured on a 556-link archive:

| Action | Before | Now |
| --- | --- | --- |
| Render 556 rows with real covers | 962–1,069 ms blocking | **59 ms**, covers arrive in the background |
| Typing 5 characters in search | 5 rebuilds | **1 rebuild** (120 ms debounce) |
| Switching light/dark | full UI rebuild, 381 ms | **in-place palette swap, 55 ms** |
| Second download in a batch | new browser each time | **shared browser (~2.4 s saved per post)** |
| Carousel of 3 photos | sequential | **5 at a time** |

---

## When something goes wrong

| Symptom | What to do |
| --- | --- |
| *No links yet* after Sync | Log in first; Instagram needs a session for the grid. `Log in` opens Firefox. |
| `Skipping … already in history` (CLI) | Expected. Use `--force`, or confirm in the dialog in the app. |
| `There is no video in this post` | That link is a photo post. Use `--images`, or let the Posts tab route it. |
| Everything fails at once | Instagram is rate-limiting this IP. Wait a few minutes, keep cookies fresh (`Log in`), retry. |
| Installer exits instantly | Run it from a local folder, not from OneDrive. |
| *Keeping v0.2.14* after Update | You chose not to update. The button only checks when pressed. |

---

## Project layout

```text
sugarscraper/
  gui.py         Tkinter window, list, previews, downloads, themes
  collect.py     Playwright collection of reel/post links
  download.py    yt-dlp + page-JSON fallbacks for video, audio, images
  history.py     saved-item bookkeeping
  searches.py    remembered handles
  store.py       per-account archive (json/csv/txt)
  thumbs.py      cover download + compression
  browser.py     Playwright profile, cookie import/export
  cli.py         subcommands
  updater.py     GitHub release check (on demand)
installer/       Inno Setup script, icon, setup-env.ps1
tests/           offline unit tests
docs/            screenshots used by this README
```

---

## Credits and licence

Built on **[lem0nbleach/sugar-scraper](https://github.com/lem0nbleach/sugar-scraper)** — same idea, same skeleton (Playwright collection, per-account archive, cover previews). This repository reworks the UI, adds photo-post collection, the three download modes, history, remembered accounts, the calendar and the in-place theme swap. Not affiliated with, nor endorsed by, the original author.

Original work © lem0nbleach. Additions in this repository are MIT licensed (see [LICENSE](LICENSE)); the upstream project itself ships no licence, so its code remains all rights reserved.

Instagram is a trademark of Meta. This tool is for personal archiving of content you can already see; respect Instagram's Terms of Use and the rights of the people who posted the media.
