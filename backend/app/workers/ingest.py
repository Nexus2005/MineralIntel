"""Command-line entrypoint for ingestion.

Examples
--------
Dry run against the real API, writing nothing (use this first):

    python -m app.workers.ingest --source lens --query "lithium ion battery recycling" --limit 5 --dry-run

Real ingestion into the configured database:

    python -m app.workers.ingest --source openalex --query "lithium extraction" --country IN --limit 50

``--source`` accepts every key registered in ``app.services.ingestion.registry``
(openalex, semantic_scholar, lens, arxiv, cordis, data_gov_in, kaggle). A source whose
credentials are missing is refused with the exact environment variable named.

The dry run is deliberately the documented first step: it verifies quota, filters and
field mapping without touching the database.
"""

from __future__ import annotations

import argparse
import json
import sys

from app.core.config import settings
from app.core.db import SessionLocal
from app.services.ingestion.jobs import ActiveJobConflict
from app.services.ingestion.registry import (
    SOURCE_KEYS,
    SourceNotConfigured,
    build_connector,
    get_spec,
)
from app.services.ingestion.runner import IngestionRunner


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.workers.ingest",
        description="Ingest records from a verified evidence source into MineralIntel.",
    )
    parser.add_argument(
        "--source",
        default="openalex",
        choices=list(SOURCE_KEYS),
        help=f"Evidence source to run. One of: {', '.join(SOURCE_KEYS)}",
    )
    parser.add_argument(
        "--query",
        default="",
        help='Full-text query over title/abstract, e.g. "lithium extraction"',
    )
    parser.add_argument(
        "--country",
        default=None,
        help="ISO country code where the source supports it "
        "(OpenAlex: author institutions; Lens: patent jurisdiction; EPO OPS: "
        "publication-number prefix, e.g. EP), e.g. IN",
    )
    parser.add_argument(
        "--from-date", default=None, help="Earliest publication date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--to-date", default=None, help="Latest publication date (YYYY-MM-DD)"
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
    spec = get_spec(args.source)

    try:
        connector = build_connector(
            args.source,
            query=args.query,
            country=args.country,
            from_date=args.from_date,
            to_date=args.to_date,
        )
    except SourceNotConfigured as exc:
        # A missing credential is a configuration problem, not a runtime
        # failure: name the variable and exit cleanly.
        print(f"error: {exc.detail}", file=sys.stderr)
        return 2

    # Mirrors the API's scope guard: arXiv refuses an unbounded fetch.
    if spec.key == "arxiv" and not args.query and not settings.arxiv_categories:
        connector.close()
        print(
            "error: arXiv needs a query or ARXIV_CATEGORIES; refusing an unbounded fetch.",
            file=sys.stderr,
        )
        return 2

    if spec.key == "openalex" and not settings.openalex_api_key:
        print(
            "WARNING: OPENALEX_API_KEY is not set. Anonymous quota is only $0.01/day "
            "(about 100 filtered requests), so --limit should stay small.",
            file=sys.stderr,
        )

    page_size = min(args.page_size, 100)
    print(f"source : {connector.name} ({spec.key})")
    print(f"query  : {args.query or '(source default scope)'}")
    if args.country:
        print(f"country: {args.country}")
    print(f"limit  : {args.limit}")

    if args.dry_run:
        page = connector.fetch_page(cursor=None, limit=min(args.limit, page_size))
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
            print(f"  identifier : {mapped.values.get('doi') or mapped.values.get('patent_number') or '-'}")
            print(f"  abstract   : {abstract_state}")
            print(f"  notes      : {'; '.join(mapped.notes) or 'none'}")
        connector.close()
        return 0

    session = SessionLocal()
    try:
        runner = IngestionRunner(
            session,
            connector,
            page_size=page_size,
            max_pages=max(1, (args.limit + page_size - 1) // page_size),
            max_records=args.limit,
        )
        try:
            result = runner.run(
                idempotency_key=f"{spec.key}:{args.query or 'default'}:{args.country or ''}:{args.limit}",
                config=connector.describe_config(cli_limit=args.limit, cli_pages=args.limit // page_size + 1),
            )
        except ActiveJobConflict as exc:
            # A genuinely concurrent identical run. Reported as a plain message:
            # this is a scheduling fact, not a crash, and echoing a constraint
            # violation here would hide the run that is actually in the way.
            print(f"refused: {exc}", file=sys.stderr)
            return 3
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