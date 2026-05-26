"""Step 3: 利益計算・Profit_Calculator ・ Listing_Ready 自動転記。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.cli import parse_pipeline_args, partial_queries_from_args  # noqa: E402
from lib.console import setup_stdout  # noqa: E402
from lib.profit_pipeline import run_profit_step  # noqa: E402

setup_stdout()


def main() -> None:
    args = parse_pipeline_args("Step 3: Profit + Listing")
    run_profit_step(
        partial_queries=partial_queries_from_args(args),
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
