from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from app.parsers.somon.detail_page import parse_listing
from app.parsers.somon.http import PlaywrightClient
from app.parsers.somon.list_pages import get_listing_urls
from app.parsers.somon.mappers import get_update_fields, to_listing_fields


def run_pipeline(
    pages: int = 1,
    limit_per_page: int = 20,
    dry_run: bool = False,
    force_update: bool = False,
    start_page: int = 1,
) -> Dict[str, Any]:
    """Запустить pipeline парсинга и сохранения."""
    stats = {
        "pages_processed": 0,
        "urls_found": 0,
        "parsed_success": 0,
        "parsed_failed": 0,
        "created": 0,
        "updated": 0,
        "skipped": 0,
        "errors": 0,
    }

    client = PlaywrightClient()
    db = _get_db_session() if not dry_run else None

    if not dry_run and db is None:
        print("⚠ DB connection failed, switching to dry-run")
        dry_run = True

    print(f"{'='*70}")
    print("🚀 somon.tj parser (commercial real estate)")
    print(f"   Pages: {start_page}-{start_page + pages - 1}")
    print(f"   Limit/page: {limit_per_page}")
    print(f"   Mode: {'DRY-RUN' if dry_run else 'WRITE'}")
    print(f"   Force update: {force_update}")
    print(f"{'='*70}\n")

    try:
        for page_num in range(start_page, start_page + pages):
            print(f"📄 Page {page_num}/{start_page + pages - 1}")
            print(f"{'-'*50}")

            try:
                urls = get_listing_urls(client, page_num, limit_per_page)
                stats["pages_processed"] += 1
                stats["urls_found"] += len(urls)

                print(f"   Found {len(urls)} listings\n")

                for idx, url in enumerate(urls, 1):
                    print(f"   [{idx:2d}/{len(urls):2d}] {url[:65]}...")

                    try:
                        html = client.get(url)
                        parsed = parse_listing(html, url)
                        if not parsed:
                            stats["parsed_failed"] += 1
                            print("         ⚠ Parse failed")
                            continue

                        if not parsed.get("external_id"):
                            stats["parsed_failed"] += 1
                            print("         ⚠ No external_id")
                            continue

                        stats["parsed_success"] += 1
                        _log_parsed(parsed)

                        if dry_run:
                            print("         ⏸ [DRY-RUN]")
                            continue

                        action = _save_to_db(db, parsed, force_update)

                        if action == "created":
                            stats["created"] += 1
                            print("         ✓ [CREATED]")
                        elif action == "updated":
                            stats["updated"] += 1
                            print("         ↻ [UPDATED]")
                        else:
                            stats["skipped"] += 1
                            print("         ⏭ [SKIPPED]")

                    except Exception as e:
                        stats["parsed_failed"] += 1
                        stats["errors"] += 1
                        print(f"         ✗ Error: {str(e)[:55]}")
                        continue

                print()

            except Exception as e:
                stats["errors"] += 1
                print(f"   ✗ Page error: {e}")
                continue

        _print_stats(stats, dry_run)
        return stats

    finally:
        if db:
            db.close()
            print("\n🔌 DB connection closed")

        try:
            client.close()
        except Exception:
            pass


def _get_db_session() -> Optional[Any]:
    """Получить сессию БД."""
    try:
        from app.db.session import SessionLocal

        return SessionLocal()
    except Exception as e:
        print(f"   ⚠ DB error: {e}")
        return None


def _save_to_db(db: Any, parsed: Dict[str, Any], force_update: bool) -> str:
    """Сохранить в БД. Ключ: (source, external_id)."""
    from app.db.models.listing import Listing

    existing = (
        db.query(Listing)
        .filter(Listing.external_id == parsed["external_id"], Listing.source == parsed["source"])
        .first()
    )

    fields = to_listing_fields(parsed)

    if existing:
        if not force_update:
            return "skipped"

        update_data = get_update_fields(fields)
        for key, value in update_data.items():
            setattr(existing, key, value)
        existing.updated_at = datetime.utcnow()

        db.commit()
        return "updated"

    listing = Listing(**fields)
    db.add(listing)
    db.commit()
    return "created"


def _log_parsed(parsed: Dict[str, Any]) -> None:
    """Логирование распарсенных данных."""
    title = (parsed.get("title") or "No title")[:48]
    price = parsed.get("price")
    currency = parsed.get("currency", "TJS")
    sqm = parsed.get("square_meters")

    price_str = f"{price:,.0f} {currency}" if price else "No price"
    sqm_str = f", {sqm}m²" if sqm else ""

    print(f"         📌 {title}...")
    print(f"         💰 {price_str}{sqm_str}")


def _print_stats(stats: Dict[str, Any], dry_run: bool) -> None:
    """Вывести статистику."""
    print(f"{'='*70}")
    print("📊 STATS:")
    print(f"   Pages processed: {stats['pages_processed']}")
    print(f"   URLs found:      {stats['urls_found']}")
    print(f"   Parsed OK:       {stats['parsed_success']}")
    print(f"   Parse failed:    {stats['parsed_failed']}")

    if not dry_run:
        print(f"   Created:         {stats['created']}")
        print(f"   Updated:         {stats['updated']}")
        print(f"   Skipped:         {stats['skipped']}")

    if stats["errors"] > 0:
        print(f"   ⚠ Errors:        {stats['errors']}")

    success_rate = 0.0
    if stats["urls_found"] > 0:
        success_rate = (stats["parsed_success"] / stats["urls_found"]) * 100

    print(f"   Success rate:    {success_rate:.1f}%")
    print(f"{'='*70}")
