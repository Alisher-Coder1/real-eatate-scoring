from __future__ import annotations

import re
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "https://somon.tj/nedvizhimost/prodazha-ofisov-i-pomeshenij/"


def main() -> None:
    api_hits: list[str] = []
    api_json_samples: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            viewport={"width": 1280, "height": 800},
            locale="ru-RU",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = ctx.new_page()

        def on_response(resp):
            try:
                rtype = resp.request.resource_type
                if rtype in ("xhr", "fetch"):
                    api_hits.append(f"{resp.status} {resp.url}")
                    ctype = (resp.headers.get("content-type") or "").lower()
                    if "application/json" in ctype and len(api_json_samples) < 3:
                        txt = resp.text()
                        api_json_samples.append(txt[:2000])
            except Exception:
                pass

        page.on("response", on_response)

        page.goto(URL, wait_until="domcontentloaded")

        # initial JS render
        page.wait_for_timeout(1500)

        # скроллим — часто карточки догружаются
        for _ in range(8):
            page.mouse.wheel(0, 4000)
            page.wait_for_timeout(1200)

        # теперь пробуем дождаться появления хотя бы одной ссылки на /adv/
        try:
            page.wait_for_selector("a[href*='/adv/']", timeout=5000)
        except Exception:
            print("No /adv/ links appeared")

        # 1) вытаскиваем ссылки прямо из DOM (надежнее, чем regex по html)
        links = page.eval_on_selector_all(
            "a[href]",
            "els => els.map(e => e.getAttribute('href')).filter(Boolean)",
        )

        # 2) сохраним DOM html
        html = page.content()
        browser.close()

    Path("debug_somon_list.html").write_text(html, encoding="utf-8")
    print("Saved: debug_somon_list.html")
    print("HTML length:", len(html))

    # нормализуем ссылки
    norm: set[str] = set()
    for href in links:
        if href.startswith("/"):
            href = "https://somon.tj" + href
        if href.startswith("http"):
            href = href.split("#")[0].split("?")[0]
            if "somon.tj" in href:
                norm.add(href)

    adv = sorted([u for u in norm if "/adv/" in u])
    print("DOM links total:", len(norm))
    print("DOM /adv links:", len(adv))
    for u in adv[:30]:
        print(" ", u)

    print("\n=== XHR/FETCH hits (first 50) ===")
    for line in api_hits[:50]:
        print(line)

    if api_json_samples:
        print("\n=== JSON samples (truncated) ===")
        for i, sample in enumerate(api_json_samples, 1):
            print(f"\n--- JSON #{i} ---\n{sample}")

    # дополнительный regex на всякий случай
    found_regex = sorted(set(re.findall(r"https?://somon\.tj/adv/\d+[^\"'\s<>]*", html)))
    print("\nREGEX /adv:", len(found_regex))
    for u in found_regex[:30]:
        print(" ", u)


if __name__ == "__main__":
    main()
    