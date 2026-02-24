"""Bootstrap a local UIUC airfoil SQLite library."""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from airfoilkit.resolver import normalize_key

DEFAULT_URLS = [
    "https://m-selig.ae.illinois.edu/ads/archives/coord_seligFmt.zip",
    "https://m-selig.web.engr.illinois.edu/ads/archives/coord_seligFmt.zip",
]


def download_zip(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url) as response, destination.open("wb") as handle:
        shutil.copyfileobj(response, handle)


def download_zip_with_fallback(urls: Iterable[str], destination: Path) -> None:
    last_error: Exception | None = None
    for url in urls:
        try:
            print(f"[bootstrap] Trying {url}")
            download_zip(url, destination)
            return
        except (urllib.error.HTTPError, urllib.error.URLError) as exc:
            last_error = exc
            if destination.exists():
                destination.unlink()
    if last_error:
        raise last_error


def decode_text(data: bytes) -> str:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    if not text.endswith("\n"):
        text += "\n"
    return text


def extract_name(text: str, filename: str) -> str:
    for line in text.splitlines():
        cleaned = line.strip()
        if cleaned:
            return cleaned
    return Path(filename).stem


def iter_dat_files(zip_path: Path) -> Iterable[tuple[str, str]]:
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.namelist():
            if not member.lower().endswith(".dat"):
                continue
            data = archive.read(member)
            text = decode_text(data)
            yield member, text


def main() -> int:
    parser = argparse.ArgumentParser(description="Download UIUC Selig airfoils and build SQLite index.")
    parser.add_argument(
        "--url",
        default=None,
        help="Dataset URL (optional, overrides defaults)",
    )
    parser.add_argument("--zip", dest="zip_path", default=None, help="Use an existing zip instead of downloading")
    parser.add_argument(
        "--out",
        dest="db_path",
        default=None,
        help="Output SQLite path (default: backend/data/airfoils.sqlite)",
    )

    args = parser.parse_args()

    data_dir = REPO_ROOT / "backend" / "data"
    db_path = Path(args.db_path) if args.db_path else data_dir / "airfoils.sqlite"
    zip_path = Path(args.zip_path) if args.zip_path else data_dir / "uiuc_selig.zip"

    if not args.zip_path:
        if args.url:
            urls = [args.url]
        else:
            urls = list(DEFAULT_URLS)
        print("[bootstrap] Downloading UIUC airfoil archive...")
        download_zip_with_fallback(urls, zip_path)
        print(f"[bootstrap] Saved to {zip_path}")
    elif not zip_path.exists():
        print(f"[bootstrap] Zip not found: {zip_path}")
        return 1

    db_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS airfoils (key TEXT PRIMARY KEY, name TEXT, dat_text TEXT, source TEXT)"
        )
        inserted = 0
        for filename, dat_text in iter_dat_files(zip_path):
            name = extract_name(dat_text, filename)
            key = normalize_key(name)
            if not key:
                continue
            conn.execute(
                "INSERT OR REPLACE INTO airfoils (key, name, dat_text, source) VALUES (?, ?, ?, ?)",
                (key, name, dat_text, "uiuc"),
            )
            inserted += 1
        conn.commit()

    print(f"[bootstrap] Indexed {inserted} airfoils into {db_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
