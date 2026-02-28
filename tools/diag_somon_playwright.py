from __future__ import annotations

import re
from pathlib import Path
from datetime import datetime

from playwright.sync_api import sync_playwright


URL = "https://somon.tj/nedvizhimost/prodazha-ofisov-i-pomeschenij/"
BASE = "https://somon.tj"


def _run_dir() -> Path:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    p = Path("tools") / "_diag_somon" / ts
    p.mkdir(parents=True, exist_ok=True)
    return p


def _norm_url(href: str) -> str | None:
    href = href.strip()
    if not href:
        return None
    if href.startswith("/"):
        href = BASE + href
    if not href.startswith("http"):
        return None
    # чистим хвосты
    href = href.split("#")[0].split("?")[0]
    if "somon.tj" not in href:
        return None
    return href


def main() -> None:
    out = _run_dir()

    api_hits: list[str] = []
    json_samples: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,  # если часто 404 — попробуем headless=False
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )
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

        def on_response(resp):
            try:
                rtype = resp.request.resource_type
                if rtype in ("xhr", "fetch") and "somon.tj" in resp.url:
                    api_hits.append(f"{resp.status} {resp.url}")
                    ctype = (resp.headers.get("content-type") or "").lower()
                    if "application/json" in ctype and len(json_samples) < 3:
                        txt = resp.text()
                        json_samples.append(txt[:2000])
            except Exception:
                # никаких “resp” в ошибке не сериализуем — просто молча пропускаем
                pass

        page.on("response", on_response)

        try:
            page.goto(URL, wait_until="domcontentloaded", timeout=45000)

            # ждём, чтобы DOM успел наполниться
            try:
                page.wait_for_selector("a[href*='/adv/']", timeout=15000)
            except Exception:
                pass

            # лёгкий скролл (без фанатизма)
            for _ in range(6):
                page.mouse.wheel(0, 2500)
                page.wait_for_timeout(700)

            # берём ссылки ТОЛЬКО /adv/ (не весь a[href])
            hrefs = page.eval_on_selector_all(
                "a[href*='/adv/']",
                "els => els.map(e => e.getAttribute('href')).filter(Boolean)"
            )

            html = page.content()

        finally:
            # корректно закрываем: сперва page/ctx, потом browser
            try:
                page.close()
            except Exception:
                pass
            try:
                ctx.close()
            except Exception:
                pass
            browser.close()

    # сохраняем артефакты
    (out / "debug_somon_list.html").write_text(html, encoding="utf-8")
    (out / "debug_xhr.txt").write_text("\n".join(api_hits), encoding="utf-8")

    # нормализуем и сохраняем /adv
    norm = set()
    for h in hrefs:
        u = _norm_url(h)
        if u:
            norm.add(u)

    adv = sorted([u for u in norm if "/adv/" in u])
    (out / "adv_links.txt").write_text("\n".join(adv), encoding="utf-8")

    # regex fallback (на всякий)
    found_regex = sorted(set(re.findall(r"https?://somon\.tj/adv/\d+[^\"'\s<>]*", html)))

    print(f"Saved artifacts to: {out}")
    print("HTML length:", len(html))
    print("XHR/FETCH hits:", len(api_hits))
    print("DOM /adv links:", len(adv))
    print("REGEX /adv:", len(found_regex))
    print("\nFirst DOM /adv (up to 25):")
    for u in adv[:25]:
        print(" ", u)


if __name__ == "__main__":
    main()