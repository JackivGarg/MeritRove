"""Run one approved source's daily collection from an external scheduler.

Example after rights review and migration:
  CAREER_MARKET_COLLECTION_ENABLED=true python -m backend.career.market_collect --source-id 12

The default run key is the UTC date. Re-running that source/date is idempotent.
The scheduler, not a student request or persistent agent graph, owns recurrence.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime

from backend.career.market_observatory_service import MarketCollectionError, collect_source
from backend.database import SessionLocal


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect one reviewed employer board")
    parser.add_argument("--source-id", type=int, required=True)
    parser.add_argument("--run-key", default=datetime.now(UTC).date().isoformat())
    args = parser.parse_args()
    with SessionLocal() as db:
        try:
            run = collect_source(db, args.source_id, args.run_key)
        except MarketCollectionError as exc:
            parser.exit(1, f"Collection stopped: {exc}\n")
        print(f"source={args.source_id} run={run.id} status={run.status} seen={run.discovered_count} "
              f"created={run.created_count} changed={run.changed_count} closed={run.closed_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
