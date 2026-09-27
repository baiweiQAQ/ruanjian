from __future__ import annotations

import argparse
import json
from pathlib import Path

from poly_capture.btc_5m_recorder import Btc5mDataRecorder
from poly_capture.config import load_capture_config_from_env
from poly_capture.market_discovery import MarketDiscovery


DEFAULT_OUTPUT_DIR = Path.cwd() / "output"
BTC_CANDLE_GRANULARITIES = (60, 300, 900, 3600, 21600, 86400)


def cmd_record_btc_5m(args: argparse.Namespace) -> int:
    config = load_capture_config_from_env()
    recorder = Btc5mDataRecorder(
        config,
        output_dir=Path(args.output_dir),
        prefix=args.prefix,
        include_trades=not args.no_trades,
        top_levels=args.top_levels,
        btc_candle_granularity_seconds=args.btc_candle_granularity,
        btc_candle_limit=args.btc_candle_limit,
        gamma_refresh_seconds=args.gamma_refresh_sec,
    )
    iterations = None if args.iterations == 0 else args.iterations
    summary = recorder.run(iterations=iterations, poll_seconds=args.poll_sec)
    print(json.dumps({"last_snapshot": summary, "outputs": recorder.output_paths()}, ensure_ascii=False, indent=2))
    return 0


def cmd_market_info(args: argparse.Namespace) -> int:
    config = load_capture_config_from_env()
    discovery = MarketDiscovery(config)
    try:
        market = discovery.find_by_condition_id(args.condition_id)
    except Exception as exc:
        print(json.dumps({"error": str(exc), "condition_id": args.condition_id}, ensure_ascii=False, indent=2))
        return 2
    payload = {
        "slug": market.slug,
        "question": market.question,
        "condition_id": market.condition_id,
        "market_start_ts": market.market_start_ts,
        "market_end_ts": market.market_end_ts,
        "yes_outcome": market.yes_outcome,
        "no_outcome": market.no_outcome,
        "yes_token_id": market.yes_token_id,
        "no_token_id": market.no_token_id,
        "active": market.active,
        "closed": market.closed,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_backfill_final_settlements(args: argparse.Namespace) -> int:
    config = load_capture_config_from_env()
    recorder = Btc5mDataRecorder(
        config,
        output_dir=Path(args.output_dir),
        prefix=args.prefix,
        include_trades=False,
    )
    limit = None if args.limit == 0 else args.limit
    summary = recorder.backfill_final_settlements(limit=limit)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="poly_recorder",
        description="Standalone program for recording public Polymarket BTC 5-minute market data",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    record = sub.add_parser("record-btc-5m", help="Record public BTC 5m market data only")
    record.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="Directory for JSONL/CSV captures")
    record.add_argument("--prefix", default="poly_btc_5m_capture", help="Output filename prefix")
    record.add_argument("--iterations", type=int, default=1, help="Polling iterations; use 0 to run until stopped")
    record.add_argument("--poll-sec", type=float, default=1.0, help="Polling interval seconds")
    record.add_argument(
        "--gamma-refresh-sec",
        type=float,
        default=1.0,
        help="Minimum seconds between Gamma displayed-price refreshes",
    )
    record.add_argument("--top-levels", type=int, default=5, help="Order-book levels to store per side")
    record.add_argument(
        "--btc-candle-granularity",
        type=int,
        choices=BTC_CANDLE_GRANULARITIES,
        default=60,
        help="BTC K-line candle size in seconds",
    )
    record.add_argument("--btc-candle-limit", type=int, default=120, help="BTC K-line candles to fetch; max 300")
    record.add_argument("--no-trades", action="store_true", help="Skip Data API recent trade capture")
    record.set_defaults(func=cmd_record_btc_5m)

    market = sub.add_parser("market-info", help="Resolve a CLOB condition_id into market/token metadata")
    market.add_argument("--condition-id", required=True, help="CLOB condition_id, 0x followed by 64 hex characters")
    market.set_defaults(func=cmd_market_info)

    backfill = sub.add_parser(
        "backfill-final-settlements",
        help="Backfill final winner/settlement rows from existing capture CSV files",
    )
    backfill.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="Directory containing capture CSV files")
    backfill.add_argument("--prefix", default="poly_btc_5m_capture", help="Output filename prefix")
    backfill.add_argument("--limit", type=int, default=0, help="Maximum markets to check; use 0 for all")
    backfill.set_defaults(func=cmd_backfill_final_settlements)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
