"""Remember which accounts this app has loaded, so a handle is not retyped.

Only names the user actually loaded or synced are kept — this never looks at the
download folders, and it stores nothing but the handle and when it was used.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from typing import Any

from . import browser

VERSION = 1
MAX_ACCOUNTS = 30
_LOCK = threading.Lock()


def searches_path():
    """Where the list lives: ``~/.sugar-scraper/data/searches.json``."""
    return browser.DATA_DIR / "searches.json"


def _read() -> dict[str, Any]:
    path = searches_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"version": VERSION, "accounts": []}
    if not isinstance(data, dict):
        return {"version": VERSION, "accounts": []}
    accounts = data.get("accounts")
    if not isinstance(accounts, list):
        accounts = []
    return {"version": VERSION, "accounts": [row for row in accounts if isinstance(row, dict)]}


def _write(data: dict[str, Any]) -> None:
    path = searches_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
    temporary.replace(path)


def entries() -> list[dict[str, Any]]:
    """Every remembered account, most recently used first."""
    rows = [row for row in _read()["accounts"] if str(row.get("name") or "").strip()]
    rows.sort(key=lambda row: str(row.get("at") or ""), reverse=True)
    return rows


def names() -> list[str]:
    return [str(row["name"]) for row in entries()]


def remember(name: str) -> None:
    """Move ``name`` to the top of the list (case-insensitive), keeping the newest 30."""
    handle = str(name or "").strip().lstrip("@")
    if not handle:
        return
    with _LOCK:
        data = _read()
        rows = [
            row
            for row in data["accounts"]
            if str(row.get("name") or "").lower() != handle.lower()
        ]
        rows.insert(
            0,
            {"name": handle, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
        )
        data["accounts"] = rows[:MAX_ACCOUNTS]
        data["version"] = VERSION
        _write(data)


def forget(name: str) -> None:
    handle = str(name or "").strip().lstrip("@").lower()
    with _LOCK:
        data = _read()
        data["accounts"] = [
            row for row in data["accounts"] if str(row.get("name") or "").lower() != handle
        ]
        _write(data)


def clear() -> None:
    with _LOCK:
        _write({"version": VERSION, "accounts": []})


def last_used(name: str) -> str:
    """The stored timestamp for one account, or an empty string."""
    handle = str(name or "").strip().lstrip("@").lower()
    for row in entries():
        if str(row.get("name") or "").lower() == handle:
            return str(row.get("at") or "")
    return ""
