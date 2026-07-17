import argparse
import asyncio

from ..config import settings
from .indexer import run


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch and index parlament.gv.at Gegenstände into OpenSearch")
    parser.add_argument("--gp", nargs="+", default=settings.index_gp_codes, help="GP_CODE(s), e.g. XXVIII")
    parser.add_argument(
        "--all-gps",
        action="store_true",
        help="Index every legislative period (ignores --gp, omits GP_CODE from the upstream request)",
    )
    parser.add_argument("--nrbr", nargs="+", default=settings.index_nrbr, help="NRBR value(s), e.g. NR")
    parser.add_argument("--concurrency", type=int, default=settings.index_concurrency)
    parser.add_argument("--delay-ms", type=int, default=settings.index_delay_ms)
    parser.add_argument("--limit", type=int, default=settings.index_limit, help="0 = no limit")
    parser.add_argument("--recreate-index", action="store_true", help="drop and recreate the index first")
    args = parser.parse_args()

    stats = asyncio.run(
        run(
            gp_codes=args.gp,
            nrbr=args.nrbr,
            concurrency=args.concurrency,
            delay_ms=args.delay_ms,
            limit=args.limit,
            recreate_index=args.recreate_index,
            all_gps=args.all_gps,
        )
    )
    print(stats)


if __name__ == "__main__":
    main()
