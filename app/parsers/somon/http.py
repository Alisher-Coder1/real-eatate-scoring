from __future__ import annotations

import time
from typing import Optional

from playwright.sync_api import sync_playwright, Browser, Page, Playwright

from app.parsers.somon.constants import REQUEST_DELAY, TIMEOUT, HEADERS


class PlaywrightClient:
    """
    Playwright клиент для загрузки страниц как браузер.
    - лениво стартует при первом get()
    - держит одну страницу (Page) на весь ран
    - rate-limit (REQUEST_DELAY)
    """

    def __init__(self, delay: float = REQUEST_DELAY, timeout: float = TIMEOUT) -> None:
        self.delay = delay
        self.timeout = timeout

        self._last_request_time = 0.0

        self._pw: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._page: Optional[Page] = None

    def _wait(self) -> None:
        elapsed = time.time() - self._last_request_time
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self._last_request_time = time.time()

    def start(self) -> None:
        """Запустить браузер и открыть страницу (если ещё не запущено)."""
        if self._page is not None:
            return

        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True)

        context = self._browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent=HEADERS.get(
                "User-Agent",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            ),
        )

        # Проставим заголовки как у обычного браузера (часто помогает).
        extra_headers = dict(HEADERS)
        # В Playwright нельзя задавать Connection: keep-alive/close — убираем.
        extra_headers.pop("Connection", None)
        context.set_extra_http_headers(extra_headers)

        self._page = context.new_page()
        self._page.set_default_timeout(int(self.timeout * 1000))

    def close(self) -> None:
        """Корректно закрыть браузер и playwright."""
        try:
            if self._browser is not None:
                self._browser.close()
        finally:
            self._browser = None
            self._page = None
            if self._pw is not None:
                self._pw.stop()
            self._pw = None

    def get(self, url: str) -> str:
        """Вернуть HTML страницы."""
        self.start()
        assert self._page is not None

        self._wait()
        self._page.goto(url, wait_until="domcontentloaded")
        # Если сайт подгружает контент JS-ом — небольшая пауза помогает
        self._page.wait_for_timeout(500)

        return self._page.content()