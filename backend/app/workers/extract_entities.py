"""Command-line entrypoint for entity extraction (Phase 5).

Examples
--------

Seed the dictionary, then extract over everything pending:

    python -m app.workers.extract_entities --seed-minerals --all

Extraction only, capped:

    python -m app.workers.extract_entities --limit 50

Re-extract one document by id:

    python -m app.workers.extract_entities --document <uuid>

The run is idempotent: re-running never duplicates links, and already-processed
documents are skipped so a future, richer dictionary can be applied by deleting
the derived rows or by targeting documents explicitly with ``--document``.
"""

from __future__ import annotations

import argparse
import sys
from uuid import UUID

from app.core.db import SessionLocal
from app.repositories import entities as entities_repo

# Starter gazetteer: canonical names with common aliases. Deliberately small
# and curated — these are the subjects of the corpus being ingested. Anything
# not on this list simply produces no matches until it is added.
SEED_MINERALS: list[tuple[str, str, list[str]]] = [
    ("lithium", ["Li", "lithium carbonate", "spodumene"]),
    ("cobalt", ["Co", "cobalt oxide", "lateritic cobalt"]),
    ("nickel", ["Ni", "lateritic nickel", "nickel sulfate"]),
    ("manganese", ["Mn", "electrolytic manganese dioxide"]),
    ("graphite", ["natural graphite", "synthetic graphite"]),
    ("copper", ["Cu"]),
    ("rare earth elements", ["REE", "rare earths", "neodymium", "dysprosium"]),
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.workers.extract_entities",
        description="Extract entity mentions from stored documents into MineralIntel.",
    )
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--all", action="store_true", help="Extract over all pending documents")
    target.add_argument("--limit", type=int, default=None, help="Max documents to process")
    target.add_argument("--document", type=str, default=None, help="Process a single document id")
    parser.add_argument(
        "--seed-minerals",
        action="store_true",
        help="Create the starter mineral entities/aliases before extracting",
    )
    return parser


def _seed(session) -> None:
    for name, aliases in SEED_MINERALS:
        _, created = entities_repo.get_or_create_entity(
            session, entity_type="mineral", canonical_name=name, aliases=aliases
        )
        marker = "created" if created else "exists"
        print(f"  {marker:7s} mineral: {name}")
    session.commit()


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    document_id: UUID | None = None
    if args.document:
        try:
            document_id = UUID(args.document)
        except ValueError:
            print(f"error: --document must be a UUID, got {args.document!r}", file=sys.stderr)
            return 2
    if not (args.all or args.limit or document_id or args.seed_minerals):
        print(
            "error: nothing to do - pass --all, --limit N, --document <uuid> or --seed-minerals",
            file=sys.stderr,
        )
        return 2

    session = SessionLocal()
    try:
        if args.seed_minerals:
            print("seeding mineral entities:")
            _seed(session)

        if document_id is not None:
            stats = entities_repo.extract_pending_documents(session, document_id=document_id)
        elif args.all or args.limit:
            stats = entities_repo.extract_pending_documents(session, limit=args.limit)
        else:
            stats = None  # seeding only

        if stats is not None:
            print("-" * 72)
            print(
                f"documents scanned: {stats.documents_scanned}  |  "
                f"with mentions: {stats.documents_processed}  |  "
                f"links created: {stats.links_created}  |  "
                f"already linked: {stats.links_existing}"
            )
            if stats.documents_failed:
                # Never silent: a failed document is excluded from later sweeps
                # (its status is no longer `pending`), so the operator has to see
                # the count and know these need `--document <uuid>` to retry.
                print(
                    f"FAILED documents: {stats.documents_failed} "
                    "(marked failed with processing_error; retry with --document <uuid>)"
                )
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())