# sugarScraper Windows installer

Builds a standard Inno Setup wizard with:

- per-user install (no admin/UAC)
- a Start Menu shortcut that Windows Search indexes
- an optional desktop shortcut
- an uninstaller
- the app plus the bundled 556-reel seed archive

## Build

1. Install [Inno Setup 6.3+](https://jrsoftware.org/isdl.php) on Windows.
2. Double-click `build-installer.bat`, or run:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\build-installer.ps1
   ```

3. The setup executable is `output\sugarScraper-Setup.exe`.

The installer downloads Python 3.12 from python.org, then the Python packages and
Playwright's Firefox, so the target PC needs internet. Uninstall keeps
`{app}\downloads` and `%USERPROFILE%\.sugar-scraper` (cookies and data).

If setup fails, open `setup.log` in the install directory; it records the exact
failing command. The setup is not code-signed, so Windows may show SmartScreen:
**More info → Run anyway**.

## Release automation

Pushing a tag matching `v*` runs the **Build Windows installer** workflow. It
builds `sugarScraper-Setup.exe`, uploads it as an Actions artifact, and attaches
it to the matching GitHub release (creating the release if needed).

```sh
git tag -a v0.1.3 -m "sugarScraper v0.1.3"
git push origin main v0.1.3
```
