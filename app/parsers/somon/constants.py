from __future__ import annotations

BASE_URL = "https://somon.tj"
CATEGORY_URL = "https://somon.tj/nedvizhimost/prodazha-ofisov-i-pomeshhenij/"

REQUEST_DELAY = 1.0
MAX_RETRIES = 3
TIMEOUT = 30.0

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
}
