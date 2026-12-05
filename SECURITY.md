# Security

This tool handles a real Instagram session, so treat the local state as a credential.

## What is stored where

| Path | What it is | Sensitivity |
| --- | --- | --- |
| `~/.sugar-scraper/profiles/firefox/` | a Playwright Firefox profile with Instagram cookies | **high** — full account access |
| `~/.sugar-scraper/cookies.txt` | the same session as a Netscape cookie jar, used by yt-dlp | **high** |
| `~/.sugar-scraper/data/` | links and timestamps, no credentials | low |
| `~/.sugar-scraper/thumbnails/` | compressed covers | low |
| `downloads/` | downloaded media | your call |

Nothing is uploaded anywhere except: the Instagram requests the tool makes on your behalf,
the optional shared feed (only for the configured account, and only link lists), and
GitHub Releases lookups for the updater.

## Reporting a vulnerability

Open a private report through GitHub's **Security → Report a vulnerability** tab, or email
the maintainer listed in the repository profile. Please do not open a public issue for
anything that could leak a session, bypass a login wall, or write outside the documented
paths.

Include the version (`sugar --version` or the GUI title bar), the platform, and the
smallest reproduction you can manage. Please redact cookies, tokens and handles.

## Known trade-offs

- The app imports cookies from your own Firefox profile. That is deliberate — it means the
  tool never sees your password — but it also means anyone who can read
  `~/.sugar-scraper/` can act as you on Instagram. Use full-disk encryption, and delete the
  directory when you stop using the tool.
- The Windows installer is **not code-signed**. Verify the source you built it from, or
  build it yourself with `installer\build-installer.bat`.
- The shared feed stores link lists in a public GitHub repository and a Cloudflare Worker
  holds the write token. Only the configured account is shared, and shares are sanitized,
  but treat "shared" as public.
