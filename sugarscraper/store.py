"""Persist the ordered reel list in JSON, CSV and plain text."""

from __future__ import annotations

import csv
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import browser
from .collect import Reel

LINKS_JSON = "links.json"
LINKS_CSV = "links.csv"
LINKS_TXT = "links.txt"


def save(reels: list[Reel], username: str, *, merge: bool = False) -> list[Path]:
    browser.ensure_dirs()
    data_dir = browser.DATA_DIR

    records = [reel.to_dict() for reel in reels]
    if merge:
        records = _merge_with_existing(records, username)
    else:
        records.sort(key=_sort_key)

    payload = {
        "username": username,
        "scraped_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(records),
        "reels": records,
    }

    json_path = data_dir / LINKS_JSON
    _atomic_write(json_path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

    txt_path = data_dir / LINKS_TXT
    _atomic_write(
        txt_path,
        "\n".join(record.get("url", "") for record in records) + ("\n" if records else ""),
    )

    csv_path = data_dir / LINKS_CSV
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["index", "posted_at", "estimated", "shortcode", "url"])
    for index, record in enumerate(records, start=1):
        writer.writerow(
            [
                index,
                record.get("posted_at") or "",
                "yes" if record.get("estimated") else "no",
                record.get("shortcode", ""),
                record.get("url", ""),
            ]
        )
    _atomic_write(csv_path, buffer.getvalue())

    return [json_path, csv_path, txt_path]


def _merge_with_existing(
    records: list[dict[str, Any]],
    username: str,
) -> list[dict[str, Any]]:
    existing = load()
    if not existing or existing.get("username") != username:
        return records

    by_code: dict[str, dict[str, Any]] = {}
    for record in existing.get("reels", []):
        code = record.get("shortcode")
        if isinstance(code, str) and code:
            by_code[code] = record
    for record in records:
        code = record.get("shortcode")
        if not isinstance(code, str) or not code:
            continue
        previous = by_code.get(code)
        if previous and not record.get("thumbnail_url"):
            thumb = previous.get("thumbnail_url")
            if thumb:
                record["thumbnail_url"] = thumb
        by_code[code] = record

    merged = list(by_code.values())
    merged.sort(key=_sort_key)
    return merged


def _sort_key(record: dict[str, Any]) -> tuple[int, int]:
    ts = record.get("taken_at")
    return (0, -ts) if isinstance(ts, int) else (1, 0)


def load() -> dict[str, Any] | None:
    path = browser.DATA_DIR / LINKS_JSON
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    seed = _seed_path()
    if seed.exists():
        return json.loads(seed.read_text(encoding="utf-8"))
    return None


def shortcodes(payload: dict[str, Any] | None) -> set[str]:
    if not payload:
        return set()
    return {
        record["shortcode"]
        for record in payload.get("reels", [])
        if isinstance(record.get("shortcode"), str)
    }


def _seed_path() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "seed" / LINKS_JSON


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def format_table(reels: list[dict[str, Any]], limit: int | None = None) -> str:
    rows = reels if limit is None else reels[:limit]
    if not rows:
        return "(no reels)"

    width = max(len(str(len(reels))), 1)
    lines = [f"{'#'.rjust(width)}  {'posted (UTC)'.ljust(17)}  url"]
    for index, reel in enumerate(rows, start=1):
        posted = reel.get("posted_at")
        if posted:
            posted = posted.replace("T", " ").replace("Z", "")[:16]
            if reel.get("estimated"):
                posted = f"~{posted}"
        else:
            posted = "unknown"
        lines.append(f"{str(index).rjust(width)}  {posted.ljust(17)}  {reel.get('url', '')}")
    return "\n".join(lines)
