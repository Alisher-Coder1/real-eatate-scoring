from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.parsers.somon.constants import BASE_URL


def parse_listing(html: str, url: str) -> Optional[Dict[str, Any]]:
    """Парсинг детальной страницы объявления."""
    try:
        soup = BeautifulSoup(html, "lxml")

        data: Dict[str, Any] = {
            "external_id": _extract_external_id(url),
            "source": "somon.tj",
            "listing_url": url,
            "title": _extract_title(soup),
            "description": _extract_description(soup),
            "price": None,
            "currency": "TJS",
            "square_meters": None,
            "city": None,
            "district": None,
            "property_type": "commercial",
            "image_urls": [],
            "listing_date": None,
            "raw_data": {},
        }

        price_text = _extract_price_text(soup)
        if price_text:
            data["price"], data["currency"] = _parse_price(price_text)

        location_text = _extract_location(soup)
        if location_text:
            data["city"], data["district"] = _parse_location(location_text)

        data["square_meters"] = _extract_square_meters(soup, data["title"], data["description"])
        data["image_urls"] = _extract_images(soup, BASE_URL)
        data["listing_date"] = _extract_date(soup)

        data["raw_data"] = {
            "parsed_at": datetime.utcnow().isoformat(),
            "url": url,
            "html_title": soup.title.string if soup.title else None,
            "price_text": price_text,
            "location_text": location_text,
            "page_text_sample": soup.get_text(separator=" ", strip=True)[:2000],
        }

        return data

    except Exception as e:
        print(f"    Parse error: {e}")
        return None


def _extract_external_id(url: str) -> Optional[str]:
    """Извлечь ID из URL."""
    patterns = [
        r"/(\d+)[-_][^/]*\.html$",
        r"/(\d+)\.html$",
        r"[?&]id=(\d+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)

    return None


def _extract_title(soup: BeautifulSoup) -> Optional[str]:
    """Извлечь заголовок."""
    selectors = [
        "h1",
        "h1.title",
        ".ad-title",
        ".item-title",
        '[data-testid="ad-title"]',
        ".offer-title",
        'h1[itemprop="name"]',
    ]

    for selector in selectors:
        elem = soup.select_one(selector)
        if elem:
            title = elem.get_text(strip=True)
            if title and len(title) > 5:
                return title

    meta = soup.find("meta", property="og:title")
    if meta:
        return meta.get("content")

    return None


def _extract_description(soup: BeautifulSoup) -> Optional[str]:
    """Извлечь описание."""
    selectors = [
        ".description",
        ".ad-description",
        '[data-testid="ad-description"]',
        ".item-description",
        ".offer-description",
        "#description",
        ".details-description",
        '[itemprop="description"]',
        ".text-description",
    ]

    for selector in selectors:
        elem = soup.select_one(selector)
        if elem:
            desc = elem.get_text(strip=True)
            if desc and len(desc) > 10:
                return desc

    return None


def _extract_price_text(soup: BeautifulSoup) -> Optional[str]:
    """Извлечь текст цены."""
    selectors = [
        ".price",
        ".ad-price",
        '[data-testid="ad-price"]',
        ".item-price",
        ".offer-price",
        ".cost",
        ".value-price",
        '[itemprop="price"]',
        ".price-value",
    ]

    for selector in selectors:
        elem = soup.select_one(selector)
        if elem:
            text = elem.get_text(strip=True)
            if text and any(c.isdigit() for c in text):
                return text

    return None


def _parse_price(price_text: str) -> tuple[Optional[float], str]:
    """Парсинг цены и валюты."""
    if not price_text:
        return None, "TJS"

    text = price_text.replace("\xa0", " ").replace("\u202f", " ")
    text = text.replace(" ", "").replace(",", ".")

    match = re.search(r"[\d\.]+", text)
    if not match:
        return None, "TJS"

    try:
        price = float(match.group())
    except ValueError:
        return None, "TJS"

    currency = "TJS"
    upper = text.upper()

    if any(x in upper for x in ["USD", "$", "ДОЛЛАР", "ДОЛ"]):
        currency = "USD"
    elif any(x in upper for x in ["EUR", "ЕВРО", "€"]):
        currency = "EUR"
    elif any(x in upper for x in ["РУБ", "RUB", "₽", "РУБЛ"]):
        currency = "RUB"

    return price, currency


def _extract_location(soup: BeautifulSoup) -> Optional[str]:
    """Извлечь локацию."""
    selectors = [
        ".location",
        ".ad-location",
        '[data-testid="ad-location"]',
        ".item-location",
        ".offer-location",
        ".address",
        '[itemprop="address"]',
        ".place",
    ]

    for selector in selectors:
        elem = soup.select_one(selector)
        if elem:
            text = elem.get_text(strip=True)
            if text:
                return text

    return None


def _parse_location(location_text: str) -> tuple[Optional[str], Optional[str]]:
    """Парсинг города и района."""
    if not location_text:
        return None, None

    parts = [p.strip() for p in location_text.split(",")]
    city = parts[0] if parts else None
    district = parts[1] if len(parts) > 1 else None

    return city, district


def _extract_square_meters(
    soup: BeautifulSoup,
    title: Optional[str],
    description: Optional[str],
) -> Optional[float]:
    """Извлечь площадь."""
    patterns = [
        r"(\d+(?:\.\d+)?)\s*(?:м²|м2|кв\.м|кв\.м\.|sq\.m|m2|м\^2)",
        r"(\d+(?:\.\d+)?)\s*(?:кв\.?\s*м|квадратных?\s*метров?)",
        r"площад[ьью]\s*(?:составляет?|:)?\s*(\d+(?:\.\d+)?)",
        r"(\d+(?:\.\d+)?)\s*(?:м|метров?)\s*(?:в\s*)?(?:квадрате|²)",
    ]

    sources = [
        str(tag) for tag in soup.find_all(string=re.compile(r"площадь|метр|м²|кв\.м", re.I))
    ]
    if title:
        sources.append(title)
    if description:
        sources.append(description)

    for text in sources:
        for pattern in patterns:
            match = re.search(pattern, text, re.I)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    continue

    return None


def _extract_images(soup: BeautifulSoup, base_url: str) -> List[str]:
    """Извлечь URL изображений."""
    image_urls: List[str] = []
    seen = set()

    selectors = [
        ".gallery img",
        ".ad-images img",
        ".item-images img",
        '[data-testid="ad-image"]',
        ".offer-photos img",
        ".photo-gallery img",
        ".swiper-slide img",
        '[itemprop="image"]',
    ]

    for selector in selectors:
        for img in soup.select(selector):
            src = img.get("data-src") or img.get("src")
            if not src:
                continue

            full_url = urljoin(base_url, src)

            if any(x in full_url.lower() for x in ["icon", "logo", "placeholder", "blank"]):
                continue

            if full_url not in seen:
                seen.add(full_url)
                image_urls.append(full_url)

    return image_urls


def _extract_date(soup: BeautifulSoup) -> Optional[datetime]:
    """Извлечь дату публикации."""
    selectors = [
        ".date",
        ".ad-date",
        '[data-testid="ad-date"]',
        ".item-date",
        ".offer-date",
        ".published-date",
        "time",
        '[itemprop="datePosted"]',
    ]

    for selector in selectors:
        elem = soup.select_one(selector)
        if elem:
            datetime_str = elem.get("datetime")
            if datetime_str:
                parsed = _parse_date(datetime_str)
                if parsed:
                    return parsed

            text = elem.get_text(strip=True)
            parsed = _parse_date(text)
            if parsed:
                return parsed

    return None


def _parse_date(date_text: str) -> Optional[datetime]:
    """Парсинг даты."""
    if not date_text:
        return None

    text = date_text.strip().lower()

    if "сегодня" in text:
        return datetime.now()
    if "вчера" in text:
        from datetime import timedelta

        return datetime.now() - timedelta(days=1)

    formats = [
        "%Y-%m-%d",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%d.%m.%Y",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d %B %Y",
        "%d %b %Y",
        "%H:%M %d.%m.%Y",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue

    return None
