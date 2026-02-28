from playwright.sync_api import sync_playwright

url = "https://somon.tj/nedvizhimost/prodazha-ofisov-i-pomeshhenij/"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    html = page.content()
    print("len(html) =", len(html))
    print(html[:500])
    browser.close()