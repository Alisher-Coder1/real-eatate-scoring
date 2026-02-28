from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.parsers.somon import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest somon.tj commercial real estate listings",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m app.scripts.somon_ingest --pages 3 --limit-per-page 20 --dry-run
  python -m app.scripts.somon_ingest --pages 3 --limit-per-page 20
  python -m app.scripts.somon_ingest --pages 1 --limit-per-page 5 --force-update
        """,
    )
    parser.add_argument("--pages", type=int, default=1, help="Number of pages to process (default: 1)")
    parser.add_argument(
        "--limit-per-page", type=int, default=20, help="Max listings per page (default: 20)"
    )
    parser.add_argument("--dry-run", action="store_true", help="Do not write to DB, show stats only")
    parser.add_argument(
        "--force-update", action="store_true", help="Update existing records (default: skip)"
    )
    parser.add_argument("--start-page", type=int, default=1, help="Start page number (default: 1)")

    args = parser.parse_args()

    stats = run_pipeline(
        pages=args.pages,
        limit_per_page=args.limit_per_page,
        dry_run=args.dry_run,
        force_update=args.force_update,
        start_page=args.start_page,
    )

    # Exit 0 if success, 1 if errors
    sys.exit(0 if stats["errors"] == 0 else 1)


if __name__ == "__main__":
    main()
