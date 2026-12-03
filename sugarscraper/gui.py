"""Tkinter desktop UI: browse the saved reels and download selected ones."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable

import tkinter as tk
from tkinter import messagebox, ttk

from . import browser, collect, download as downloader, firefox, store
from .cli import DEFAULT_USERNAME


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("sugarScraper")
        self.root.geometry("1040x680")
        self.root.minsize(760, 460)

        self.queue: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.busy = False
        self.rows: list[dict[str, Any]] = []
        self.username = DEFAULT_USERNAME

        self._build()
        self.refresh()
        self.root.after(100, self._drain)

    def _build(self) -> None:
        top = ttk.Frame(self.root, padding=(10, 10, 10, 4))
        top.pack(fill="x")

        self.profile_label = ttk.Label(
            top,
            text=f"@{self.username}",
            font=("TkDefaultFont", 12, "bold"),
        )
        self.profile_label.pack(side="left")

        ttk.Label(top, text="How many:").pack(side="left", padx=(18, 4))
        self.count_var = tk.IntVar(value=1)
        ttk.Spinbox(top, from_=1, to=5000, textvariable=self.count_var, width=7).pack(side="left")

        self.login_button = ttk.Button(top, text="Login", command=self.on_login)
        self.login_button.pack(side="left", padx=(10, 0))
        self.sync_button = ttk.Button(top, text="Sync", command=self.on_sync)
        self.sync_button.pack(side="left", padx=(6, 0))
        self.sync_download_button = ttk.Button(
            top,
            text="Sync + Download",
            command=self.on_sync_download,
        )
        self.sync_download_button.pack(side="left", padx=(6, 0))
        self.refresh_button = ttk.Button(top, text="Refresh", command=self.refresh)
        self.refresh_button.pack(side="left", padx=(6, 0))

        table_frame = ttk.Frame(self.root, padding=(10, 0, 10, 0))
        table_frame.pack(fill="both", expand=True)

        columns = ("index", "posted", "url")
        self.tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="extended",
        )
        self.tree.heading("index", text="#")
        self.tree.column("index", width=55, anchor="e", stretch=False)
        self.tree.heading("posted", text="Posted (UTC)")
        self.tree.column("posted", width=170, anchor="w", stretch=False)
        self.tree.heading("url", text="URL")
        self.tree.column("url", anchor="w", stretch=True)
        self.tree.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.bind("<Double-1>", self.on_double_click)

        bottom = ttk.Frame(self.root, padding=(10, 8, 10, 4))
        bottom.pack(fill="x")
        self.download_button = ttk.Button(
            bottom,
            text="Download selected",
            command=self.on_download,
        )
        self.download_button.pack(side="left")
        ttk.Button(
            bottom,
            text="Open downloads folder",
            command=self.open_downloads,
        ).pack(side="left", padx=(6, 0))
        self.status_label = ttk.Label(bottom, text="")
        self.status_label.pack(side="right")

        log_frame = ttk.LabelFrame(self.root, text="Log", padding=6)
        log_frame.pack(fill="both", expand=False, padx=10, pady=(0, 10))
        self.log = tk.Text(log_frame, height=8, wrap="word", state="disabled")
        self.log.pack(side="left", fill="both", expand=True)
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview)
        log_scroll.pack(side="right", fill="y")
        self.log.configure(yscrollcommand=log_scroll.set)

    def refresh(self) -> None:
        payload = store.load()
        if not payload:
            self.rows = []
            self.tree.delete(*self.tree.get_children())
            self.status_label.config(text="0 reels")
            self.log_line("No links saved yet. Use Sync or `sugar scrape` first.")
            return

        self.username = payload.get("username") or self.username
        self.profile_label.config(text=f"@{self.username}")
        self.rows = payload.get("reels", [])

        self.tree.delete(*self.tree.get_children())
        for index, record in enumerate(self.rows):
            posted = record.get("posted_at")
            if posted:
                posted = posted.replace("T", " ").replace("Z", "")[:16]
                if record.get("estimated"):
                    posted = f"~{posted}"
            else:
                posted = "unknown"
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                values=(index + 1, posted, record.get("url", "")),
            )

        self.status_label.config(text=f"{len(self.rows)} reels")

    def log_line(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def post_log(self, text: str) -> None:
        self.queue.put(("log", text))

    def post_done(self) -> None:
        self.queue.put(("done", None))

    def _drain(self) -> None:
        try:
            while True:
                kind, value = self.queue.get_nowait()
                if kind == "log":
                    self.log_line(str(value))
                elif kind == "refresh":
                    self.refresh()
                elif kind == "done":
                    self._set_busy(False)
        except queue.Empty:
            pass
        self.root.after(100, self._drain)

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        state = "disabled" if busy else "normal"
        for button in (
            self.login_button,
            self.sync_button,
            self.sync_download_button,
            self.refresh_button,
            self.download_button,
        ):
            button.configure(state=state)

    def _run(self, worker: Callable[[], None]) -> None:
        if self.busy:
            return
        self._set_busy(True)
        thread = threading.Thread(target=self._wrap_worker, args=(worker,), daemon=True)
        thread.start()

    def _wrap_worker(self, worker: Callable[[], None]) -> None:
        try:
            worker()
        except Exception:
            self.post_log(traceback.format_exc())
        finally:
            self.post_done()

    def _read_count(self) -> int:
        try:
            value = int(self.count_var.get())
        except Exception:
            value = 1
        value = max(1, value)
        self.count_var.set(value)
        return value

    def on_login(self) -> None:
        self._run(self._login)

    def _login(self) -> None:
        browser.ensure_dirs()
        self.post_log(
            "Opening a login window. Log in to Instagram there; this waits up to 5 minutes."
        )
        with browser.browser_context(
            headless=False,
            engine="firefox",
            import_firefox=True,
        ) as ctx:
            if browser.has_session(ctx):
                self.post_log("Already logged in. Session saved.")
                return
            page = ctx.new_page()
            page.goto(
                "https://www.instagram.com/accounts/login/",
                wait_until="domcontentloaded",
            )
            for _ in range(300):
                try:
                    if browser.has_session(ctx):
                        self.post_log("Logged in. Session saved.")
                        return
                except Exception:
                    self.post_log("The login window was closed.")
                    return
                time.sleep(1)
            self.post_log("Timed out waiting for login.")

    def _has_any_session(self) -> bool:
        try:
            if firefox.find_session() is not None:
                return True
        except Exception:
            pass
        try:
            text = browser.COOKIE_FILE.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return False
        return "sessionid" in text

    def on_sync(self) -> None:
        count = self._read_count()
        self._run(lambda: self._sync(count, download=False))

    def on_sync_download(self) -> None:
        count = self._read_count()
        self._run(lambda: self._sync(count, download=True))

    def _sync(self, count: int, *, download: bool) -> None:
        if not self._has_any_session():
            self.post_log(
                "Not logged in. Click Login, or log in at instagram.com in Firefox, then retry."
            )
            return

        session = firefox.find_session()
        if session is not None:
            self.post_log(f"Using the Instagram session from Firefox: {session.profile}")
        browser.ensure_dirs()
        self.post_log(f"Scraping the newest {count} reel(s)...")
        with browser.browser_context(
            headless=False,
            engine="firefox",
            import_firefox=True,
        ) as ctx:
            if not browser.has_session(ctx):
                self.post_log(
                    "The Firefox session is not logged in. "
                    "Log in at instagram.com and retry."
                )
                return
            reels = collect.collect_reels(ctx, self.username, limit=count)

        if not reels:
            self.post_log("No reels found.")
            return

        store.save(reels, self.username, merge=True)
        self.post_log(f"Scraped {len(reels)} reel(s).")
        payload = store.load()
        if payload:
            total = payload.get("count", len(payload.get("reels", [])))
            self.post_log(f"Archive now has {total} reels.")
        self.queue.put(("refresh", None))

        if download:
            self._download_records(reels)

    def on_download(self) -> None:
        selected = [self.rows[int(iid)] for iid in self.tree.selection()]
        if not selected:
            messagebox.showinfo("sugarScraper", "Select one or more rows first.")
            return
        self._run(lambda: self._download_records(selected))

    def on_double_click(self, _event: tk.Event) -> None:
        self.on_download()

    def _download_records(self, records: list[dict[str, Any]]) -> None:
        out_dir = browser.DOWNLOAD_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        cookie = self._cookie_file()
        if cookie is not None:
            self.post_log(f"Using cookies from {cookie}")
        else:
            self.post_log("No Instagram cookies found; trying an anonymous download.")

        failures = 0
        for record in records:
            url = record.get("url")
            if not url:
                continue
            self.post_log(f"Downloading {url}")
            try:
                path = downloader.download(url, out_dir, cookie)
                self.post_log(f"  saved to {path}")
            except downloader.DownloadFailed as exc:
                failures += 1
                self.post_log(f"  failed: {exc}")

        succeeded = len(records) - failures
        self.post_log(f"Done. {succeeded} succeeded, {failures} failed. Folder: {out_dir}")

    def _cookie_file(self) -> Path | None:
        if browser.COOKIE_FILE.exists():
            return browser.COOKIE_FILE
        try:
            session = firefox.find_session()
        except Exception:
            session = None
        if session is None:
            return None
        return browser.write_netscape(session.cookies, browser.COOKIE_FILE)

    def open_downloads(self) -> None:
        path = browser.DOWNLOAD_DIR
        path.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(str(path))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except Exception as exc:
            messagebox.showerror("sugarScraper", f"Could not open {path}: {exc}")


def main() -> None:
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

    root = tk.Tk()
    if sys.platform == "win32":
        try:
            icon = Path(__file__).resolve().parent / "assets" / "sugarScraper.ico"
            root.iconbitmap(default=str(icon))
        except Exception:
            pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
