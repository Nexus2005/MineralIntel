"""Command-line entrypoint for ingestion.

Examples
--------
Dry run against the real API, writing nothing (use this first):

    python -m app.workers.ingest --query "lithium extraction" --limit 5 --dry-run

Real ingestion into the configured database:

    python -m app.workers.ingest --query "lithium extraction" --country IN --limit 50

The dry run is deliberately the documented first step: it verifies quota, filters and
field mapping without touching the database.
"""

from __future__ import annotations

import argparse
import json
import sys

from app.core.config import settings
from app.core.db import SessionLocal
from app.services.ingestion.openalex import OpenAlexConnector
from app.services.ingestion.runner import IngestionRunner


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.workers.ingest",
        description="Ingest records from a verified evidence source into MineralIntel.",
    )
    parser.add_argument("--source", default="openalex", choices=["openalex"])
    parser.add_argument(
        "--query",
        required=True,
        help='Full-text query over title/abstract, e.g. "lithium extraction"',
    )
    parser.add_argument(
        "--country",
        default=None,
        help="ISO country code filter for author institutions, e.g. IN",
    )
    parser.add_argument(
        "--from-date", default=None, help="Earliest publication date (YYYY-MM-DD)"
    )
    parser.add_argument("--limit", type=int, default=50, help="Max records to ingest")
    parser.add_argument("--page-size", type=int, default=100, help="Records per request")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and map only; write nothing to the database",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    connector = OpenAlexConnector(
        query=args.query,
        api_key=settings.openalex_api_key,
        country_code=args.country,
        from_publication_date=args.from_date,
        contact_email=settings.contact_email,
    )

    if not settings.openalex_api_key:
        print(
            "WARNING: OPENALEX_API_KEY is not set. Anonymous quota is only $0.01/day "
            "(about 100 filtered requests), so --limit should stay small.",
            file=sys.stderr,
        )

    print(f"source : {connector.name}")
    print(f"filter : {connector.build_filter()}")
    print(f"limit  : {args.limit}")

    if args.dry_run:
        page = connector.fetch_page(cursor=None, limit=min(args.limit, args.page_size))
        print(f"matched upstream: {page.total_available}")
        print(f"fetched         : {len(page.records)} records (dry run, nothing written)")
        for record in page.records[:5]:
            mapped = connector.map_record(record)
            abstract_state = (
                f"{len(mapped.values['abstract'])} chars"
                if mapped.values["abstract"]
                else "none"
            )
            print("-" * 72)
            print(f"  id         : {mapped.source_record_id}")
            print(f"  title      : {mapped.values['title'][:88]}")
            print(f"  type       : {mapped.values['document_type']}")
            print(f"  date       : {mapped.values['publication_date']}")
            print(f"  doi        : {mapped.values['doi']}")
            print(f"  abstract   : {abstract_state}")
            print(f"  notes      : {'; '.join(mapped.notes) or 'none'}")
        connector.close()
        return 0

    session = SessionLocal()
    try:
        runner = IngestionRunner(
            session,
            connector,
            page_size=min(args.page_size, 100),
            max_pages=max(1, (args.limit + min(args.page_size, 100) - 1) // min(args.page_size, 100)),
        )
        result = runner.run(
            idempotency_key=f"openalex:{connector.build_filter()}:{args.limit}",
            config=connector.describe_config(cli_limit=args.limit),
        )
    finally:
        connector.close()
        session.close()

    print("-" * 72)
    print(result.summary)
    if result.errors:
        print("\nerrors (first 10):")
        for error in result.errors[:10]:
            print(json.dumps(error, default=str))
    # Non-zero exit on total failure so a scheduled job or CI run notices.
    return 0 if result.status in ("succeeded", "partial") else 1


if __name__ == "__main__":
    raise SystemExit(main())