"""Tkinter desktop UI: browse the saved reels, preview covers, and download."""

from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from calendar import monthrange
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable

import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, ttk

from PIL import Image, ImageDraw, ImageOps, ImageTk

from . import (
    __version__,
    browser,
    collect,
    download as downloader,
    firefox,
    history,
    remote,
    searches,
    store,
    thumbs,
    updater,
)
from .cli import DEFAULT_USERNAME

THEMES: dict[str, dict[str, Any]] = {
    "light": {
        "BG": "#F6F7F8",
        "SIDEBAR_BG": "#FFFFFF",
        "CARD_BG": "#FFFFFF",
        "CARD_ALT": "#F1F2F3",
        "LOG_BG": "#FFFFFF",
        "BORDER": "#E6E8EB",
        "TEXT": "#18191C",
        "SUBTLE": "#61666D",
        "MUTED": "#9499A0",
        "ACCENT": "#FB7299",
        "ACCENT_HOVER": "#FF8FB3",
        "PINK_SOFT": "#FFE3EC",
        "ACCENT_TEXT": "#FFFFFF",
        "SUCCESS": "#00B578",
        "HOVER": "#E3E5E7",
        "SELECT_BG": "#FFF1F5",
        "ROW_ODD": "#FFFFFF",
        "ROW_EVEN": "#FFFFFF",
        "PLACEHOLDER_BG": "#F1F2F3",
        "PLACEHOLDER_FG": "#C9CDD4",
        "CAL_FILLS": {0: "#F1F2F3", 1: "#FFE3EC", 2: "#FFC9DA", 3: "#FFB0C7", 4: "#FB7299"},
    },
    "dark": {
        "BG": "#0F1013",
        "SIDEBAR_BG": "#181A1E",
        "CARD_BG": "#181A1E",
        "CARD_ALT": "#24262B",
        "LOG_BG": "#181A1E",
        "BORDER": "#2A2C31",
        "TEXT": "#E9EBEF",
        "SUBTLE": "#B0B5BE",
        "MUTED": "#7C828C",
        "ACCENT": "#FB7299",
        "ACCENT_HOVER": "#FF8FB3",
        "PINK_SOFT": "#3A2530",
        "ACCENT_TEXT": "#FFFFFF",
        "SUCCESS": "#2BD08C",
        "HOVER": "#31343A",
        "SELECT_BG": "#3B2A32",
        "ROW_ODD": "#181A1E",
        "ROW_EVEN": "#181A1E",
        "PLACEHOLDER_BG": "#24262B",
        "PLACEHOLDER_FG": "#4A4E56",
        "CAL_FILLS": {0: "#24262B", 1: "#3A2530", 2: "#54303F", 3: "#6E3A4E", 4: "#FB7299"},
    },
}

BG = "#F6F7F8"
SIDEBAR_BG = "#FFFFFF"
CARD_BG = "#FFFFFF"
CARD_ALT = "#F1F2F3"
LOG_BG = "#FFFFFF"
BORDER = "#E6E8EB"
TEXT = "#18191C"
SUBTLE = "#61666D"
MUTED = "#9499A0"
ACCENT = "#FB7299"
ACCENT_HOVER = "#FF8FB3"
PINK_SOFT = "#FFE3EC"
ACCENT_TEXT = "#FFFFFF"
SUCCESS = "#00B578"
HOVER = "#E3E5E7"
SELECT_BG = "#FFF1F5"
ROW_ODD = "#FFFFFF"
ROW_EVEN = "#FFFFFF"
PLACEHOLDER_BG = "#F1F2F3"
PLACEHOLDER_FG = "#C9CDD4"
CAL_DAYS = ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")
CAL_FILLS = THEMES["light"]["CAL_FILLS"]
THEME_FILE = "ui.json"


def _apply_palette(name: str) -> str:
    theme = name if name in THEMES else "light"
    globals().update(THEMES[theme])
    return theme


def _load_theme() -> str:
    try:
        data = json.loads((browser.APP_DIR / THEME_FILE).read_text(encoding="utf-8"))
        name = str(data.get("theme") or "light")
    except Exception:
        return "light"
    return name if name in THEMES else "light"


def _save_theme(name: str) -> None:
    try:
        browser.APP_DIR.mkdir(parents=True, exist_ok=True)
        (browser.APP_DIR / THEME_FILE).write_text(
            json.dumps({"theme": name}), encoding="utf-8"
        )
    except Exception:
        pass


class RoundButton(tk.Canvas):
    """Flat button with rounded corners, drawn on a canvas (Tk can't round)."""

    def __init__(
        self,
        master: tk.Misc,
        text: str = "",
        command: Callable[[], None] | None = None,
        *,
        kind: str = "secondary",
        radius: int = 13,
        font: tuple | None = None,
        padx: int = 14,
        pady: int = 8,
        bg: str | None = None,
        fg: str | None = None,
        state: str = "normal",
    ) -> None:
        self._kind = kind
        self._command = command
        self._radius = radius
        self._font = font or ("Segoe UI", 9)
        self._padx = padx
        self._pady = pady
        self._state = state
        self._text = text
        self._fill = bg
        self._fg = fg
        self._hovering = False
        self._last_width = 0
        super().__init__(
            master,
            highlightthickness=0,
            bd=0,
            bg=str(master.cget("bg")) if bg is None else bg,
        )
        self._draw()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Configure>", self._on_configure)

    # -- colours -------------------------------------------------------
    def _colours(self) -> tuple[str, str]:
        if self._kind == "primary":
            base, hover, text = ACCENT, ACCENT_HOVER, "#FFFFFF"
        elif self._kind == "ghost":
            base, hover, text = str(self.master.cget("bg")), CARD_ALT, SUBTLE
        else:
            base, hover, text = CARD_ALT, HOVER, TEXT
        if self._state == "disabled":
            base, hover, text = CARD_ALT, CARD_ALT, MUTED
        if self._fill:
            base = hover = self._fill
        if self._fg:
            text = self._fg
        return (hover if self._hovering else base), text

    # -- drawing -------------------------------------------------------
    def _draw(self, width: int | None = None) -> None:
        font = tkfont.Font(font=self._font)
        natural = font.measure(self._text or " ") + 2 * self._padx + 6
        height = font.metrics("linespace") + 2 * self._pady
        target = max(natural, width or natural)
        self._last_width = target
        tk.Canvas.configure(self, width=natural, height=height)
        self.delete("all")
        fill, fg = self._colours()
        radius = min(self._radius, height // 2)
        self._current_fill = fill
        self._current_fg = fg
        self._rounded(2, 2, target - 2, height - 2, radius, fill=fill)
        self.create_text(
            target / 2, height / 2 + 1, text=self._text, fill=fg, font=self._font
        )

    def _rounded(self, x1: float, y1: float, x2: float, y2: float, r: float, **kw) -> int:
        points = [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
        ]
        return self.create_polygon(points, smooth=True, splinesteps=24, **kw)

    # -- events --------------------------------------------------------
    def _on_enter(self, _event: tk.Event) -> None:
        if self._state != "disabled":
            self._hovering = True
            self._draw(self._last_width)

    def _on_leave(self, _event: tk.Event) -> None:
        self._hovering = False
        self._draw(self._last_width)

    def _on_press(self, _event: tk.Event) -> None:
        pass

    def _on_release(self, _event: tk.Event) -> None:
        if self._state != "disabled" and self._command is not None:
            self._command()

    def _on_configure(self, event: tk.Event) -> None:
        if event.width > self._natural_width() + 2 and abs(event.width - self._last_width) > 1:
            self._draw(event.width)

    def _natural_width(self) -> int:
        font = tkfont.Font(font=self._font)
        return font.measure(self._text or " ") + 2 * self._padx + 6

    # -- tk compatibility ----------------------------------------------
    def configure(self, **kwargs) -> None:  # type: ignore[override]
        redraw = False
        for key, value in kwargs.items():
            if key == "text":
                self._text = str(value)
                redraw = True
            elif key == "state":
                self._state = str(value)
                redraw = True
            elif key in ("bg", "fill", "background"):
                self._fill = str(value)
                redraw = True
            elif key in ("fg", "foreground"):
                self._fg = str(value)
                redraw = True
            elif key == "font":
                self._font = value
                redraw = True
            elif key == "padx":
                self._padx = int(value)
                redraw = True
            elif key == "pady":
                self._pady = int(value)
                redraw = True
            elif key == "command":
                self._command = value
            elif key == "radius":
                self._radius = int(value)
                redraw = True
            elif key == "kind":
                self._kind = value
                redraw = True
            else:
                continue
        if redraw:
            self._draw(self._last_width)

    config = configure

    def cget(self, key: str):  # type: ignore[override]
        if key == "text":
            return self._text
        if key == "state":
            return self._state
        if key in ("bg", "background"):
            return getattr(self, "_current_fill", CARD_ALT)
        if key in ("fg", "foreground"):
            return getattr(self, "_current_fg", TEXT)
        return tk.Canvas.cget(self, key)

    __getitem__ = cget


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(f"Sugar Scraper v{__version__}")
        self.root.geometry("1180x760")
        self.root.minsize(980, 680)
        self.root.configure(bg=BG)

        self.queue: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.busy = False
        self.busy_kind: str | None = None
        self.rows: list[dict[str, Any]] = []
        self.username = DEFAULT_USERNAME
        self.sort_desc = True
        self.checked: set[str] = set()
        self._shown_count = 0
        self._query_active = False
        self.update_available: updater.Release | None = None
        self.update_button: tk.Button | None = None
        self.installed = updater.is_installed()
        self._thumb_cache: dict[str, ImageTk.PhotoImage] = {}
        self._thumb_selected_cache: dict[str, ImageTk.PhotoImage] = {}
        self._preview_cache: dict[str, ImageTk.PhotoImage] = {}
        self._thumb_pil: dict[str, Image.Image] = {}
        self._thumb_pending: set[str] = set()
        self._preview_pil: dict[str, Image.Image] = {}
        self._preview_pending: set[str] = set()
        self._search_after: str | None = None
        self._last_query = ""
        self._preview_photo: ImageTk.PhotoImage | None = None
        self.auto_previews_enabled = True
        self._preview_queue: queue.Queue[tuple[dict[str, Any], bool]] = queue.Queue()
        self._preview_queued: set[str] = set()
        self._preview_inflight: set[str] = set()
        self._preview_loading: set[str] = set()
        self._preview_lock = threading.Lock()
        self._preview_worker: threading.Thread | None = None
        self._prime_after: str | None = None
        self._code_to_iid: dict[str, str] = {}
        self._painted_selection: set[str] = set()
        self.calendar_window: tk.Toplevel | None = None
        self._calendar_counts_cache: dict[date, int] = {}
        self._calendar_urls_by_day: dict[date, list[str]] = {}
        self._compacting = False

        self.font_family = self._pick_font(
            (
                "Segoe UI Variable Text",
                "Segoe UI Variable",
                "Segoe UI",
                "SF Pro Display",
                "Helvetica Neue",
                "Inter",
                "DejaVu Sans",
            )
        )
        self.mono_family = self._pick_font(
            ("Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Courier New")
        )
        self.font_display = self._pick_font(
            (
                "Segoe UI Variable Display",
                "Segoe UI Semibold",
                "Segoe UI",
                "SF Pro Display",
                "Helvetica Neue",
                "Inter",
                "DejaVu Sans",
            )
        )
        self.f_brand = tkfont.Font(family=self.font_display, size=15, weight="bold")
        self.f_h1 = tkfont.Font(family=self.font_display, size=13, weight="bold")
        self.f_h2 = tkfont.Font(family=self.font_display, size=11, weight="bold")
        self.f_body = tkfont.Font(family=self.font_family, size=10)
        self.f_small = tkfont.Font(family=self.font_family, size=9)
        self.f_caps = tkfont.Font(family=self.font_family, size=8, weight="bold")
        self.f_mono = tkfont.Font(family=self.mono_family, size=9)

        self.theme = _apply_palette(_load_theme())
        self.root.configure(bg=BG)
        self._setup_style()
        self._small_placeholder = self._placeholder(thumbs.LIST_SIZE)
        self._preview_box = (220, 280)
        self._preview_placeholder = self._placeholder(self._preview_box)
        self._preview_photo = self._preview_placeholder
        self.search_var = tk.StringVar()

        self._build()
        self.refresh()
        self._start_preview_compaction()
        self.root.after(100, self._drain)

    # ------------------------------------------------------------------ styling

    def _pick_font(self, candidates: tuple[str, ...]) -> str:
        available = set(tkfont.families(self.root))
        for family in candidates:
            if family in available:
                return family
        return "TkDefaultFont"

    def _setup_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", font=self.f_body, background=CARD_BG, foreground=TEXT)
        style.configure("TFrame", background=CARD_BG)
        style.configure("Page.TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD_BG)
        style.configure(
            "Bili.Treeview",
            background=CARD_BG,
            fieldbackground=CARD_BG,
            foreground=TEXT,
            rowheight=92,
            borderwidth=0,
            relief="flat",
            bordercolor=CARD_BG,
            lightcolor=CARD_BG,
            darkcolor=CARD_BG,
            font=self.f_body,
        )
        style.map(
            "Bili.Treeview",
            background=[("selected", SELECT_BG)],
            foreground=[("selected", TEXT)],
        )
        style.configure(
            "Bili.Treeview.Heading",
            background=CARD_BG,
            foreground=MUTED,
            relief="flat",
            font=self.f_caps,
            padding=(12, 12),
        )
        style.map("Bili.Treeview.Heading", background=[("active", CARD_ALT)])

        style.configure(
            "Download.Horizontal.TProgressbar",
            troughcolor=CARD_ALT,
            bordercolor=CARD_ALT,
            background=ACCENT,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
            borderwidth=0,
            thickness=6,
        )

        style.configure(
            "History.Treeview",
            background=CARD_BG,
            fieldbackground=CARD_BG,
            foreground=TEXT,
            rowheight=70,
            borderwidth=0,
            relief="flat",
            bordercolor=CARD_BG,
            lightcolor=CARD_BG,
            darkcolor=CARD_BG,
            font=self.f_body,
        )
        style.layout(
            "History.Treeview", [("History.Treeview.treearea", {"sticky": "nswe"})]
        )
        style.map("History.Treeview", background=[("selected", SELECT_BG)])
        style.configure(
            "History.Treeview.Heading",
            background=CARD_BG,
            foreground=MUTED,
            relief="flat",
            font=self.f_caps,
            padding=(10, 8),
        )
        style.map("History.Treeview.Heading", background=[("active", CARD_BG)])
        style.configure(
            "Bili.TNotebook",
            background=CARD_BG,
            borderwidth=0,
            tabmargins=(10, 10, 0, 0),
        )
        style.layout("Bili.TNotebook", [("Bili.TNotebook.client", {"sticky": "nswe"})])
        style.layout("Bili.TNotebook.Tab", [])

        style.configure(
            "Bili.Vertical.TScrollbar",
            background=CARD_ALT,
            troughcolor=CARD_BG,
            bordercolor=CARD_BG,
            lightcolor=CARD_ALT,
            darkcolor=CARD_ALT,
            arrowcolor=SUBTLE,
            borderwidth=0,
            width=9,
        )
        style.layout(
            "Bili.Vertical.TScrollbar",
            [
                (
                    "Vertical.Scrollbar.trough",
                    {
                        "children": [
                            (
                                "Vertical.Scrollbar.thumb",
                                {"expand": "1", "sticky": "nswe"},
                            )
                        ],
                        "sticky": "ns",
                    },
                )
            ],
        )

        style.configure(
            "Bili.TNotebook.Tab",
            background=CARD_ALT,
            foreground=SUBTLE,
            padding=(22, 8),
            borderwidth=0,
            font=(self.font_family, 10, "bold"),
        )
        style.map(
            "Bili.TNotebook.Tab",
            background=[("selected", ACCENT), ("active", PINK_SOFT)],
            foreground=[("selected", "#FFFFFF"), ("active", ACCENT)],
        )
        style.configure(
            "Calendar.TCombobox",
            fieldbackground=CARD_ALT,
            background=CARD_ALT,
            foreground=TEXT,
            arrowcolor=SUBTLE,
            bordercolor=BORDER,
            lightcolor=CARD_ALT,
            darkcolor=CARD_ALT,
            padding=4,
        )
        style.map(
            "Calendar.TCombobox",
            fieldbackground=[("readonly", CARD_ALT)],
            foreground=[("readonly", TEXT)],
            selectbackground=[("readonly", CARD_ALT)],
            selectforeground=[("readonly", TEXT)],
        )
        self.root.option_add("*TCombobox*Listbox.background", CARD_BG)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")
        style.configure(
            "Vertical.TScrollbar",
            background="#DADDE2",
            troughcolor=CARD_BG,
            bordercolor=CARD_BG,
            arrowcolor=SUBTLE,
            relief="flat",
            width=10,
        )
        style.map("Vertical.TScrollbar", background=[("active", "#C4C9D0")])

    @staticmethod
    def _round_mask(size: tuple[int, int], radius: int) -> Image.Image:
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255
        )
        return mask

    def _placeholder(self, size: tuple[int, int]) -> ImageTk.PhotoImage:
        image = Image.new("RGB", size, CARD_BG)
        shape = Image.new("RGB", size, PLACEHOLDER_BG)
        image.paste(shape, (0, 0), self._round_mask(size, max(6, min(size) // 10)))
        draw = ImageDraw.Draw(image)
        width, height = size
        draw.polygon(
            [
                (width * 0.43, height * 0.43),
                (width * 0.43, height * 0.57),
                (width * 0.58, height * 0.5),
            ],
            fill=PLACEHOLDER_FG,
        )
        return ImageTk.PhotoImage(image)

    def _button(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None],
        *,
        kind: str = "secondary",
        anchor: str = "w",
    ) -> RoundButton:
        return RoundButton(
            parent,
            text,
            command,
            kind=kind,
            radius=999 if kind == "primary" else 13,
            font=(self.font_family, 10, "bold" if kind == "primary" else "normal"),
            padx=14,
            pady=8,
        )

    @staticmethod
    def _hover(button: tk.Button, color: str) -> None:
        if str(button["state"]) != "disabled":
            button.configure(bg=color)

    @staticmethod
    def _separator(parent: tk.Misc) -> tk.Frame:
        return tk.Frame(parent, bg=BORDER, height=1)

    def _section(self, parent: tk.Misc, text: str) -> tk.Label:
        label = tk.Label(
            parent,
            text="\u2009".join(str(text).upper()),
            bg=str(parent.cget("bg")),
            fg=MUTED,
            font=self.f_caps,
            anchor="w",
        )
        return label

    # --------------------------------------------------------------------- build

    def _build(self) -> None:
        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill="both", expand=True)
        self._shell = shell

        self._build_topbar(shell)
        tk.Frame(shell, bg=BORDER, height=1).pack(fill="x")

        body = tk.Frame(shell, bg=BG)
        body.pack(fill="both", expand=True)

        rail = tk.Frame(
            body,
            bg=CARD_BG,
            width=228,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        rail.pack(side="left", fill="y", padx=(12, 0), pady=12)
        rail.pack_propagate(False)

        main = tk.Frame(body, bg=BG)
        main.pack(side="left", fill="both", expand=True, padx=12, pady=12)

        self._build_sidebar(rail)
        self._build_main(main)

    def _build_topbar(self, shell: tk.Frame) -> None:
        bar = tk.Frame(shell, bg=CARD_BG, height=58)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        inner = tk.Frame(bar, bg=CARD_BG)
        inner.pack(fill="both", expand=True, padx=16)

        logo = tk.Canvas(inner, width=28, height=28, bg=CARD_BG, highlightthickness=0)
        logo.pack(side="left", pady=15)
        logo.create_oval(1, 1, 27, 27, fill=ACCENT, outline="")
        logo.create_text(
            14,
            14,
            text="糖",
            fill="#FFFFFF",
            font=(self.font_family, 11, "bold"),
        )
        tk.Label(
            inner,
            text="Sugar Scraper",
            bg=CARD_BG,
            fg=TEXT,
            font=self.f_brand,
        ).pack(side="left", padx=(10, 7))
        self.version_label = tk.Label(
            inner,
            text=f"v{__version__}",
            bg=CARD_ALT,
            fg=SUBTLE,
            font=self.f_caps,
            padx=7,
            pady=2,
        )
        self.version_label.pack(side="left", padx=(0, 24), pady=17)

        search = tk.Frame(inner, bg=CARD_ALT)
        search.pack(side="left", pady=14)
        tk.Label(
            search,
            text="Search",
            bg=CARD_ALT,
            fg=MUTED,
            font=(self.font_family, 9),
        ).pack(side="left", padx=(12, 4))
        self.search_entry = tk.Entry(
            search,
            textvariable=self.search_var,
            bg=CARD_ALT,
            fg=TEXT,
            insertbackground=ACCENT,
            relief="flat",
            bd=0,
            width=24,
            font=(self.font_family, 10),
        )
        self.search_entry.pack(side="left", padx=(0, 14), pady=9)
        self.search_var.trace_add("write", lambda *_args: self._schedule_search())

        self.theme_button = self._button(
            inner,
            "Light theme" if self.theme == "dark" else "Dark theme",
            self.toggle_theme,
            kind="secondary",
            anchor="center",
        )
        self.theme_button.configure(padx=12, pady=7, font=(self.font_family, 9))
        self.theme_button.pack(side="right", pady=13)

        self.refresh_button = self._button(
            inner,
            "Refresh",
            self.refresh,
            kind="secondary",
            anchor="center",
        )
        self.refresh_button.configure(padx=12, pady=7)
        self.refresh_button.pack(side="right", pady=13, padx=(0, 8))

        self.history_button = self._button(
            inner,
            "History",
            self.open_history,
            kind="secondary",
            anchor="center",
        )
        self.history_button.configure(padx=12, pady=7, font=(self.font_family, 9))
        self.history_button.pack(side="right", pady=13, padx=(0, 8))

        if self.installed:
            self.update_button = self._button(
                inner, "Update", self.on_check_updates, anchor="center"
            )
            self.update_button.configure(padx=10, pady=7, font=(self.font_family, 9))
            self.update_button.pack(side="right", pady=13, padx=(0, 8))

    def _build_sidebar(self, sidebar: tk.Frame) -> None:
        inner = tk.Frame(sidebar, bg=CARD_BG)
        inner.pack(fill="both", expand=True, padx=14, pady=14)

        self._section(inner, "ACCOUNT").pack(fill="x", pady=(0, 8))

        profile = tk.Frame(inner, bg=CARD_ALT)
        profile.pack(fill="x", pady=(0, 6))
        tk.Label(
            profile,
            text="@",
            bg=CARD_ALT,
            fg=MUTED,
            font=(self.font_family, 10, "bold"),
        ).pack(side="left", padx=(10, 2), pady=7)
        self.username_var = tk.StringVar(value=self.username)
        self.profile_entry = tk.Entry(
            profile,
            textvariable=self.username_var,
            bg=CARD_ALT,
            fg=TEXT,
            insertbackground=ACCENT,
            relief="flat",
            bd=0,
            width=4,
            font=(self.font_family, 9, "bold"),
        )
        self.profile_entry.bind("<Return>", self._on_username_submit)
        self.profile_entry.bind("<KP_Enter>", self._on_username_submit)
        self.profile_load_button = self._button(
            profile,
            "Load",
            self._on_username_submit,
            kind="secondary",
            anchor="center",
        )
        self.profile_load_button.configure(padx=6, pady=2, font=(self.font_family, 8, "bold"))
        self.profile_load_button.pack(side="right", padx=(4, 7), pady=5)
        self.profile_entry.pack(side="left", fill="x", expand=True, pady=7)

        account = tk.Frame(inner, bg=CARD_BG)
        account.pack(fill="x")
        account.grid_columnconfigure(0, weight=1)
        account.grid_columnconfigure(1, weight=1)
        self.login_button = self._button(
            account, "Login", self.on_login, anchor="center"
        )
        self.login_button.configure(padx=6, pady=7)
        self.login_button.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.sync_button = self._button(
            account,
            "Sync",
            self.on_sync,
            kind="primary",
            anchor="center",
        )
        self.sync_button.configure(padx=6, pady=7, font=(self.font_family, 9, "bold"))
        self.sync_button.grid(row=0, column=1, sticky="ew", padx=(3, 0))

        self._section(inner, "RECENT").pack(fill="x", pady=(8, 8))
        recent = tk.Frame(inner, bg=SIDEBAR_BG)
        recent.pack(fill="x", pady=(0, 12))
        self.recent_chips = tk.Frame(recent, bg=SIDEBAR_BG)
        self.recent_chips.pack(fill="x")
        self.recent_empty = tk.Label(
            recent,
            text="Nothing yet. Load a handle and it shows up here.",
            bg=SIDEBAR_BG,
            fg=MUTED,
            font=self.f_small,
            anchor="w",
            justify="left",
            wraplength=196,
        )
        self.recent_manage_button = self._button(
            recent,
            "Manage recent…",
            self.open_searches,
            kind="secondary",
            anchor="center",
        )
        self.recent_manage_button.configure(padx=6, pady=4, font=(self.font_family, 8, "bold"))
        self.recent_manage_button.pack(fill="x", pady=(4, 0))
        self._paint_recent()

        self._separator(inner).pack(fill="x", pady=(13, 12))

        self._section(inner, "CAPTURE").pack(fill="x", pady=(0, 6))
        self.include_posts_var = tk.BooleanVar(value=False)
        posts_row = tk.Frame(inner, bg=CARD_BG)
        posts_row.pack(fill="x", pady=(0, 8))
        self.include_posts_mark = tk.Label(
            posts_row,
            text="\u2610",
            bg=CARD_BG,
            fg=MUTED,
            font=(self.font_family, 10),
        )
        self.include_posts_mark.pack(side="left", padx=(0, 6))
        self.include_posts_box = tk.Button(
            posts_row,
            text="Also collect posts",
            command=lambda: self.include_posts_var.set(
                not self.include_posts_var.get()
            ),
            bg=CARD_BG,
            fg=TEXT,
            activebackground=CARD_BG,
            activeforeground=ACCENT,
            relief="flat",
            bd=0,
            highlightthickness=0,
            anchor="w",
            padx=0,
            pady=0,
            cursor="hand2",
            font=(self.font_family, 9),
        )
        self.include_posts_box.pack(side="left", fill="x", expand=True)
        self.include_posts_mark.configure(cursor="hand2")
        self.include_posts_mark.bind(
            "<Button-1>",
            lambda _event: self.include_posts_var.set(
                not self.include_posts_var.get()
            ),
        )
        self.include_posts_var.trace_add(
            "write", lambda *_args: self._paint_posts_toggle()
        )
        self._paint_posts_toggle()

        self.fetch_previews_button = self._button(
            inner,
            "Fetch all covers",
            self.on_fetch_previews,
        )
        self.fetch_previews_button.pack(fill="x", pady=(0, 6))

        self._separator(inner).pack(fill="x", pady=14)

        self._section(inner, "SELECT").pack(fill="x", pady=(0, 6))
        pick = tk.Frame(inner, bg=CARD_BG)
        pick.pack(fill="x")
        pick.grid_columnconfigure(0, weight=1)
        pick.grid_columnconfigure(1, weight=1)
        self.select_videos_button = self._button(
            pick,
            "Select videos",
            self.select_videos,
            kind="secondary",
            anchor="center",
        )
        self.select_videos_button.configure(
            padx=4, pady=6, font=(self.font_family, 9)
        )
        self.select_videos_button.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.select_images_button = self._button(
            pick,
            "Select images",
            self.select_images,
            kind="secondary",
            anchor="center",
        )
        self.select_images_button.configure(
            padx=4, pady=6, font=(self.font_family, 9)
        )
        self.select_images_button.grid(row=0, column=1, sticky="ew", padx=(3, 0))
        self.clear_selection_button = self._button(
            pick,
            "Clear selection",
            self.clear_selection,
            kind="secondary",
            anchor="center",
        )
        self.clear_selection_button.configure(padx=6, pady=5, font=(self.font_family, 9))
        self.clear_selection_button.grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(3, 0)
        )

        self._separator(inner).pack(fill="x", pady=(10, 8))

        tools = tk.Frame(inner, bg=CARD_BG)
        tools.pack(fill="x")
        for column in range(2):
            tools.grid_columnconfigure(column, weight=1)
        self.calendar_button = self._button(
            tools, "Calendar", self.open_calendar, anchor="center"
        )
        self.calendar_button.configure(padx=2, pady=6, font=(self.font_family, 8))
        self.calendar_button.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.open_downloads_button = self._button(
            tools, "Downloads", self.open_downloads, anchor="center"
        )
        self.open_downloads_button.configure(padx=2, pady=6, font=(self.font_family, 8))
        self.open_downloads_button.grid(row=0, column=1, sticky="ew", padx=3)

        tk.Frame(inner, bg=CARD_BG).pack(fill="both", expand=True)

    def _paint_posts_toggle(self) -> None:
        on = bool(self.include_posts_var.get())
        mark = getattr(self, "include_posts_mark", None)
        if mark is not None:
            mark.configure(text="\u2611" if on else "\u2610", fg=ACCENT if on else MUTED)
        button = getattr(self, "include_posts_box", None)
        if button is not None:
            button.configure(fg=ACCENT if on else TEXT)

    def toggle_theme(self) -> None:
        old = {key: globals()[key] for key in THEMES["light"] if key != "CAL_FILLS"}
        self.theme = "dark" if self.theme == "light" else "light"
        _save_theme(self.theme)
        _apply_palette(self.theme)
        new = {key: globals()[key] for key in THEMES["light"] if key != "CAL_FILLS"}
        mapping = {old[key]: new[key] for key in old if old[key] != new[key]}
        self._retint_ui(mapping)

    _COLOUR_OPTIONS = (
        "bg",
        "fg",
        "activebackground",
        "activeforeground",
        "disabledforeground",
        "highlightbackground",
        "highlightcolor",
        "insertbackground",
        "selectbackground",
        "selectforeground",
        "troughcolor",
        "readonlybackground",
    )

    def _retint_ui(self, mapping: dict[str, str]) -> None:
        """Recolour the live widget tree instead of rebuilding it."""
        self.root.configure(bg=BG)
        self._setup_style()
        _set_title_bar(self.root, self.theme == "dark")

        buttons: list[RoundButton] = []

        def walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, RoundButton):
                    buttons.append(child)
                    continue
                for option in self._COLOUR_OPTIONS:
                    try:
                        value = str(child.cget(option))
                    except (tk.TclError, TypeError):
                        continue
                    replacement = mapping.get(value)
                    if replacement is None:
                        continue
                    try:
                        child.configure(**{option: replacement})
                    except tk.TclError:
                        pass
                walk(child)

        walk(self.root)
        for button in buttons:
            if button._fill and button._fill in mapping:
                button._fill = mapping[button._fill]
            if button._fg and button._fg in mapping:
                button._fg = mapping[button._fg]
            try:
                tk.Canvas.configure(button, bg=str(button.master.cget("bg")))
            except tk.TclError:
                pass
            width = button.winfo_width()
            button._draw(width if width > 1 else None)

        for tree in self.trees:
            tree.tag_configure("odd", background=ROW_ODD)
            tree.tag_configure("even", background=ROW_EVEN)
            tree.tag_configure("done", foreground=MUTED)

        self._small_placeholder = self._placeholder(thumbs.LIST_SIZE)
        self._preview_placeholder = self._placeholder(self._preview_box)
        self._thumb_cache.clear()
        self._thumb_selected_cache.clear()
        self._preview_cache.clear()
        self._painted_selection = set()
        self._repaint_visible_thumbs()
        self._sync_selection_images()
        self._update_preview()
        self._paint_tabs()
        self._update_selection_status()
        self._update_action_states()
        self.theme_button.configure(
            text="Light theme" if self.theme == "dark" else "Dark theme"
        )
        self._schedule_visible_previews(250)

    def _repaint_visible_thumbs(self) -> None:
        for iid in self.tree.get_children():
            try:
                box = self.tree.bbox(iid)
            except tk.TclError:
                continue
            if not box:
                continue
            record = self._record_for_iid(iid)
            if record is None:
                continue
            try:
                self.tree.item(iid, image=self._thumb_for(record))
            except tk.TclError:
                pass

    def _rebuild_ui(self, tab_index: int = 0) -> None:
        shell = getattr(self, "_shell", None)
        if shell is not None:
            shell.destroy()
        menu = getattr(self, "_context_menu", None)
        if menu is not None:
            try:
                menu.destroy()
            except tk.TclError:
                pass
        _apply_palette(self.theme)
        self.root.configure(bg=BG)
        self._setup_style()
        _set_title_bar(self.root, self.theme == "dark")
        self._small_placeholder = self._placeholder(thumbs.LIST_SIZE)
        self._preview_placeholder = self._placeholder(self._preview_box)
        self._preview_photo = self._preview_placeholder
        self._painted_selection = set()
        self._build()
        try:
            self.notebook.select(tab_index)
        except tk.TclError:
            pass
        self._render_rows()
        self._update_selection_status()
        self._update_action_states()
        self._update_preview()
        self._paint_tabs()

    def _build_main(self, main: tk.Frame) -> None:
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(0, weight=1)

        content = tk.Frame(main, bg=BG)
        content.grid(row=0, column=0, sticky="nsew")
        content.grid_columnconfigure(0, weight=1)
        content.grid_columnconfigure(1, minsize=304)
        content.grid_rowconfigure(0, weight=1)

        self._build_list_card(content)
        self._build_preview_card(content)
        self._build_log(main)

    def _build_list_card(self, parent: tk.Frame) -> None:
        card = tk.Frame(
            parent,
            bg=CARD_BG,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        top = tk.Frame(card, bg=CARD_BG)
        top.pack(fill="x", padx=16, pady=(12, 8))
        self.status_label = tk.Label(
            top,
            text="",
            bg=CARD_BG,
            fg=TEXT,
            font=self.f_h2,
            anchor="w",
        )
        self.status_label.pack(side="left")

        self.sort_button = self._button(
            top,
            "Newest first",
            self.toggle_sort,
            kind="ghost",
            anchor="center",
        )
        self.sort_button.configure(padx=10, pady=3, font=(self.font_family, 9))
        self.sort_button.pack(side="right")

        self.list_hint = tk.Label(
            top,
            text="",
            bg=CARD_BG,
            fg=MUTED,
            font=(self.font_family, 8),
        )
        self.list_hint.pack(side="right", padx=(8, 8))

        tabs = tk.Frame(card, bg=CARD_BG)
        tabs.pack(fill="x", padx=16, pady=(0, 8))

        tree_frame = tk.Frame(card, bg=CARD_BG)
        tree_frame.pack(fill="both", expand=True, padx=1, pady=(0, 1))
        self.tab_reel_button = self._pill(tabs, "Videos", lambda: self._select_tab(0))
        self.tab_reel_button.pack(side="left")
        self.tab_post_button = self._pill(tabs, "Posts", lambda: self._select_tab(1))
        self.tab_post_button.pack(side="left", padx=(8, 0))

        self.notebook = ttk.Notebook(tree_frame, style="Bili.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        self.tree_reel = self._build_tree_tab(self.notebook)
        self.tree_post = self._build_tree_tab(self.notebook)
        self.notebook.add(self.tree_reel.master, text="Videos")
        self.notebook.add(self.tree_post.master, text="Posts")
        self._active_tree: ttk.Treeview = self.tree_reel
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        self._context_menu = tk.Menu(
            self.root,
            tearoff=0,
            bg=CARD_BG,
            fg=TEXT,
            activebackground=PINK_SOFT,
            activeforeground=ACCENT,
            bd=0,
            font=(self.font_family, 9),
        )
        self._context_menu.add_command(label="Copy link", command=self._copy_selected_url)
        self._context_menu.add_command(label="Download video", command=self.on_download)
        self._context_menu.add_command(label="Download audio", command=self.on_download_audio)
        self._context_menu.add_command(label="Download images", command=self.on_download_images)
        self._context_menu.add_separator()
        self._context_menu.add_command(label="Open on Instagram", command=self.on_open_reel)

        self.empty_label = tk.Label(
            tree_frame,
            text="",
            bg=CARD_BG,
            fg=MUTED,
            justify="center",
            font=(self.font_family, 11),
        )

    def _build_tree_tab(self, parent: ttk.Notebook) -> ttk.Treeview:
        frame = tk.Frame(parent, bg=CARD_BG)
        tree = ttk.Treeview(
            frame,
            columns=("sel", "posted", "url", "copy"),
            show="tree headings",
            selectmode="extended",
            style="Bili.Treeview",
        )
        tree.heading("#0", text="")
        tree.column("#0", width=82, minwidth=82, stretch=False, anchor="center")
        tree.heading("sel", text="")
        tree.column("sel", width=42, minwidth=42, stretch=False, anchor="center")
        tree.heading("posted", text="POSTED")
        tree.column("posted", width=150, stretch=False, anchor="w")
        tree.heading("url", text="LINK")
        tree.column("url", anchor="w", stretch=True)
        tree.heading("copy", text="COPY")
        tree.column("copy", width=60, minwidth=60, stretch=False, anchor="center")
        tree.pack(side="left", fill="both", expand=True)
        tree.tag_configure("odd", background=CARD_BG)
        tree.tag_configure("even", background=CARD_BG)
        tree.tag_configure("done", foreground=MUTED)

        scrollbar = ttk.Scrollbar(
            frame,
            orient="vertical",
            command=tree.yview,
            style="Bili.Vertical.TScrollbar",
        )
        scrollbar.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scrollbar.set)
        tree.bind("<<TreeviewSelect>>", self._on_select)
        tree.bind("<Button-1>", self._on_tree_click)
        tree.bind("<space>", self._on_space)
        tree.bind("<Double-1>", self.on_double_click)
        tree.bind("<Control-c>", self._copy_selected_url)
        tree.bind("<Control-C>", self._copy_selected_url)
        tree.bind("<Button-3>", self._on_tree_context)
        tree.bind("<Button-2>", self._on_tree_context)
        tree.bind("<MouseWheel>", self._on_tree_scroll, add="+")
        tree.bind("<Button-4>", self._on_tree_scroll, add="+")
        tree.bind("<Button-5>", self._on_tree_scroll, add="+")
        tree.bind("<KeyRelease>", self._on_tree_scroll, add="+")
        tree.bind("<Configure>", self._on_tree_scroll, add="+")
        return tree

    @property
    def tree(self) -> ttk.Treeview:
        """The list of the tab that is currently open."""
        return self._active_tree

    @property
    def trees(self) -> tuple[ttk.Treeview, ttk.Treeview]:
        return (self.tree_reel, self.tree_post)

    def _pill(self, parent: tk.Misc, text: str, command) -> RoundButton:
        return RoundButton(
            parent,
            text,
            command,
            kind="secondary",
            radius=999,
            font=(self.font_family, 9, "bold"),
            padx=18,
            pady=6,
        )

    def _select_tab(self, index: int) -> None:
        try:
            self.notebook.select(index)
        except tk.TclError:
            pass

    def _paint_tabs(self) -> None:
        try:
            index = self.notebook.index(self.notebook.select())
        except tk.TclError:
            index = 0
        for position, button in (
            (0, getattr(self, "tab_reel_button", None)),
            (1, getattr(self, "tab_post_button", None)),
        ):
            if button is None:
                continue
            if position == index:
                button.configure(
                    bg=ACCENT,
                    fg="#FFFFFF",
                    activebackground=ACCENT_HOVER,
                    activeforeground="#FFFFFF",
                )
            else:
                button.configure(
                    bg=CARD_ALT,
                    fg=SUBTLE,
                    activebackground=HOVER,
                    activeforeground=TEXT,
                )

    def _on_tab_changed(self, _event: tk.Event | None = None) -> None:
        try:
            index = self.notebook.index(self.notebook.select())
        except tk.TclError:
            return
        self._active_tree = self.tree_reel if index == 0 else self.tree_post
        self._paint_tabs()
        self.download_button.configure(text=self._download_label())
        self._painted_selection = set()
        self._sync_selection_images()
        self._update_preview()
        self._update_action_states()
        self._schedule_visible_previews(200)

    def _build_preview_card(self, parent: tk.Frame) -> None:
        card = tk.Frame(
            parent,
            bg=CARD_BG,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        card.grid(row=0, column=1, sticky="nsew")

        inner = tk.Frame(card, bg=CARD_BG)
        inner.pack(fill="both", expand=True, padx=16, pady=14)

        self.preview_image_label = tk.Label(
            inner,
            bg=CARD_ALT,
            bd=0,
            image=self._preview_placeholder,
        )
        self.preview_image_label.pack(pady=(0, 12))

        self.preview_date = tk.Label(
            inner,
            text="No reference selected",
            bg=CARD_BG,
            fg=TEXT,
            font=self.f_h1,
            justify="left",
            anchor="w",
            wraplength=250,
        )
        self.preview_date.pack(fill="x")

        self.preview_note = tk.Label(
            inner,
            text="Pick a row to see its cover.",
            bg=CARD_BG,
            fg=MUTED,
            font=(self.font_family, 9),
            justify="left",
            anchor="w",
            wraplength=250,
        )
        self.preview_note.pack(fill="x", pady=(4, 6))

        self.preview_url = tk.Label(
            inner,
            text="",
            bg=CARD_BG,
            fg=MUTED,
            font=(self.font_family, 8),
            justify="left",
            anchor="w",
            wraplength=250,
        )
        self.preview_url.pack(fill="x")

        buttons = tk.Frame(inner, bg=CARD_BG)
        buttons.pack(fill="x", pady=(12, 0))

        self.download_button = self._button(
            buttons,
            "Download video",
            self.on_download,
            kind="primary",
            anchor="center",
        )
        self.download_button.pack(fill="x", pady=(0, 6))
        self.download_button.configure(state="disabled", pady=10)

        extra = tk.Frame(buttons, bg=CARD_BG)
        extra.pack(fill="x")
        for column in range(3):
            extra.grid_columnconfigure(column, weight=1)

        self.preview_fetch_button = self._button(
            extra,
            "Fetch cover",
            self.on_fetch_selected_preview,
            anchor="center",
        )
        self.preview_fetch_button.configure(pady=6, padx=2, font=(self.font_family, 8))
        self.preview_fetch_button.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.preview_fetch_button.configure(state="disabled")

        self.copy_button = self._button(
            extra,
            "Copy link",
            self._copy_selected_url,
            kind="secondary",
            anchor="center",
        )
        self.copy_button.configure(pady=6, padx=2, font=(self.font_family, 8))
        self.copy_button.grid(row=0, column=1, sticky="ew", padx=3)
        self.copy_button.configure(state="disabled")

        self.open_button = self._button(
            extra,
            "Open",
            self.on_open_reel,
            kind="secondary",
            anchor="center",
        )
        self.open_button.configure(pady=6, padx=2, font=(self.font_family, 8))
        self.open_button.grid(row=0, column=2, sticky="ew", padx=(3, 0))
        self.open_button.configure(state="disabled")

        inner.bind("<Configure>", self._on_preview_resize)

    def _build_log(self, main: tk.Frame) -> None:
        card = tk.Frame(
            main,
            bg=CARD_BG,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        card.grid(row=1, column=0, sticky="ew", pady=(12, 0))

        head = tk.Frame(card, bg=CARD_BG)
        head.pack(fill="x", padx=14, pady=(8, 4))
        tk.Label(
            head,
            text="ACTIVITY",
            bg=CARD_BG,
            fg=MUTED,
            font=(self.font_family, 8, "bold"),
        ).pack(side="left")
        clear = self._button(
            head,
            "Clear",
            self.clear_log,
            kind="ghost",
            anchor="center",
        )
        clear.configure(padx=8, pady=2, font=(self.font_family, 8))
        clear.pack(side="right")

        self.progress_row = tk.Frame(card, bg=CARD_BG)
        self.progress_label = tk.Label(
            self.progress_row,
            text="",
            bg=CARD_BG,
            fg=SUBTLE,
            font=self.f_small,
            anchor="w",
        )
        self.progress_label.pack(side="left")
        self.progress = ttk.Progressbar(
            self.progress_row,
            style="Download.Horizontal.TProgressbar",
            mode="determinate",
            maximum=100,
            length=240,
        )
        self.progress.pack(side="left", fill="x", expand=True, padx=(10, 0))

        self.log = tk.Text(
            card,
            height=4,
            bg=CARD_BG,
            fg=SUBTLE,
            insertbackground=ACCENT,
            relief="flat",
            bd=0,
            padx=14,
            pady=4,
            wrap="word",
            state="disabled",
            font=self.f_mono,
        )
        self.log.pack(fill="x", padx=1, pady=(0, 6))

    # --------------------------------------------------------------------- data

    def refresh(self) -> None:
        # Cover art is keyed by shortcode, so it never goes stale on a refresh;
        # keeping the caches stops every sync from re-decoding 500+ JPEGs.
        payload = store.load(self.username)
        if not payload:
            self.rows = []
            self.checked.clear()
            self.username_var.set(self.username)
            self._render_rows()
            self._update_preview()
            self.log_line(
                f"No reels saved for @{self.username} yet. "
                "Use Sync to pull them."
            )
            self._refresh_calendar_if_open()
            return

        self.username = str(payload.get("username") or self.username)
        self.username_var.set(self.username)
        self.rows = payload.get("reels", [])
        valid = {str(record.get("shortcode") or "") for record in self.rows}
        valid.discard("")
        self.checked &= valid
        self._render_rows()
        self._update_preview()
        self._refresh_calendar_if_open()

    @staticmethod
    def _normalize_handle(raw: str) -> str:
        value = (raw or "").strip()
        if not value:
            return ""
        value = re.sub(
            r"^https?://(?:www\.)?instagram\.com/", "", value, flags=re.IGNORECASE
        )
        value = value.split("?", 1)[0]
        value = value.strip("/")
        if "/" in value:
            value = value.split("/", 1)[0]
        return value.lstrip("@").strip()

    def _apply_username(self) -> bool:
        """Read the handle field and switch the active account if it changed."""
        handle = self._normalize_handle(self.username_var.get())
        if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", handle):
            self.username_var.set(self.username)
            self.log_line(
                "Enter an Instagram handle like @angelina.zhq "
                "(or paste the profile URL)."
            )
            return False
        changed = handle.lower() != self.username.lower()
        self.username = handle
        self.username_var.set(handle)
        try:
            searches.remember(handle)
        except OSError:
            pass
        if changed:
            self.checked.clear()
            self.log_line(f"Switched to @{handle}.")
        try:
            self._paint_recent()
        except tk.TclError:
            pass
        return True

    def _on_username_submit(self, _event: tk.Event | None = None) -> str | None:
        if self.busy:
            return "break"
        if self._apply_username():
            self.refresh()
        return "break"

    def open_searches(self) -> None:
        """Show the accounts this app already loaded, with a delete per row."""
        window = getattr(self, "searches_window", None)
        if window is not None and window.winfo_exists():
            window.reload()
            window.lift()
            window.focus_force()
            return
        self.searches_window = SearchesWindow(self)

    def _paint_recent(self) -> None:
        """Show the last few loaded accounts as one-click chips."""
        if not hasattr(self, "recent_chips"):
            return
        for child in self.recent_chips.winfo_children():
            child.destroy()
        current = str(self.username_var.get() if hasattr(self, "username_var") else self.username).strip().lower()
        names = [name for name in searches.names() if name.lower() != current][:3]
        if names:
            self.recent_empty.pack_forget()
        else:
            self.recent_empty.pack(fill="x", pady=(0, 2))
        for name in names:
            chip = self._button(
                self.recent_chips,
                "@" + name,
                lambda account=name: self.use_account(account),
                kind="secondary",
                anchor="w",
            )
            chip.configure(padx=8, pady=4, font=(self.font_family, 9))
            chip.pack(fill="x", pady=2)

    def use_account(self, name: str) -> None:
        """Switch to a remembered account and reload its archive."""
        self.username_var.set(name)
        if self._apply_username():
            self.refresh()

    def _schedule_search(self) -> None:
        """Coalesce keystrokes so typing does not rebuild the list per key."""
        pending = self._search_after
        if pending is not None:
            try:
                self.root.after_cancel(pending)
            except tk.TclError:
                pass
        self._search_after = self.root.after(120, self._run_search)

    def _run_search(self) -> None:
        self._search_after = None
        query = self.search_var.get().strip()
        if query == self._last_query:
            return
        self._last_query = query
        self._on_search()

    def _on_search(self) -> None:
        self._render_rows()
        self._update_preview()

    def toggle_sort(self) -> None:
        self.sort_desc = not self.sort_desc
        self.sort_button.configure(
            text="Newest first" if self.sort_desc else "Oldest first"
        )
        self._render_rows()
        self._update_preview()

    def _ordered_rows(self) -> list[tuple[int, dict[str, Any]]]:
        indexed = list(enumerate(self.rows))
        dated = [
            (index, record)
            for index, record in indexed
            if isinstance(record.get("taken_at"), (int, float))
        ]
        undated = [
            (index, record)
            for index, record in indexed
            if not isinstance(record.get("taken_at"), (int, float))
        ]
        dated.sort(
            key=lambda item: float(item[1]["taken_at"]),
            reverse=self.sort_desc,
        )
        return dated + undated

    def _on_select(self, _event: tk.Event | None = None) -> None:
        self._sync_selection_images()
        self._update_preview()
        self._update_selection_status()
        self._update_action_states()
        self._queue_selected_preview()

    def _record_for_iid(self, iid: str) -> dict[str, Any] | None:
        if not str(iid).isdigit():
            return None
        try:
            return self.rows[int(iid)]
        except (IndexError, ValueError):
            return None

    def _row_iids(self) -> list[str]:
        """Every row that is currently listed, across both tabs."""
        iids: list[str] = []
        for tree in self.trees:
            iids.extend(tree.get_children())
        return iids

    def _tree_for_iid(self, iid: str) -> ttk.Treeview | None:
        for tree in self.trees:
            if tree.exists(iid):
                return tree
        return None

    @staticmethod
    def _kind_of(record: dict[str, Any]) -> str:
        kind = str(record.get("kind") or "").strip().lower()
        return "post" if kind == "post" else "reel"

    @staticmethod
    def _history_mode(record: dict[str, Any]) -> str:
        return "images" if str(record.get("kind") or "") == collect.KIND_POST else "video"

    def _downloaded(self, record: dict[str, Any]) -> bool:
        code = str(record.get("shortcode") or "")
        return bool(code) and history.has(self.username, code, self._history_mode(record))

    def _sync_selection_images(self) -> None:
        selection = set(self.tree.selection())
        previous = self._painted_selection
        for iid in previous - selection:
            record = self._record_for_iid(iid)
            if record is not None and self.tree.exists(iid):
                self.tree.item(iid, image=self._thumb_for(record))
        for iid in selection - previous:
            record = self._record_for_iid(iid)
            if record is not None and self.tree.exists(iid):
                self.tree.item(iid, image=self._selected_thumb(record))
        self._painted_selection = selection

    def _selected_thumb(self, record: dict[str, Any]) -> ImageTk.PhotoImage:
        code = str(record.get("shortcode") or "")
        cached = self._thumb_selected_cache.get(code)
        if cached is not None:
            return cached
        base = self._thumb_for(record)
        photo = base
        try:
            width, height = base.width(), base.height()
            composite = tk.PhotoImage(width=width, height=height)
            composite.tk.call(composite.name, "copy", str(base), "-to", 0, 0)
            composite.put(ACCENT, to=(0, 0, 4, height))
            photo = composite
        except tk.TclError:
            photo = base
        self._thumb_selected_cache[code] = photo
        return photo

    def _copy_selected_url(self, _event: tk.Event | None = None) -> str | None:
        urls: list[str] = []
        for iid in self.tree.selection():
            record = self._record_for_iid(iid)
            if record is not None and record.get("url"):
                urls.append(str(record["url"]))
        if not urls:
            return None
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append("\n".join(urls))
            self.root.update_idletasks()
        except tk.TclError:
            return None
        if len(urls) == 1:
            self.log_line(f"Copied link: {urls[0]}")
        else:
            self.log_line(f"Copied {len(urls)} links.")
        return "break"

    def _on_tree_context(self, event: tk.Event) -> None:
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        if iid not in self.tree.selection():
            self.tree.selection_set(iid)
            self.tree.focus(iid)
        try:
            self._context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._context_menu.grab_release()

    def _check_mark(self, code: str) -> str:
        return "☑" if code and code in self.checked else "☐"

    def _on_tree_click(self, event: tk.Event) -> str | None:
        if self.tree.identify_region(event.x, event.y) != "cell":
            return None
        column = self.tree.identify_column(event.x)
        iid = self.tree.identify_row(event.y)
        if not iid:
            return None
        if column == "#1":
            self._toggle_checked_iid(iid)
            return "break"
        if column == "#4":
            self._copy_iid_url(iid)
            return "break"
        return None

    def _copy_iid_url(self, iid: str) -> None:
        record = self._record_for_iid(iid)
        url = str(record.get("url") or "") if record else ""
        if not url:
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
            self.root.update_idletasks()
        except tk.TclError:
            return
        self.log_line(f"Copied link: {url}")

    def _on_space(self, _event: tk.Event) -> str | None:
        iid = self.tree.focus()
        if not iid:
            return None
        self._toggle_checked_iid(iid)
        return "break"

    def _toggle_checked_iid(self, iid: str) -> None:
        try:
            record = self.rows[int(iid)]
        except (IndexError, ValueError):
            return
        code = str(record.get("shortcode") or "")
        if not code:
            return
        if code in self.checked:
            self.checked.discard(code)
        else:
            self.checked.add(code)
        values = list(self.tree.item(iid, "values"))
        if values:
            values[0] = self._check_mark(code)
            self.tree.item(iid, values=values)
        self._update_selection_status()
        self._update_action_states()

    def select_all(self, kind: str | None = None) -> None:
        for iid in self._row_iids():
            record = self._record_for_iid(iid)
            if record is None:
                continue
            if kind is not None and self._kind_of(record) != kind:
                continue
            code = str(record.get("shortcode") or "")
            if not code:
                continue
            self.checked.add(code)
            tree = self._tree_for_iid(iid)
            if tree is None:
                continue
            values = list(tree.item(iid, "values"))
            if values:
                values[0] = self._check_mark(code)
                tree.item(iid, values=values)
        self._update_selection_status()
        self._update_action_states()

    def _rows_of_kind(self, kind: str) -> list[str]:
        return [
            iid
            for iid in self._row_iids()
            if (record := self._record_for_iid(iid)) is not None
            and self._kind_of(record) == kind
        ]

    def select_videos(self) -> None:
        self.clear_selection()
        self.select_all("reel")
        if self._rows_of_kind("reel"):
            self._select_tab(0)
        else:
            self.log_line("Nothing to select: no video links here.")

    def select_images(self) -> None:
        self.clear_selection()
        self.select_all("post")
        if self._rows_of_kind("post"):
            self._select_tab(1)
        else:
            self.log_line("Nothing to select: no image posts here. Turn on 'Also collect posts' and sync.")

    def clear_selection(self) -> None:
        self.checked.clear()
        for iid in self._row_iids():
            tree = self._tree_for_iid(iid)
            if tree is None:
                continue
            values = list(tree.item(iid, "values"))
            if values:
                values[0] = self._check_mark("")
                tree.item(iid, values=values)
        existing = self.tree.selection()
        if existing:
            self.tree.selection_remove(*existing)
        self._update_selection_status()
        self._update_action_states()
        self._update_preview()

    def _render_rows(self) -> None:
        selected_code = ""
        selection = self.tree.selection()
        if selection:
            record = self._record_for_iid(selection[0])
            if record is not None:
                selected_code = str(record.get("shortcode") or "")

        for tree in self.trees:
            tree.delete(*tree.get_children())
        self._code_to_iid = {}
        self._painted_selection = set()
        query = self.search_var.get().strip().lower()
        shown = 0
        grouped: dict[str, list[tuple[str, dict[str, Any], str]]] = {
            "reel": [],
            "post": [],
        }
        for index, record in self._ordered_rows():
            haystack = " ".join(
                str(record.get(key) or "")
                for key in ("url", "posted_at", "shortcode")
            ).lower()
            if query and query not in haystack:
                continue
            tag = "odd" if shown % 2 == 0 else "even"
            grouped[self._kind_of(record)].append((str(index), record, tag))
            shown += 1

        for kind, tree in (("reel", self.tree_reel), ("post", self.tree_post)):
            for iid, record, tag in grouped[kind]:
                code = str(record.get("shortcode") or "")
                downloaded = bool(code) and history.has(
                    self.username, code, self._history_mode(record)
                )
                posted = self._format_posted(record)
                if downloaded:
                    posted = "\u2713 " + posted
                tree.insert(
                    "",
                    "end",
                    iid=iid,
                    image=self._thumb_for(record),
                    values=(
                        self._check_mark(code),
                        posted,
                        record.get("url", ""),
                        "Copy",
                    ),
                    tags=(tag, "done") if downloaded else (tag,),
                )
                if code:
                    self._code_to_iid[code] = iid

        self._prime_visible_thumbs()

        if hasattr(self, "tab_reel_button"):
            self.tab_reel_button.configure(text="Videos \u00b7 " + str(len(grouped["reel"])))
            self.tab_post_button.configure(text="Posts \u00b7 " + str(len(grouped["post"])))
        self._paint_tabs()

        if selected_code:
            for iid in self._row_iids():
                record = self._record_for_iid(iid)
                if record is None:
                    continue
                if str(record.get("shortcode") or "") == selected_code:
                    self.tree.selection_set(iid)
                    self.tree.focus(iid)
                    self.tree.see(iid)
                    break
        else:
            existing = self.tree.selection()
            if existing:
                self.tree.selection_remove(*existing)

        self._sync_selection_images()

        if shown == 0:
            message = (
                "No links match your search."
                if self.rows
                else "No links yet.\nUse Sync to build the archive."
            )
            self.empty_label.config(text=message)
            self.empty_label.place(relx=0.5, rely=0.45, anchor="center")
        else:
            self.empty_label.place_forget()

        self._shown_count = shown
        self._query_active = bool(query)
        if query:
            self.list_hint.config(text=f"{shown} shown")
        else:
            self.list_hint.config(text="")
        self._update_selection_status()
        self._update_action_states()
        self._schedule_visible_previews()

    @staticmethod
    def _format_posted(record: dict[str, Any]) -> str:
        posted = record.get("posted_at")
        if not posted:
            return "Unknown date"
        value = str(posted).replace("T", " ").replace("Z", "")[:16]
        return f"~{value}" if record.get("estimated") else value

    def _thumb_for(self, record: dict[str, Any]) -> ImageTk.PhotoImage:
        """Return a row thumbnail; the decode happens on a worker thread."""
        code = str(record.get("shortcode") or "")
        if not code:
            return self._small_placeholder
        cached = self._thumb_cache.get(code)
        if cached is not None:
            return cached
        ready = self._thumb_pil.get(code)
        if ready is None:
            self._request_thumb(code)
            return self._small_placeholder
        photo = ImageTk.PhotoImage(ready)
        self._thumb_cache[code] = photo
        return photo

    def _request_thumb(self, code: str) -> None:
        if not code or code in self._thumb_pending:
            return
        if code in self._thumb_cache or code in self._thumb_pil:
            return
        # A 556-row grid would otherwise spawn 556 threads at once; the rows
        # that are not visible get their thumbnails when they scroll in.
        if len(self._thumb_pending) >= 48:
            return
        self._thumb_pending.add(code)
        threading.Thread(
            target=self._decode_thumb, args=(code,), daemon=True
        ).start()

    def _decode_thumb(self, code: str) -> None:
        image = None
        try:
            thumbs.ensure_small(code)
            path = thumbs.list_path(code)
            if path.is_file():
                with Image.open(path) as source:
                    flat = source.convert("RGB")
                rounded = Image.new("RGB", flat.size, CARD_BG)
                rounded.paste(flat, (0, 0), self._round_mask(flat.size, 8))
                image = rounded
        except Exception:
            image = None
        self.queue.put(("thumb", (code, image)))

    def _apply_thumb(self, code: str, image: Any) -> None:
        self._thumb_pending.discard(code)
        if image is None:
            self._thumb_cache[code] = self._small_placeholder
            return
        self._thumb_pil[code] = image
        photo = ImageTk.PhotoImage(image)
        self._thumb_cache[code] = photo
        iid = self._code_to_iid.get(code)
        tree = self._tree_for_iid(iid) if iid else None
        if tree is None or iid is None:
            return
        widget: ImageTk.PhotoImage = photo
        try:
            if iid in tree.selection():
                widget = self._selected_thumb({"shortcode": code})
        except tk.TclError:
            widget = photo
        try:
            tree.item(iid, image=widget)
        except tk.TclError:
            pass

    def _prime_visible_thumbs(self) -> None:
        """Warm the rows on screen so scrolling does not wait for decodes."""
        try:
            children = self.tree.get_children()
            first, last = self.tree.yview()
        except tk.TclError:
            return
        total = len(children)
        if not total:
            return
        start = max(0, int(first * total) - 2)
        stop = min(total, int(last * total) + 3)
        for iid in children[start:stop]:
            record = self._record_for_iid(iid)
            if record is not None:
                self._request_thumb(str(record.get("shortcode") or ""))

    def _preview_for(self, record: dict[str, Any]) -> ImageTk.PhotoImage:
        """Return the big preview; decoding happens on a worker thread."""
        code = str(record.get("shortcode") or "")
        if not code:
            return self._preview_placeholder
        cached = self._preview_cache.get(code)
        if cached is not None:
            return cached
        ready = self._preview_pil.get(code)
        if ready is None:
            self._request_preview(code)
            return self._preview_placeholder
        photo = ImageTk.PhotoImage(ready)
        self._preview_cache[code] = photo
        return photo

    def _request_preview(self, code: str) -> None:
        if not code or code in self._preview_pending:
            return
        self._preview_pending.add(code)
        threading.Thread(
            target=self._decode_preview, args=(code,), daemon=True
        ).start()

    def _decode_preview(self, code: str) -> None:
        canvas = None
        try:
            path = thumbs.preview_path(code)
            if path.is_file():
                box = self._preview_box
                canvas = Image.new("RGB", box, CARD_BG)
                with Image.open(path) as image:
                    image = ImageOps.exif_transpose(image).convert("RGB")
                    image.thumbnail(box, Image.Resampling.LANCZOS)
                    x = (canvas.width - image.width) // 2
                    y = (canvas.height - image.height) // 2
                    canvas.paste(image, (x, y), self._round_mask(image.size, 12))
        except Exception:
            canvas = None
        self.queue.put(("preview", (code, canvas)))

    def _apply_preview(self, code: str, canvas: Any) -> None:
        self._preview_pending.discard(code)
        if canvas is not None:
            self._preview_pil[code] = canvas
            self._preview_cache[code] = ImageTk.PhotoImage(canvas)
        record = self._selected_record()
        if record is not None and str(record.get("shortcode") or "") == code:
            self._update_preview()

    def _on_preview_resize(self, event: tk.Event) -> None:
        width = max(120, min(thumbs.PREVIEW_BOX[0], event.width - 36))
        height = max(140, min(thumbs.PREVIEW_BOX[1], event.height - 260))
        box = (int(width), int(height))
        if abs(box[0] - self._preview_box[0]) < 8 and abs(box[1] - self._preview_box[1]) < 8:
            return
        self._preview_box = box
        self._preview_placeholder = self._placeholder(box)
        self._preview_cache.clear()
        self._update_preview()

    def _update_preview(self) -> None:
        selection = self.tree.selection()
        record = next(
            (rec for rec in (self._record_for_iid(iid) for iid in selection) if rec),
            None,
        )
        if record is None:
            self._preview_photo = self._preview_placeholder
            self.preview_image_label.configure(image=self._preview_photo)
            self.preview_date.config(text="No reel selected")
            self.preview_note.config(text="Select a reel to see its cover image.")
            self.preview_url.config(text="")
            self.preview_fetch_button.configure(text="Fetch preview")
            self._update_action_states()
            return

        code = str(record.get("shortcode") or "")
        self._preview_photo = self._preview_for(record)
        self.preview_image_label.configure(image=self._preview_photo)
        self.preview_date.config(text=self._format_posted(record))
        self.preview_url.config(text=str(record.get("url") or ""))
        has_preview = thumbs.has(code)
        loading = code in self._preview_loading
        if len(selection) > 1:
            note = f"{len(selection)} selected; showing the first."
        elif loading:
            note = "Loading cover image..."
        elif has_preview:
            note = "Compressed cover image from Instagram."
        else:
            note = "No cover saved yet. Use Fetch previews."
        self.preview_note.config(text=note)
        if loading:
            button_text = "Loading..."
        elif has_preview:
            button_text = "Preview saved"
        else:
            button_text = "Fetch preview"
        self.preview_fetch_button.configure(text=button_text)
        self._update_action_states()

    def _selected_record(self) -> dict[str, Any] | None:
        selection = self.tree.selection()
        if not selection:
            return None
        try:
            return self.rows[int(selection[0])]
        except (IndexError, ValueError):
            return None

    # ------------------------------------------------------------------ calendar

    def open_calendar(self) -> None:
        window = self.calendar_window
        if window is not None and window.winfo_exists():
            window.lift()
            self._populate_calendar()
            return

        window = tk.Toplevel(self.root)
        window.title("Sugar Scraper · Posting calendar")
        window.configure(bg=BG)
        window.geometry("740x720")
        window.minsize(560, 420)
        self.calendar_window = window

        header = tk.Frame(window, bg=BG)
        header.pack(fill="x", padx=18, pady=(16, 4))
        tk.Label(
            header,
            text="Posting calendar",
            bg=BG,
            fg=TEXT,
            font=(self.font_family, 18, "bold"),
            anchor="w",
        ).pack(anchor="w")
        self.calendar_summary = tk.Label(
            header,
            text="",
            bg=BG,
            fg=MUTED,
            font=(self.font_family, 10),
            anchor="w",
            justify="left",
        )
        self.calendar_summary.pack(anchor="w", pady=(2, 0))

        controls = tk.Frame(header, bg=BG)
        controls.pack(anchor="w", pady=(8, 0))
        tk.Label(
            controls,
            text="YEAR",
            bg=BG,
            fg=MUTED,
            font=(self.font_family, 8, "bold"),
        ).pack(side="left", padx=(0, 6))
        self.calendar_year_var = tk.StringVar()
        self.calendar_year_box = ttk.Combobox(
            controls,
            textvariable=self.calendar_year_var,
            state="readonly",
            width=10,
            values=[],
            font=(self.font_family, 9),
            style="Calendar.TCombobox",
        )
        self.calendar_year_box.pack(side="left")
        self.calendar_year_box.bind("<<ComboboxSelected>>", self._on_calendar_year)

        body = tk.Frame(window, bg=BG)
        body.pack(fill="both", expand=True, padx=18, pady=(8, 4))
        self.calendar_canvas = tk.Canvas(body, bg=BG, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(
            body,
            orient="vertical",
            command=self.calendar_canvas.yview,
            style="Vertical.TScrollbar",
        )
        self.calendar_canvas.configure(yscrollcommand=scrollbar.set)
        self.calendar_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.calendar_canvas.bind("<MouseWheel>", self._on_calendar_scroll)
        self.calendar_canvas.bind("<Button-4>", self._on_calendar_scroll)
        self.calendar_canvas.bind("<Button-5>", self._on_calendar_scroll)
        self.calendar_canvas.bind("<Motion>", self._on_calendar_motion)
        self.calendar_canvas.bind("<Button-1>", self._on_calendar_click)

        self.calendar_status = tk.Label(
            window,
            text="Hover a date for details. Click a date to copy its links.",
            bg=BG,
            fg=MUTED,
            font=(self.font_family, 9),
            anchor="w",
        )
        self.calendar_status.pack(fill="x", padx=18, pady=(0, 12))

        if sys.platform == "win32":
            _enable_dark_title_bar(window)  # type: ignore[arg-type]
        self._populate_calendar()

    def _populate_calendar(self) -> None:
        canvas = getattr(self, "calendar_canvas", None)
        if canvas is None or not canvas.winfo_exists():
            return
        canvas.delete("all")
        counts = self._calendar_counts()
        self._calendar_counts_cache = counts
        urls_by_day: dict[date, list[str]] = {}
        for record in self.rows:
            day = self._reel_date(record)
            url = record.get("url")
            if day is not None and url:
                urls_by_day.setdefault(day, []).append(str(url))
        self._calendar_urls_by_day = urls_by_day

        if not counts:
            self.calendar_summary.config(text=f"@{self.username} · no dated reels yet")
            self.calendar_status.config(text="Sync reels to see their post dates.")
            canvas.configure(scrollregion=(0, 0, 0, 0))
            return

        days = sorted(counts)
        first, last = days[0], days[-1]
        years = ["All years"] + [str(year) for year in sorted({d.year for d in counts}, reverse=True)]
        try:
            self.calendar_year_box.configure(values=years)
            if self.calendar_year_var.get() not in years:
                self.calendar_year_var.set(str(last.year))
        except tk.TclError:
            pass
        busiest = max(counts.values())
        busiest_day = max(counts, key=lambda day: (counts[day], day))
        self.calendar_summary.config(
            text=(
                f"@{self.username} · {len(self.rows)} reels · {len(counts)} active days · "
                f"busiest {busiest} on {busiest_day.strftime('%b %d, %Y')} (UTC)"
            )
        )
        if not str(self.calendar_status.cget("text")).startswith("Copied"):
            self.calendar_status.config(
                text="Hover a date for details. Click a date to copy its links."
            )

        months = self._month_starts(first, last)
        selected = self.calendar_year_var.get() if hasattr(self, "calendar_year_var") else ""
        if selected and selected != "All years":
            try:
                year = int(selected)
            except ValueError:
                year = None
            if year is not None:
                months = [date(year, month, 1) for month in range(12, 0, -1)]
        cell = 32
        gap = 4
        pad = 10
        month_w = 7 * (cell + gap) + 28
        month_h = 28 + 20 + 6 * (cell + gap) + 14
        columns = 2
        rows = (len(months) + columns - 1) // columns
        total_w = columns * month_w + (columns + 1) * pad
        total_h = rows * month_h + (rows + 1) * pad
        canvas.configure(scrollregion=(0, 0, total_w, total_h))
        for index, month in enumerate(months):
            column = index % columns
            row = index // columns
            ox = pad + column * (month_w + pad)
            oy = pad + row * (month_h + pad)
            self._draw_calendar_month(canvas, month, counts, ox, oy, cell, gap)

    def _draw_calendar_month(
        self,
        canvas: tk.Canvas,
        month: date,
        counts: dict[date, int],
        ox: int,
        oy: int,
        cell: int,
        gap: int,
    ) -> None:
        canvas.create_text(
            ox + 14,
            oy + 14,
            text=month.strftime("%B %Y"),
            anchor="w",
            fill=TEXT,
            font=(self.font_family, 11, "bold"),
        )
        for index, name in enumerate(CAL_DAYS):
            x = ox + 14 + index * (cell + gap) + cell / 2
            canvas.create_text(
                x,
                oy + 34,
                text=name,
                fill=MUTED,
                font=(self.font_family, 7, "bold"),
            )

        offset = month.weekday()
        days_in_month = monthrange(month.year, month.month)[1]
        today = datetime.now(timezone.utc).date()
        for day_number in range(1, days_in_month + 1):
            slot = offset + day_number - 1
            column = slot % 7
            row = slot // 7
            x = ox + 14 + column * (cell + gap)
            y = oy + 48 + row * (cell + gap)
            current = date(month.year, month.month, day_number)
            count = counts.get(current, 0)
            fill = CAL_FILLS.get(min(count, 4), CAL_FILLS[0])
            outline = ACCENT if current == today else ""
            tag = f"d:{current.isoformat()}"
            canvas.create_rectangle(
                x,
                y,
                x + cell,
                y + cell,
                fill=fill,
                outline=outline,
                width=1,
                tags=(tag,),
            )
            canvas.create_text(
                x + cell / 2,
                y + 10,
                text=str(day_number),
                fill=TEXT if count else MUTED,
                font=(self.font_family, 8),
                tags=(tag,),
            )
            if count:
                dots = min(count, 4)
                spacing = 4.5
                radius = 1.8
                total = (dots - 1) * spacing
                start = x + cell / 2 - total / 2
                dot_y = y + cell - 7
                for dot in range(dots):
                    cx = start + dot * spacing
                    canvas.create_oval(
                        cx - radius,
                        dot_y - radius,
                        cx + radius,
                        dot_y + radius,
                        fill=ACCENT,
                        outline="",
                        tags=(tag,),
                    )

    def _calendar_counts(self) -> dict[date, int]:
        counts: dict[date, int] = {}
        for record in self.rows:
            day = self._reel_date(record)
            if day is not None:
                counts[day] = counts.get(day, 0) + 1
        return counts

    @staticmethod
    def _reel_date(record: dict[str, Any]) -> date | None:
        posted = record.get("posted_at")
        if isinstance(posted, str) and len(posted) >= 10:
            try:
                return date.fromisoformat(posted[:10])
            except ValueError:
                pass
        taken = record.get("taken_at")
        if isinstance(taken, int):
            try:
                return datetime.fromtimestamp(taken, timezone.utc).date()
            except (OverflowError, OSError, ValueError):
                return None
        return None

    @staticmethod
    def _month_starts(first: date, last: date) -> list[date]:
        months: list[date] = []
        year, month = last.year, last.month
        while (year, month) >= (first.year, first.month):
            months.append(date(year, month, 1))
            month -= 1
            if month == 0:
                month = 12
                year -= 1
        return months

    def _calendar_day_at(self, event: tk.Event) -> date | None:
        canvas = self.calendar_canvas
        items = canvas.find_closest(canvas.canvasx(event.x), canvas.canvasy(event.y))
        if not items:
            return None
        for tag in canvas.gettags(items[0]):
            if tag.startswith("d:"):
                try:
                    return date.fromisoformat(tag[2:])
                except ValueError:
                    return None
        return None

    def _on_calendar_motion(self, event: tk.Event) -> None:
        day = self._calendar_day_at(event)
        if day is None:
            self.calendar_status.config(
                text="Hover a date for details. Click a date to copy its links."
            )
            return
        count = self._calendar_counts_cache.get(day, 0)
        if count:
            self.calendar_status.config(
                text=(
                    f"{day.strftime('%b %d, %Y')} (UTC) · {count} reel(s) · "
                    "click to copy"
                )
            )
        else:
            self.calendar_status.config(
                text=f"{day.strftime('%b %d, %Y')} (UTC) · no reels"
            )

    def _on_calendar_click(self, event: tk.Event) -> None:
        day = self._calendar_day_at(event)
        if day is None:
            return
        urls = self._calendar_urls_by_day.get(day, [])
        if not urls:
            self.calendar_status.config(
                text=f"{day.strftime('%b %d, %Y')} (UTC) · no reels"
            )
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append("\n".join(urls))
            self.root.update_idletasks()
        except tk.TclError:
            return
        self.calendar_status.config(
            text=f"Copied {len(urls)} link(s) from {day.strftime('%b %d, %Y')}."
        )
        self.log_line(f"Copied {len(urls)} link(s) from {day.isoformat()}.")

    def _on_calendar_year(self, _event: tk.Event | None = None) -> None:
        self._populate_calendar()

    def _on_calendar_scroll(self, event: tk.Event) -> None:
        number = getattr(event, "num", None)
        if number == 4:
            delta = -1
        elif number == 5:
            delta = 1
        else:
            delta = -1 if getattr(event, "delta", 0) > 0 else 1
        self.calendar_canvas.yview_scroll(delta, "units")

    def _refresh_calendar_if_open(self) -> None:
        window = self.calendar_window
        if window is not None and window.winfo_exists():
            self._populate_calendar()

    def _update_selection_status(self) -> None:
        videos = sum(1 for record in self.rows if self._kind_of(record) == "reel")
        images = len(self.rows) - videos
        if self._query_active:
            text = f"{self._shown_count} of {len(self.rows)} links"
        elif self.rows:
            text = f"{len(self.rows)} links"
        else:
            text = "No links yet"
        if self.checked:
            text += f" · {len(self.checked)} checked"
        self.status_label.config(text=text)
        self.download_button.configure(text=self._download_label())

    def _target_records(self) -> list[dict[str, Any]]:
        if self.checked:
            return [
                record
                for record in self.rows
                if str(record.get("shortcode") or "") in self.checked
            ]
        records: list[dict[str, Any]] = []
        for iid in self.tree.selection():
            record = self._record_for_iid(iid)
            if record is not None:
                records.append(record)
        return records

    def _download_label(self) -> str:
        targets = self._target_records()
        if targets:
            kinds = {self._kind_of(record) for record in targets}
        else:
            on_posts = self.notebook.index(self.notebook.select()) == 1
            kinds = {"post"} if on_posts else {"reel"}
        if kinds == {"post"}:
            label = "Download images"
        elif kinds == {"reel"}:
            label = "Download video"
        else:
            label = "Download video + images"
        return f"{label} ({len(self.checked)})" if self.checked else label

    def _update_action_states(self) -> None:
        if self.busy and self.busy_kind != "download":
            return
        selection = self.tree.selection()
        has_selection = bool(selection)
        has_targets = has_selection or bool(self.checked)
        target_state = "normal" if has_targets else "disabled"
        self.download_button.configure(
            state=target_state,
            bg=ACCENT if target_state == "normal" else CARD_ALT,
            fg="#FFFFFF" if target_state == "normal" else MUTED,
        )
        self.copy_button.configure(state="normal" if has_selection else "disabled")
        self.open_button.configure(state="normal" if has_selection else "disabled")

        selected_has_preview = False
        selected_loading = False
        record = self._selected_record()
        if record is not None:
            code = str(record.get("shortcode") or "")
            selected_has_preview = thumbs.has(code)
            selected_loading = code in self._preview_loading
        self.preview_fetch_button.configure(
            state=(
                "disabled"
                if selected_has_preview or selected_loading or not has_selection
                else "normal"
            )
        )

    def _schedule_visible_previews(self, delay: int = 600) -> None:
        if self._prime_after is not None:
            try:
                self.root.after_cancel(self._prime_after)
            except tk.TclError:
                pass
        self._prime_after = self.root.after(delay, self._prime_visible_previews)

    def _prime_visible_previews(self) -> None:
        self._prime_after = None
        if not self.auto_previews_enabled or self._compacting:
            return
        if self.busy and self.busy_kind != "download":
            return
        for record in self._visible_preview_records():
            self._queue_preview(record)

    def _visible_preview_records(self, limit: int = 24) -> list[dict[str, Any]]:
        visible: list[dict[str, Any]] = []
        for iid in self.tree.get_children():
            try:
                box = self.tree.bbox(iid)
            except tk.TclError:
                box = ()
            if not box:
                continue
            try:
                record = self.rows[int(iid)]
            except (IndexError, ValueError):
                continue
            visible.append(record)
            if len(visible) >= limit:
                break
        return visible

    def _on_tree_scroll(self, _event: tk.Event | None = None) -> None:
        self._prime_visible_thumbs()
        self._schedule_visible_previews(300)

    def _scroll_tree(self, *args: Any) -> None:
        self.tree.yview(*args)
        self._on_tree_scroll()

    def _queue_selected_preview(self) -> None:
        record = self._selected_record()
        if record is not None:
            self._queue_preview(record)

    def _queue_preview(self, record: dict[str, Any], *, force: bool = False) -> None:
        if not self.auto_previews_enabled or self._compacting:
            return
        if self.busy and self.busy_kind != "download":
            return
        code = record.get("shortcode")
        if not isinstance(code, str) or not code:
            return
        if thumbs.has(code):
            return
        if not force and not thumbs.should_retry(code):
            return

        with self._preview_lock:
            if code in self._preview_queued or code in self._preview_inflight:
                return
            if self._preview_queue.qsize() >= 50:
                return
            self._preview_queued.add(code)
            self._preview_loading.add(code)
            self._preview_queue.put((record, force))
            if self._preview_worker is None or not self._preview_worker.is_alive():
                self._preview_worker = threading.Thread(
                    target=self._auto_preview_worker,
                    daemon=True,
                )
                self._preview_worker.start()

        selected = self._selected_record()
        if selected is not None and str(selected.get("shortcode") or "") == code:
            self._update_preview()

    def _auto_preview_worker(self) -> None:
        try:
            cookie = self._cookie_file()
        except Exception:
            cookie = None

        while True:
            with self._preview_lock:
                try:
                    record, force = self._preview_queue.get_nowait()
                except queue.Empty:
                    self._preview_worker = None
                    return
                code = str(record.get("shortcode") or "")
                self._preview_queued.discard(code)
                self._preview_inflight.add(code)

            while self.busy:
                time.sleep(0.5)

            try:
                if thumbs.has(code):
                    thumbs.mark_ok(code)
                    self.queue.put(("preview_ready", code))
                    continue
                if not force and not thumbs.should_retry(code):
                    self.queue.put(("preview_failed", code))
                    continue
                if cookie is None:
                    try:
                        cookie = self._cookie_file()
                    except Exception:
                        cookie = None
                thumbs.fetch(record, cookie)
                thumbs.mark_ok(code)
                self.queue.put(("preview_ready", code))
            except Exception as exc:
                thumbs.mark_failed(code)
                self.post_log(f"Preview unavailable for {code}: {exc}")
                self.queue.put(("preview_failed", code))
            finally:
                with self._preview_lock:
                    self._preview_inflight.discard(code)
                    self._preview_loading.discard(code)

    def _on_preview_ready(self, code: str) -> None:
        self._preview_loading.discard(code)
        self._thumb_cache.pop(code, None)
        self._thumb_selected_cache.pop(code, None)
        self._preview_cache.pop(code, None)
        self._thumb_pil.pop(code, None)
        self._preview_pil.pop(code, None)
        iid = self._code_to_iid.get(code)
        tree = self._tree_for_iid(iid) if iid else None
        if iid and tree is not None:
            record = self._record_for_iid(iid)
            if record is not None:
                image = (
                    self._selected_thumb(record)
                    if iid in tree.selection()
                    else self._thumb_for(record)
                )
                tree.item(iid, image=image)
        selected = self._selected_record()
        if selected is not None and str(selected.get("shortcode") or "") == code:
            self._update_preview()

    def _on_preview_failed(self, code: str) -> None:
        self._preview_loading.discard(code)
        selected = self._selected_record()
        if selected is not None and str(selected.get("shortcode") or "") == code:
            self._update_preview()

    def _start_preview_compaction(self) -> None:
        try:
            needed = thumbs.needs_compaction()
        except Exception:
            needed = False
        if not needed:
            return
        self._compacting = True
        self.log_line("Compacting preview cache...")
        thread = threading.Thread(target=self._compact_previews_worker, daemon=True)
        thread.start()

    def _compact_previews_worker(self) -> None:
        try:
            count = thumbs.compact_all()
        except Exception:
            self.post_log(traceback.format_exc())
            count = 0
        self.queue.put(("compacted", count))

    # ------------------------------------------------------------------- logging

    def log_line(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", f"{time.strftime('%H:%M:%S')}  {text.rstrip()}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def post_log(self, text: str) -> None:
        self.queue.put(("log", text))

    def post_done(self) -> None:
        self.queue.put(("done", None))

    def post_progress(self, percent: float, text: str) -> None:
        self.queue.put(("progress", (float(percent), text)))

    def _show_progress(self, percent: float, text: str) -> None:
        if not self.progress_row.winfo_manager():
            self.progress_row.pack(fill="x", padx=14, pady=(0, 5), before=self.log)
        self.progress.configure(value=max(0.0, min(100.0, percent)))
        self.progress_label.configure(text=text)

    def _hide_progress(self) -> None:
        if self.progress_row.winfo_manager():
            self.progress_row.pack_forget()
        self.progress.configure(value=0)
        self.progress_label.configure(text="")

    def _drain(self) -> None:
        try:
            while True:
                kind, value = self.queue.get_nowait()
                if kind == "log":
                    self.log_line(str(value))
                elif kind == "progress":
                    self._show_progress(*value)
                elif kind == "refresh":
                    self.refresh()
                elif kind == "update_checked":
                    self._handle_update_check(value)
                elif kind == "preview_ready":
                    self._on_preview_ready(str(value))
                elif kind == "preview_failed":
                    self._on_preview_failed(str(value))
                elif kind == "compacted":
                    self._compacting = False
                    if value:
                        self.log_line(f"Compacted {int(value)} preview(s).")
                    self.refresh()
                elif kind == "thumb":
                    self._apply_thumb(*value)
                elif kind == "preview":
                    self._apply_preview(*value)
                elif kind == "done":
                    self._set_busy(False)
                elif kind == "quit":
                    self.root.destroy()
                    return
        except queue.Empty:
            pass
        self.root.after(100, self._drain)

    # --------------------------------------------------------------- task runner

    def _buttons(self) -> list[tk.Button]:
        buttons = [
            self.login_button,
            self.sync_button,
            self.profile_load_button,
            self.refresh_button,
            self.sort_button,
            self.select_videos_button,
            self.select_images_button,
            self.clear_selection_button,
            self.fetch_previews_button,
            self.calendar_button,
            self.open_downloads_button,
            self.download_button,
            self.copy_button,
            self.preview_fetch_button,
            self.open_button,
        ]
        if self.update_button is not None:
            buttons.append(self.update_button)
        return buttons

    def _browsing_buttons(self) -> list[tk.Button]:
        """Buttons that only read local data, so a download does not block them."""
        buttons = [
            self.refresh_button,
            self.sort_button,
            self.select_videos_button,
            self.select_images_button,
            self.clear_selection_button,
            self.calendar_button,
            self.open_downloads_button,
            self.copy_button,
            self.preview_fetch_button,
            self.open_button,
        ]
        if getattr(self, "history_button", None) is not None:
            buttons.append(self.history_button)
        return buttons

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        if not busy:
            self.busy_kind = None
        state = "disabled" if busy else "normal"
        for button in self._buttons():
            button.configure(state=state)
        if busy and self.busy_kind == "download":
            # A download keeps running in the background, so browsing stays usable.
            for button in self._browsing_buttons():
                button.configure(state="normal")
        try:
            self.profile_entry.configure(state=state)
        except tk.TclError:
            pass
        if not busy:
            self._update_action_states()
            self._schedule_visible_previews()

    def _run(self, worker: Callable[[], None], *, kind: str = "task") -> None:
        if self.busy:
            return
        self.busy_kind = kind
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

    # ------------------------------------------------------------------- updates

    def on_check_updates(self) -> None:
        if self.busy:
            return
        if self.update_available is not None:
            release = self.update_available
            if messagebox.askyesno(
                "Sugar Scraper",
                f"Install Sugar Scraper v{release.version} now?",
            ):
                self._start_update(release)
            return
        thread = threading.Thread(
            target=self._check_updates,
            args=(True,),
            daemon=True,
        )
        thread.start()

    def _auto_check_updates(self) -> None:
        if self.busy:
            return
        thread = threading.Thread(
            target=self._check_updates,
            args=(False,),
            daemon=True,
        )
        thread.start()

    def _check_updates(self, manual: bool) -> None:
        try:
            release = updater.check_for_update(__version__)
        except updater.UpdateError as exc:
            self.queue.put(("update_checked", (manual, None, str(exc))))
            return
        self.queue.put(("update_checked", (manual, release, None)))

    def _handle_update_check(
        self,
        result: tuple[bool, updater.Release | None, str | None],
    ) -> None:
        manual, release, error = result
        if error is not None:
            if manual:
                self.log_line(error)
            return
        if release is None:
            if self.update_button is not None:
                self.update_button.config(text="Check for updates")
            if manual:
                self.log_line(f"Already up to date (v{__version__}).")
            return

        self.update_available = release
        if self.update_button is not None:
            self.update_button.config(text=f"Update to v{release.version}")
        self.log_line(f"Update available: v{release.version}")
        if self.busy:
            return
        if messagebox.askyesno(
            "Sugar Scraper",
            f"Version {release.version} is available.\n\nDownload and install it now?",
        ):
            self._start_update(release)
        else:
            if self.update_button is not None:
                self.update_button.config(text="Check for updates")
            self.log_line(
                f"Keeping v{__version__}. Press 'Check for updates' whenever you want it."
            )

    def _start_update(self, release: updater.Release) -> None:
        if self.busy:
            return
        self._set_busy(True)
        thread = threading.Thread(
            target=self._update_worker,
            args=(release,),
            daemon=True,
        )
        thread.start()

    def _update_worker(self, release: updater.Release) -> None:
        try:
            self.post_log(f"Downloading Sugar Scraper v{release.version}...")
            installer = updater.download(release)
            self.post_log("Installing update. Sugar Scraper will restart when it finishes.")
            updater.launch_installer(installer, version=release.version)
            self.queue.put(("quit", None))
        except updater.UpdateError as exc:
            self.post_log(str(exc))
            self.post_done()
        except Exception:
            self.post_log(traceback.format_exc())
            self.post_done()

    # -------------------------------------------------------------------- login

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
                thumbs.clear_failures()
                self.post_log("Already logged in. Session saved.")
                return
            page = browser.open_page(ctx)
            page.goto(
                "https://www.instagram.com/accounts/login/",
                wait_until="domcontentloaded",
            )
            for _ in range(300):
                try:
                    if browser.has_session(ctx):
                        thumbs.clear_failures()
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

    # --------------------------------------------------------------------- sync

    def on_sync(self) -> None:
        previous = self.username
        if not self._apply_username():
            return
        if self.username != previous:
            self.refresh()
        username = self.username
        self._run(lambda: self._sync(username))

    def _sync(self, username: str) -> None:
        if not self._has_any_session():
            self.post_log(
                "Not logged in. Click Login, or log in at instagram.com in Firefox, then retry."
            )
            return

        session = firefox.find_session()
        if session is not None:
            self.post_log(f"Using the Instagram session from Firefox: {session.profile}")

        payload = store.load(username)
        pulled = self._pull_shared(username, payload)
        if pulled:
            payload = store.load(username)

        known = store.shortcodes(payload)
        browser.ensure_dirs()
        include_posts = bool(self.include_posts_var.get())
        effective_stop, backfill = collect.plan_sweep(
            username, include_posts=include_posts, stop_on_known=True
        )
        label = "reels and posts" if include_posts else "reels"
        self.post_log(f"Looking for new {label} from @{username}...")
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
            if backfill:
                self.post_log(
                    "First sweep with posts: walking the whole grid once so posts "
                    "behind known reels are found too."
                )
            reels = collect.collect_reels(
                ctx,
                username,
                known=known,
                stop_on_known=effective_stop,
                include_posts=include_posts,
            )
            if backfill and known:
                reels = [reel for reel in reels if reel.shortcode not in known]
            if backfill and reels:
                collect.mark_posts_backfilled(username)

        if reels:
            store.save(reels, username, merge=True)
            noun = "link(s)" if include_posts else "reel(s)"
            self.post_log(f"Found {len(reels)} new {noun} for @{username}.")

        if not reels and not pulled:
            self.post_log(f"No new reels for @{username}. Nothing to save.")
            return

        total = self._archive_total(username)
        if total:
            self.post_log(f"Archive for @{username} now has {total} reels.")
        self.queue.put(("refresh", None))

        fresh = pulled + [reel.to_dict() for reel in reels]
        if fresh:
            self._publish_shared(username)
            self._fetch_thumbnail_records(fresh)

    def _pull_shared(
        self,
        username: str,
        payload: dict[str, Any] | None,
    ) -> list[dict[str, Any]]:
        if not remote.enabled_for(username):
            return []
        try:
            shared = remote.pull(username)
        except remote.RemoteError as exc:
            self.post_log(f"Shared feed skipped: {exc}")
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
        self.post_log(
            f"Pulled {len(fresh)} new link(s) for @{username} from the shared feed."
        )
        return fresh

    def _publish_shared(self, username: str) -> None:
        if not remote.enabled_for(username):
            return
        try:
            result = remote.publish(username, store.load(username))
        except remote.RemoteError as exc:
            self.post_log(f"Share skipped: {exc}")
            return
        self.post_log(
            f"Shared feed updated for @{username}: "
            f"added {result.added}, now {result.total} reels."
        )

    def _archive_total(self, username: str) -> int:
        payload = store.load(username)
        if not payload:
            return 0
        return int(payload.get("count", len(payload.get("reels", []))))

    # --------------------------------------------------------------- thumbnails

    def _missing_previews(self) -> list[dict[str, Any]]:
        missing: list[dict[str, Any]] = []
        seen: set[str] = set()
        for record in self.rows:
            code = record.get("shortcode")
            if not isinstance(code, str) or not code or code in seen:
                continue
            seen.add(code)
            if not thumbs.has(code):
                missing.append(record)
        return missing

    def on_fetch_previews(self) -> None:
        if self.busy and self.busy_kind != "download":
            return
        missing = self._missing_previews()
        if not missing:
            self.log_line("All previews are already saved.")
            return
        if len(missing) > 20 and not messagebox.askyesno(
            "Fetch previews",
            f"{len(missing)} cover images are missing.\n\n"
            "Only compressed cover images are downloaded, but this can take "
            "several minutes for the bundled archive. Continue?",
        ):
            return
        self._run(lambda: self._fetch_thumbnail_records(missing, force=True))

    def on_fetch_selected_preview(self) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        record = self.rows[int(selection[0])]
        self._run(lambda: self._fetch_thumbnail_records([record], force=True))

    def _fetch_thumbnail_records(
        self,
        records: list[dict[str, Any]],
        *,
        force: bool = False,
    ) -> None:
        while self._compacting:
            time.sleep(0.5)

        todo: list[dict[str, Any]] = []
        seen: set[str] = set()
        for record in records:
            code = record.get("shortcode")
            if not isinstance(code, str) or not code or code in seen:
                continue
            seen.add(code)
            if not thumbs.has(code) and (force or thumbs.should_retry(code)):
                todo.append(record)

        if not todo:
            return

        cookie = self._cookie_file()
        if cookie is None:
            self.post_log("No Instagram cookies found; trying anonymous cover downloads.")
        total = len(todo)
        self.post_log(f"Downloading {total} compressed cover image(s)...")

        work: queue.Queue[dict[str, Any] | None] = queue.Queue()
        for record in todo:
            work.put(record)
        workers = min(4, total)
        for _ in range(workers):
            work.put(None)

        lock = threading.Lock()
        stats = {"done": 0, "ok": 0, "failed": 0}

        def worker() -> None:
            while True:
                record = work.get()
                if record is None:
                    return
                code = str(record.get("shortcode") or "")
                try:
                    thumbs.fetch(record, cookie)
                    thumbs.mark_ok(code)
                    with lock:
                        stats["ok"] += 1
                except thumbs.ThumbnailFailed as exc:
                    thumbs.mark_failed(code)
                    self.post_log(f"  {code}: {exc}")
                    with lock:
                        stats["failed"] += 1
                except Exception as exc:
                    thumbs.mark_failed(code)
                    self.post_log(f"  {code}: {exc}")
                    with lock:
                        stats["failed"] += 1

                with lock:
                    stats["done"] += 1
                    done = stats["done"]
                if done == total or done % 10 == 0:
                    self.post_log(f"  processed {done}/{total}")

        threads = [
            threading.Thread(target=worker, daemon=True)
            for _ in range(workers)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.post_log(f"Previews ready: {stats['ok']}/{total}.")
        self.queue.put(("refresh", None))

    # ---------------------------------------------------------------- downloads

    def _download_targets(self) -> list[dict[str, Any]]:
        if self.checked:
            targets = [
                record
                for _, record in self._ordered_rows()
                if str(record.get("shortcode") or "") in self.checked
            ]
            if targets:
                return targets
        return [
            record
            for record in (self._record_for_iid(iid) for iid in self.tree.selection())
            if record
        ]

    def _confirm_redownload(
        self,
        records: list[dict[str, Any]],
        *,
        audio: bool = False,
        images: bool = False,
        both: bool = False,
    ) -> bool:
        previous = 0
        for record in records:
            is_post = str(record.get("kind") or "") == collect.KIND_POST
            if images:
                mode = "images"
            elif audio:
                mode = "audio"
            else:
                mode = "images" if is_post else "video"
            code = str(record.get("shortcode") or "")
            if code and history.has(self.username, code, mode):
                previous += 1
        if not previous:
            return True
        if not messagebox.askyesno(
            "Already downloaded",
            f"{previous} of the {len(records)} selected item(s) are already in your "
            "download history.\n\nDownload them again?",
        ):
            self.log_line("Cancelled: nothing was downloaded.")
            return False
        return True

    def on_download(self) -> None:
        selected = self._download_targets()
        if not selected:
            messagebox.showinfo(
                "Sugar Scraper",
                "Check one or more rows, or select rows with Ctrl/Shift.",
            )
            return
        if not self._confirm_redownload(selected, both=True):
            return
        account = self.username
        self._run(
            lambda: self._download_records(selected, username=account, both=True),
            kind="download",
        )

    def on_download_audio(self) -> None:
        selected = self._download_targets()
        if not selected:
            messagebox.showinfo(
                "Sugar Scraper",
                "Check one or more rows, or select rows with Ctrl/Shift.",
            )
            return
        if not self._confirm_redownload(selected, audio=True):
            return
        account = self.username
        self._run(
            lambda: self._download_records(selected, username=account, audio=True),
            kind="download",
        )

    def on_download_images(self) -> None:
        selected = self._download_targets()
        if not selected:
            messagebox.showinfo(
                "Sugar Scraper",
                "Check one or more rows, or select rows with Ctrl/Shift.",
            )
            return
        if not self._confirm_redownload(selected, images=True):
            return
        account = self.username
        self._run(
            lambda: self._download_records(selected, username=account, images=True),
            kind="download",
        )

    def on_double_click(self, event: tk.Event) -> None:
        if self.tree.identify_column(event.x) in ("#1", "#4"):
            return
        iid = self.tree.identify_row(event.y)
        if not iid:
            self.on_download()
            return
        try:
            record = self.rows[int(iid)]
        except (IndexError, ValueError):
            return
        account = self.username
        self._run(
            lambda: self._download_records([record], username=account),
            kind="download",
        )

    def on_open_reel(self) -> None:
        selection = self.tree.selection()
        record = next(
            (rec for rec in (self._record_for_iid(iid) for iid in selection) if rec),
            None,
        )
        if record is None:
            return
        url = record.get("url")
        if url:
            webbrowser.open(str(url))

    def _download_records(
        self,
        records: list[dict[str, Any]],
        *,
        username: str | None = None,
        audio: bool = False,
        images: bool = False,
        video: bool = False,
        both: bool = False,
    ) -> None:
        account = username or self.username
        out_dir = browser.account_download_dir(account, audio=audio, images=images)
        out_dir.mkdir(parents=True, exist_ok=True)
        cookie = self._cookie_file()
        if cookie is not None:
            self.post_log(f"Using cookies from {cookie}")
        else:
            self.post_log("No Instagram cookies found; trying an anonymous download.")

        if both:
            kind = "video + images"
        elif images:
            kind = "images"
        elif audio:
            kind = "audio"
        else:
            kind = "video"
        failures = 0
        saved_total = 0
        total = max(1, len(records))
        with downloader.render_session():
            self.post_progress(0.0, f"Starting {len(records)} item(s)")
            for index, record in enumerate(records):
                url = record.get("url")
                if not url:
                    continue
                is_post = str(record.get("kind") or "") == collect.KIND_POST
                if images:
                    wants_images = True
                elif audio:
                    wants_images = False
                elif both:
                    # Both: reels save their video, posts save their photos, in one run.
                    wants_images = is_post
                else:
                    # A photo post has no video stream, so it always saves its photos,
                    # even when the radio is on Video.
                    wants_images = is_post
                target_dir = (
                    browser.account_download_dir(account, images=True)
                    if wants_images
                    else out_dir
                )
                target_dir.mkdir(parents=True, exist_ok=True)
                if video and is_post:
                    self.post_log("Photo post, so the photos are saved instead of a video.")
                code = str(record.get("shortcode") or "")
                self.post_log(f"Downloading {'images' if wants_images else kind}: {url}")
                self.post_progress(
                    (index / total) * 100.0,
                    f"Downloading {index + 1} / {total} \u00b7 {code or url}",
                )

                def _file_progress(percent: float, position: int = index) -> None:
                    value = ((position + max(0.0, min(100.0, percent)) / 100.0) / total) * 100.0
                    self.post_progress(
                        value,
                        f"Downloading {position + 1} / {total} \u00b7 {code or url}"
                        f" \u00b7 {percent:.0f}%",
                    )

                saved_files: list[Path] = []
                try:
                    if wants_images:
                        paths = downloader.download_images(
                            str(url), target_dir, cookie, progress=_file_progress
                        )
                        for path in paths:
                            self.post_log(f"  saved to {path}")
                        saved_files = [Path(str(path)) for path in paths]
                        saved_total += len(paths)
                    else:
                        path = downloader.download(
                            str(url),
                            out_dir,
                            cookie,
                            audio=audio,
                            progress=_file_progress,
                        )
                        self.post_log(f"  saved to {path}")
                        saved_files = [Path(str(path))]
                        saved_total += 1
                except downloader.DownloadFailed as exc:
                    failures += 1
                    self.post_log(f"  failed: {exc}")
                if saved_files:
                    history.add(
                        account,
                        record,
                        saved_files,
                        mode="images" if wants_images else ("audio" if audio else "video"),
                    )

        self.post_progress(100.0, f"Done: {saved_total} file(s) saved")
        self.queue.put(("refresh", None))

        if both:
            self.post_log(
                f"Done ({kind}). {saved_total} file(s) saved, {failures} failed. "
                f"Folders: {browser.account_download_dir(account)} and "
                f"{browser.account_download_dir(account, images=True)}"
            )
            return

        if images:
            self.post_log(
                f"Done ({kind}). {saved_total} photo(s) saved, "
                f"{failures} post(s) failed. Folder: {browser.account_download_dir(account, images=True)}"
            )
            return

        succeeded = len(records) - failures
        self.post_log(
            f"Done ({kind}). {succeeded} succeeded, {failures} failed. Folder: {out_dir}"
        )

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

    def open_history(self) -> None:
        window = getattr(self, "history_window", None)
        if window is not None and window.winfo_exists():
            window.reload()
            window.lift()
            window.focus_force()
            return
        self.history_window = HistoryWindow(self)

    def open_downloads(self) -> None:
        path = browser.account_download_root(self.username)
        path.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(str(path))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except Exception as exc:
            messagebox.showerror("Sugar Scraper", f"Could not open {path}: {exc}")


class SearchesWindow(tk.Toplevel):
    """Accounts this app has already loaded, each row with a delete button."""

    def __init__(self, app: "App") -> None:
        super().__init__(app.root)
        self.app = app
        self.title("Recent accounts")
        self.configure(bg=BG)
        self.geometry("460x520")
        self.minsize(420, 340)
        self.transient(app.root)
        _set_title_bar(self, app.theme == "dark")

        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=18, pady=(16, 4))
        tk.Label(
            header,
            text="Recent accounts",
            bg=BG,
            fg=TEXT,
            font=app.f_h2,
            anchor="w",
        ).pack(side="left")
        self.count_label = tk.Label(
            header, text="", bg=BG, fg=MUTED, font=app.f_small, anchor="w"
        )
        self.count_label.pack(side="left", padx=(10, 0))
        tk.Label(
            self,
            text="Names you loaded or synced. Pick one to load it again, or remove it from this list.",
            bg=BG,
            fg=MUTED,
            font=app.f_small,
            anchor="w",
            justify="left",
            wraplength=410,
        ).pack(fill="x", padx=18, pady=(0, 12))

        footer = tk.Frame(self, bg=BG)
        footer.pack(side="bottom", fill="x", padx=18, pady=(0, 16))
        self.clear_button = app._button(
            footer, "Clear all", self.clear_all, kind="secondary", anchor="center"
        )
        self.clear_button.configure(padx=10, pady=6)
        self.clear_button.pack(side="left")
        self.close_button = app._button(
            footer, "Close", self.destroy, kind="secondary", anchor="center"
        )
        self.close_button.configure(padx=12, pady=6)
        self.close_button.pack(side="right")

        card = tk.Frame(self, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="both", expand=True, padx=18, pady=(0, 12))

        self.canvas = tk.Canvas(card, bg=CARD_BG, highlightthickness=0, bd=0)
        scroll = ttk.Scrollbar(card, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.list_frame = tk.Frame(self.canvas, bg=CARD_BG)
        self._window = self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.list_frame.bind(
            "<Configure>",
            lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.bind(
            "<Configure>",
            lambda event: self.canvas.itemconfigure(self._window, width=event.width),
        )
        self.empty_label = tk.Label(
            self.list_frame,
            text="No accounts yet. Load a handle and it will show up here.",
            bg=CARD_BG,
            fg=MUTED,
            font=app.f_small,
        )

        self.reload()

    def reload(self) -> None:
        for child in self.list_frame.winfo_children():
            child.destroy()
        rows = searches.entries()
        self.count_label.configure(text=f"{len(rows)} saved" if rows else "")
        self.clear_button.configure(state="normal" if rows else "disabled")
        if not rows:
            self.empty_label = tk.Label(
                self.list_frame,
                text="No accounts yet. Load a handle and it will show up here.",
                bg=CARD_BG,
                fg=MUTED,
                font=self.app.f_small,
            )
            self.empty_label.pack(pady=30)
            return
        for name, at in ((str(row["name"]), str(row.get("at") or "")) for row in rows):
            self._add_row(name, at)

    def _add_row(self, name: str, at: str) -> None:
        row = tk.Frame(self.list_frame, bg=CARD_BG)
        row.pack(fill="x", padx=6, pady=3)
        tk.Label(
            row,
            text=f"@{name}",
            bg=CARD_BG,
            fg=TEXT,
            font=(self.app.font_family, 10, "bold"),
            anchor="w",
        ).pack(side="left", padx=(6, 8), pady=7)
        when = at.replace("T", " ")[:16] if at else ""
        tk.Label(
            row, text=when, bg=CARD_BG, fg=MUTED, font=self.app.f_small, anchor="w"
        ).pack(side="left")
        remove = self.app._button(
            row, "✕", lambda: self.remove(name), kind="secondary", anchor="center"
        )
        remove.configure(padx=8, pady=2, font=(self.app.font_family, 9, "bold"))
        remove.pack(side="right", padx=(4, 6), pady=4)
        use = self.app._button(
            row, "Use", lambda: self.use(name), kind="secondary", anchor="center"
        )
        use.configure(padx=10, pady=2, font=(self.app.font_family, 8, "bold"))
        use.pack(side="right", padx=2, pady=4)

    def use(self, name: str) -> None:
        self.app.use_account(name)
        self.destroy()

    def remove(self, name: str) -> None:
        try:
            searches.forget(name)
        except OSError:
            pass
        self.app.log_line(f"Removed @{name} from recent accounts.")
        self.app._paint_recent()
        self.reload()

    def clear_all(self) -> None:
        try:
            searches.clear()
        except OSError:
            pass
        self.app.log_line("Cleared the recent accounts list.")
        self.app._paint_recent()
        self.reload()


class HistoryWindow(tk.Toplevel):
    """Everything this account already downloaded, and a way to grab it again."""

    def __init__(self, app: "App") -> None:
        super().__init__(app.root)
        self.app = app
        self.entries: list[dict[str, Any]] = []
        self.title(f"Download history \u00b7 @{app.username}")
        self.configure(bg=BG)
        self.geometry("820x580")
        self.minsize(660, 420)
        self.transient(app.root)
        _set_title_bar(self, app.theme == "dark")

        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=18, pady=(16, 10))
        tk.Label(
            header,
            text="Download history",
            bg=BG,
            fg=TEXT,
            font=app.f_h2,
            anchor="w",
        ).pack(side="left")
        self.count_label = tk.Label(
            header,
            text="",
            bg=BG,
            fg=MUTED,
            font=app.f_small,
            anchor="w",
        )
        self.count_label.pack(side="left", padx=(10, 0))

        footer = tk.Frame(self, bg=BG)
        footer.pack(side="bottom", fill="x", padx=18, pady=(0, 16))

        card = tk.Frame(self, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="both", expand=True, padx=18, pady=(0, 12))

        columns = ("when", "kind", "files", "url")
        self.tree = ttk.Treeview(
            card,
            columns=columns,
            show="tree headings",
            style="History.Treeview",
            selectmode="browse",
        )
        self._photos: dict[str, ImageTk.PhotoImage] = {}
        self._pending_thumbs: set[str] = set()
        self._thumb_queue: queue.Queue[str] = queue.Queue()
        self.tree.heading("#0", text="COVER")
        self.tree.column("#0", width=64, stretch=False, anchor="center")
        for column, title, width, anchor in (
            ("when", "DOWNLOADED", 150, "w"),
            ("kind", "TYPE", 140, "w"),
            ("files", "FILES", 60, "center"),
            ("url", "LINK", 420, "w"),
        ):
            self.tree.heading(column, text=title)
            self.tree.column(column, width=width, anchor=anchor, stretch=column == "url")
        scroll = ttk.Scrollbar(card, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.tag_configure("odd", background=CARD_BG)
        self.tree.tag_configure("even", background=CARD_BG)
        self.tree.bind("<Double-1>", lambda _event: self.open_file())

        self.download_button = app._button(
            footer, "Download again", self.download_again, kind="primary", anchor="center"
        )
        self.download_button.configure(padx=14, pady=6, font=(app.font_family, 9))
        self.download_button.pack(side="left")
        for text, command in (
            ("Open file", self.open_file),
            ("Open folder", self.open_folder),
            ("Forget", self.forget),
        ):
            button = app._button(footer, text, command, anchor="center")
            button.configure(padx=12, pady=6, font=(app.font_family, 9))
            button.pack(side="left", padx=(8, 0))
        close_button = app._button(footer, "Close", self.destroy, anchor="center")
        close_button.configure(padx=12, pady=6, font=(app.font_family, 9))
        close_button.pack(side="right")

        self.reload()
        self.after(250, self._poll_thumbs)

    # ---------------------------------------------------------------- helpers

    def _placeholder(self) -> ImageTk.PhotoImage:
        cached = getattr(self, "_placeholder_photo", None)
        if cached is not None:
            return cached
        photo = Image.new("RGB", (44, 62), CARD_ALT)
        self._placeholder_photo = ImageTk.PhotoImage(photo)
        return self._placeholder_photo

    def _photo(self, path: Path) -> ImageTk.PhotoImage:
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((44, 62), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (44, 62), CARD_BG)
            offset = ((44 - image.width) // 2, (62 - image.height) // 2)
            canvas.paste(image, offset, self.app._round_mask(image.size, 6))
            return ImageTk.PhotoImage(canvas)

    def _photo_for(self, entry: dict[str, Any]) -> ImageTk.PhotoImage:
        code = str(entry.get("shortcode") or "")
        cached = self._photos.get(code)
        if cached is not None:
            return cached
        photo = self._placeholder()
        try:
            path = thumbs.list_path(code)
            if path.is_file():
                photo = self._photo(path)
        except Exception:
            photo = self._placeholder()
        self._photos[code] = photo
        if code and not thumbs.has(code) and code not in self._pending_thumbs:
            self._pending_thumbs.add(code)
            threading.Thread(target=self._fetch_thumb, args=(entry,), daemon=True).start()
        return photo

    def _fetch_thumb(self, entry: dict[str, Any]) -> None:
        record = self._record(entry)
        record["shortcode"] = entry.get("shortcode")
        try:
            thumbs.fetch(record, self.app._cookie_file())
        except Exception:
            pass
        self._thumb_queue.put(str(entry.get("shortcode") or ""))

    def _poll_thumbs(self) -> None:
        if not self.winfo_exists():
            return
        updated = False
        while True:
            try:
                code = self._thumb_queue.get_nowait()
            except queue.Empty:
                break
            self._photos.pop(code, None)
            self._pending_thumbs.discard(code)
            updated = True
        if updated:
            for index, entry in enumerate(self.entries):
                if str(entry.get("shortcode") or "") in self._pending_thumbs:
                    continue
                iid = str(index)
                if self.tree.exists(iid):
                    self.tree.item(iid, image=self._photo_for(entry))
        self.after(400, self._poll_thumbs)

    def reload(self) -> None:
        self.entries = history.load(self.app.username)
        self.tree.delete(*self.tree.get_children())
        for index, entry in enumerate(self.entries):
            when = str(entry.get("at") or "").replace("T", " ").replace("+00:00", "")
            kind = "Photo post" if entry.get("kind") == collect.KIND_POST else "Reel"
            mode = str(entry.get("mode") or "video")
            label = f"{kind} \u00b7 {mode}" if mode != "video" or kind == "Reel" else kind
            tag = "odd" if index % 2 == 0 else "even"
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                image=self._photo_for(entry),
                values=(when[:16], label, entry.get("count") or len(entry.get("files") or []), entry.get("url", "")),
                tags=(tag,),
            )
        count = len(self.entries)
        self.count_label.configure(
            text=f"{count} item(s) saved before" if count else "Nothing downloaded yet"
        )

    def _selected(self) -> dict[str, Any] | None:
        selection = self.tree.selection()
        if not selection:
            return None
        try:
            return self.entries[int(selection[0])]
        except (ValueError, IndexError):
            return None

    def _record(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {
            "shortcode": entry.get("shortcode"),
            "kind": entry.get("kind") or "reel",
            "url": entry.get("url"),
            "posted_at": entry.get("posted_at"),
            "thumbnail_url": entry.get("thumbnail_url"),
        }

    # ---------------------------------------------------------------- actions

    def download_again(self) -> None:
        entry = self._selected()
        if entry is None:
            messagebox.showinfo("Download history", "Pick an entry first.")
            return
        record = self._record(entry)
        mode = str(entry.get("mode") or "video")
        self.app.log_line(f"Downloading again from history: {entry.get('url')}")
        self.app._run(
            lambda: self.app._download_records(
                [record],
                username=self.app.username,
                video=mode == "video",
                images=mode == "images",
                audio=mode == "audio",
            )
        )

    def open_file(self) -> None:
        entry = self._selected()
        if entry is None:
            messagebox.showinfo("Download history", "Pick an entry first.")
            return
        files = [Path(str(path)) for path in entry.get("files") or []]
        target = next((path for path in files if path.exists()), None)
        if target is None:
            messagebox.showinfo(
                "Download history",
                "That file is no longer on disk. Use Download again to fetch it.",
            )
            return
        _open_path(target)

    def open_folder(self) -> None:
        entry = self._selected()
        if entry is None:
            messagebox.showinfo("Download history", "Pick an entry first.")
            return
        files = [Path(str(path)) for path in entry.get("files") or []]
        folder = files[0].parent if files else browser.account_download_root(self.app.username)
        _open_path(folder)

    def forget(self) -> None:
        entry = self._selected()
        if entry is None:
            return
        removed = history.forget(
            self.app.username,
            str(entry.get("shortcode") or ""),
            str(entry.get("mode") or "video"),
        )
        if removed:
            self.app.log_line(
                f"Forgot {removed} history entr(y/ies) for {entry.get('shortcode')}."
            )
        self.reload()
        self.app.refresh()


def _open_path(path: Path) -> None:
    try:
        if sys.platform == "win32":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception as exc:  # pragma: no cover - desktop only
        messagebox.showerror("Sugar Scraper", f"Could not open {path}: {exc}")


def _enable_dark_title_bar(root: tk.Tk) -> None:
    _set_title_bar(root, False)


def _set_title_bar(root: tk.Tk, dark: bool) -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        value = ctypes.c_int(1 if dark else 0)
        for attribute in (20, 19):
            result = ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd,
                attribute,
                ctypes.byref(value),
                ctypes.sizeof(value),
            )
            if result == 0:
                break
    except Exception:
        pass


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
    app = App(root)
    _set_title_bar(root, app.theme == "dark")
    root.mainloop()


if __name__ == "__main__":
    main()
