from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from .collect_sample_ads_utils import load_first_urls


ARTIFACTS_ROOT = Path("artifacts/sample_ads")


def make_run_dir() -> Path:
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = ARTIFACTS_ROOT / run_id
    (run_dir / "raw").mkdir(parents=True, exist_ok=True)
    return run_dir


def fetch_html(url: str) -> str:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            viewport={"width": 1280, "height": 800},
            locale="ru-RU",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )

        page = ctx.new_page()

        # 🔥 Блокировка тяжёлых ресурсов
        page.route(
            "**/*",
            lambda route: route.abort()
            if route.request.resource_type in ["image", "media", "font"]
            else route.continue_(),
        )

        try:
            # Первая быстрая попытка
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            html = page.content()

            # Если страница подозрительно короткая — догружаем
            if len(html) < 5000:
                page.goto(url, wait_until="networkidle", timeout=120000)
                html = page.content()

            return html

        finally:
            ctx.close()
            browser.close()


def save_html(run_dir: Path, idx: int, html: str) -> Path:
    file_path = run_dir / "raw" / f"{idx:02d}.html"
    file_path.write_text(html, encoding="utf-8")
    return file_path


def append_jsonl(run_dir: Path, record: dict[str, Any]) -> None:
    out_file = run_dir / "ads.jsonl"
    with out_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_run_log(run_dir: Path, summary: dict[str, Any]) -> None:
    log_file = run_dir / "run_log.json"
    log_file.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def main() -> None:
    urls = load_first_urls(n=3)
    run_dir = make_run_dir()

    print(f"[run] saving into: {run_dir}")
    print(f"[run] urls count: {len(urls)}")

    success = 0
    failed = 0

    for i, url in enumerate(urls, start=1):
        print(f"[{i}/{len(urls)}] {url}")

        try:
            html = fetch_html(url)
            save_html(run_dir, i, html)

            append_jsonl(
                run_dir,
                {
                    "url": url,
                    "html_length": len(html),
                    "fetched_at": datetime.utcnow().isoformat(),
                },
            )

            success += 1
            print("   ✓ saved")

        except Exception as e:
            failed += 1
            print(f"   ✗ error: {e}")

    summary = {
        "total": len(urls),
        "success": success,
        "failed": failed,
        "run_dir": str(run_dir),
        "timestamp_utc": datetime.utcnow().isoformat(),
    }

    write_run_log(run_dir, summary)

    print("\n=== DONE ===")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()