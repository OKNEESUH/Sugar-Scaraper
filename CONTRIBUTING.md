# Contributing

Thanks for looking. This is a small, single-purpose tool; the most useful contributions are
bug reports with a log and small, focused patches.

By taking part — issues, discussions, pull requests — you agree to the
[Code of Conduct](CODE_OF_CONDUCT.md).

## Before you start

- **Credit stays with upstream.** This project is a continuation of
  [lem0nbleach/sugar-scraper](https://github.com/lem0nbleach/sugar-scraper). Keep the
  attribution in `README.md` and `NOTICE` intact.
- **Never commit personal data.** No `downloads/`, no `~/.sugar-scraper` content, no
  cookies, no scraped archives of someone else's account, no screenshots that show a
  logged-in session or your handle unless you are fine with that.
- **Respect the Terms of Use.** Anything that helps circumvent Instagram's rate limits,
  login challenges or private accounts will be rejected.

## Development setup

```bash
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e .
playwright install firefox
python -m sugarscraper.gui      # or: sugar-gui
```

On Nix, `direnv allow` gives you everything already.

## Tests

The suite runs without a browser and without network access:

```bash
python -m unittest discover -s tests -v
```

What it covers: shortcode/kind parsing, timestamp derivation, the `Reel` record shape,
image-URL scanning, archive round-trips and the CLI surface. If you change behaviour,
add an assertion — the tests are plain `unittest`, no fixtures to learn.

## Style

- Python 3.10+, standard library first, `from __future__ import annotations` at the top.
- No new runtime dependency unless it is unavoidable; the Windows installer has to stay
  small and fast.
- Windows is the primary target: avoid POSIX-only paths, and test the installer path when
  you touch `installer/`.
- Keep the UI text in English, lowercase-ish, and free of exclamation marks — the app is a
  tool, not a product.

## Pull requests

1. One logical change per PR; if it changes behaviour, update `README.md` and add a
   `CHANGELOG.md` entry under an "Unreleased" heading.
2. Say what you tested (platform, Python version, CLI or GUI path).
3. If the change is visual, attach a screenshot in both themes.

## Reporting bugs

Open an issue with:

- what you ran (`sugar …` or the exact GUI path),
- the log lines from the ACTIVITY pane or `sugar scrape --debug`,
- your OS and `python --version`,
- and never paste cookies or `cookies.txt`.

Security issues: see [SECURITY.md](SECURITY.md) — please do not open a public issue for
those.
