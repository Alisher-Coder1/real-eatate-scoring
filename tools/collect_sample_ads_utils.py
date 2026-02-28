from __future__ import annotations

from pathlib import Path
import re

DIAG_DIR = Path("tools/_diag_somon")
URL_RE = re.compile(r"^https?://", re.I)


def find_latest_adv_links_file() -> Path:
    if not DIAG_DIR.exists():
        raise FileNotFoundError(f"Missing folder: {DIAG_DIR}")

    files = list(DIAG_DIR.rglob("adv_links.txt"))
    if not files:
        raise FileNotFoundError("adv_links.txt not found anywhere under tools/_diag_somon")

    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0]


def normalize_url(url: str) -> str:
    return url.replace("pomeshenij", "pomeschenij").strip()


def load_first_urls(n: int = 3) -> list[str]:
    adv_file = find_latest_adv_links_file()

    urls: list[str] = []
    with adv_file.open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if not URL_RE.match(s):
                continue
            urls.append(normalize_url(s))
            if len(urls) >= n:
                break

    if not urls:
        raise ValueError(f"No valid http(s) urls found in {adv_file}")

    print(f"[ok] using links file: {adv_file}")
    return urls