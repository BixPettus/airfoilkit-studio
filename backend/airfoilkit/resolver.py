"""Resolver utilities for local airfoil libraries."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Optional, Tuple

NACA4_RE = re.compile(r"^\s*(?:naca\s*)?(\d{4})\s*$", re.IGNORECASE)


def parse_naca4_query(query: str) -> Optional[str]:
    if not query:
        return None
    match = NACA4_RE.match(query.strip())
    if not match:
        return None
    return match.group(1)


def normalize_key(value: str) -> str:
    if value is None:
        return ""
    return re.sub(r"[\s_-]+", "", value.strip().lower())


def lookup_airfoil(db_path: Path, key: str) -> Optional[Tuple[str, str, str]]:
    if not db_path.exists():
        raise FileNotFoundError(str(db_path))

    normalized = normalize_key(key)
    if not normalized:
        return None

    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute(
            "SELECT name, dat_text, source FROM airfoils WHERE key = ?",
            (normalized,),
        )
        row = cursor.fetchone()

    if not row:
        return None
    return row[0], row[1], row[2]
