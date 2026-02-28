from __future__ import annotations

from datetime import datetime
from typing import Any, Dict


UPDATE_ALLOWLIST = {
    "title",
    "price",
    "currency",
    "square_meters",
    "description",
    "district",
    "image_urls",
    "raw_data",
    "listing_date",
    "listing_url",
    "property_type",
    "city",
}


def to_listing_fields(parsed: Dict[str, Any]) -> Dict[str, Any]:
    """Преобразовать распарсенные данные в поля модели Listing."""
    if not parsed:
        raise ValueError("Parsed data is None")

    external_id = parsed.get("external_id")
    if not external_id:
        raise ValueError("external_id is required")

    fields: Dict[str, Any] = {
        "external_id": external_id,
        "source": parsed.get("source", "somon.tj"),
        "title": parsed.get("title"),
        "description": parsed.get("description"),
        "price": parsed.get("price"),
        "currency": parsed.get("currency") or "TJS",
        "square_meters": parsed.get("square_meters"),
        "city": parsed.get("city"),
        "district": parsed.get("district"),
        "property_type": parsed.get("property_type"),
        "listing_url": parsed.get("listing_url"),
        "image_urls": parsed.get("image_urls") or [],
        "listing_date": parsed.get("listing_date"),
        "raw_data": parsed.get("raw_data", {}),
        "updated_at": datetime.utcnow(),
    }

    for key in ["title", "description", "city", "district", "property_type"]:
        if fields.get(key) == "":
            fields[key] = None

    return fields


def get_update_fields(new_fields: Dict[str, Any]) -> Dict[str, Any]:
    """Получить только разрешенные для обновления поля."""
    return {key: value for key, value in new_fields.items() if key in UPDATE_ALLOWLIST}
