from __future__ import annotations

import csv
import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from poly_capture.btc_feed import BTCCandle, BTCPrice, CoinbaseBTCCandleFeed, CoinbaseBTCFeed
from poly_capture.chainlink_streams import ChainlinkBTCReport, ChainlinkDataStreamsBTCFeed
from poly_capture.config import CaptureConfig
from poly_capture.fees import taker_fee_per_share, taker_sell_proceeds_per_share, two_leg_buy_metrics
from poly_capture.http import get_json
from poly_capture.kline_chart import render_btc_kline_html
from poly_capture.live_orderbook import LiveOrderBookClient
from poly_capture.market_discovery import LiveMarket, MarketDiscovery, parse_live_market
from poly_capture.models import MarketSnapshot, OrderBookSide, Outcome, OutcomeBook


SOURCE = "official_polymarket_public_gamma_clob_data"


MARKET_FIELDS = [
    "sample_id",
    "recorded_at_utc",
    "recorded_ts",
    "source",
    "market_slug",
    "event_url",
    "question",
    "condition_id",
    "market_start_ts",
    "market_end_ts",
    "market_start_utc",
    "market_end_utc",
    "seconds_to_end",
    "active",
    "closed",
    "accepting_orders",
    "up_token_id",
    "down_token_id",
    "up_displayed_price",
    "down_displayed_price",
    "up_best_bid",
    "up_best_ask",
    "down_best_bid",
    "down_best_ask",
    "taker_fee_rate",
    "up_ask_taker_fee_per_share",
    "down_ask_taker_fee_per_share",
    "up_bid_taker_sell_proceeds_per_share",
    "down_bid_taker_sell_proceeds_per_share",
    "taker_pair_buy_cost_per_share",
    "taker_pair_buy_edge_per_share",
    "maker_pair_bid_cost_per_share",
    "maker_pair_bid_edge_per_share",
    "gamma_best_bid",
    "gamma_best_ask",
    "gamma_spread",
    "last_trade_price",
    "volume",
    "volume_24hr",
    "liquidity",
    "open_interest",
]

BOOK_FIELDS = [
    "sample_id",
    "recorded_at_utc",
    "recorded_ts",
    "source",
    "market_slug",
    "question",
    "condition_id",
    "market_start_ts",
    "market_end_ts",
    "market_start_utc",
    "market_end_utc",
    "seconds_to_end",
    "active",
    "closed",
    "outcome",
    "token_id",
    "displayed_price",
    "best_bid_price",
    "best_bid_size",
    "best_ask_price",
    "best_ask_size",
    "mid_price",
    "spread",
    "taker_fee_rate",
    "ask_taker_fee_per_share",
    "ask_taker_buy_cost_per_share",
    "bid_taker_fee_per_share",
    "bid_taker_sell_proceeds_per_share",
    "bid_levels",
    "ask_levels",
    "top_bids",
    "top_asks",
]

TRADE_FIELDS = [
    "sample_id",
    "recorded_at_utc",
    "market_slug",
    "condition_id",
    "trade_timestamp",
    "trade_time_utc",
    "side",
    "outcome",
    "outcome_index",
    "asset",
    "price",
    "size",
    "proxy_wallet",
    "transaction_hash",
    "slug",
    "event_slug",
    "name",
    "pseudonym",
]

PROBABILITY_FIELDS = [
    "sample_id",
    "recorded_at_utc",
    "recorded_ts",
    "source",
    "market_slug",
    "event_url",
    "question",
    "condition_id",
    "seconds_to_end",
    "up_probability",
    "up_probability_percent",
    "probability_source",
    "gamma_up_price",
    "gamma_down_price",
    "clob_up_mid",
    "clob_down_mid",
    "clob_up_best_bid",
    "clob_up_best_ask",
    "clob_down_best_bid",
    "clob_down_best_ask",
    "taker_fee_rate",
    "clob_up_ask_taker_fee_per_share",
    "clob_down_ask_taker_fee_per_share",
    "clob_taker_pair_buy_cost_per_share",
    "clob_taker_pair_buy_edge_per_share",
    "clob_maker_pair_bid_cost_per_share",
    "clob_maker_pair_bid_edge_per_share",
]

BTC_PRICE_FIELDS = [
    "sample_id",
    "recorded_at_utc",
    "recorded_ts",
    "source",
    "price",
]

BTC_CANDLE_FIELDS = [
    "sample_id",
    "recorded_at_utc",
    "candle_ts",
    "candle_time_utc",
    "granularity_seconds",
    "source",
    "open",
    "high",
    "low",
    "close",
    "volume",
]

CHAINLINK_BTC_FIELDS = [
    "sample_id",
    "recorded_at_utc",
    "recorded_ts",
    "source",
    "source_url",
    "feed_id",
    "api_feed_id",
    "valid_from_timestamp",
    "observations_timestamp",
    "expires_at",
    "price",
    "bid",
    "ask",
    "decimals",
    "price_raw",
    "bid_raw",
    "ask_raw",
    "bid_ask_spread",
    "bid_ask_spread_percent",
    "previous_price",
    "estimated_change",
    "estimated_change_percent",
    "estimated_direction",
]

OFFICIAL_SETTLEMENT_FIELDS = [
    "sample_id",
    "recorded_at_utc",
    "recorded_ts",
    "source",
    "source_url",
    "market_slug",
    "event_url",
    "question",
    "condition_id",
    "market_start_ts",
    "market_end_ts",
    "market_end_utc",
    "seconds_to_end",
    "active",
    "closed",
    "archived",
    "resolved",
    "official_settled",
    "settlement_status",
    "winning_outcome",
    "winning_outcome_index",
    "winning_token_id",
    "winner_raw",
    "winner_source",
    "resolution_source",
    "resolved_by",
    "resolution_time",
    "resolution_time_utc",
    "closed_time",
    "closed_time_utc",
    "updated_at",
    "fetch_error",
    "settlement_raw",
]

EXECUTION_STATUS_FIELDS = [
    "sample_id",
    "recorded_at_utc",
    "recorded_ts",
    "source",
    "market_slug",
    "event_url",
    "question",
    "condition_id",
    "active",
    "closed",
    "archived",
    "accepting_orders",
    "enable_order_book",
    "funded",
    "ready",
    "execution_state",
    "book_available",
    "book_has_depth",
    "up_book_available",
    "down_book_available",
    "up_bid_levels",
    "up_ask_levels",
    "down_bid_levels",
    "down_ask_levels",
    "up_best_bid",
    "up_best_ask",
    "down_best_bid",
    "down_best_ask",
    "taker_fee_rate",
    "up_ask_taker_fee_per_share",
    "down_ask_taker_fee_per_share",
    "up_bid_taker_sell_proceeds_per_share",
    "down_bid_taker_sell_proceeds_per_share",
    "taker_pair_buy_cost_per_share",
    "taker_pair_buy_edge_per_share",
    "maker_pair_bid_cost_per_share",
    "maker_pair_bid_edge_per_share",
    "recent_trades_requested",
    "recent_trades_available",
    "recent_trades_count",
    "gamma_capture_ok",
    "btc_price_capture_ok",
    "btc_candles_capture_ok",
    "chainlink_capture_ok",
    "trades_capture_ok",
    "gamma_error",
    "btc_error",
    "btc_candles_error",
    "chainlink_error",
    "trades_error",
]

BTC_EXTERNAL_PRICE_FIELDS = [
    "sample_id",
    "recorded_at_utc",
    "recorded_ts",
    "source",
    "coinbase_source",
    "coinbase_price",
    "coinbase_error",
    "chainlink_source_url",
    "chainlink_feed_id",
    "chainlink_api_feed_id",
    "chainlink_price",
    "chainlink_bid",
    "chainlink_ask",
    "chainlink_error",
    "chainlink_coinbase_diff",
    "chainlink_coinbase_diff_percent",
    "external_price_source_count",
    "selected_external_price",
    "selected_external_price_source",
]


FINAL_SETTLEMENT_FIELDS = OFFICIAL_SETTLEMENT_FIELDS

FINAL_SETTLEMENT_LOOKBACK_SECONDS = 24 * 60 * 60
FINAL_SETTLEMENT_RECHECK_SECONDS = 5.0
FINAL_SETTLEMENT_SEED_WINDOWS = 3


@dataclass(frozen=True)
class RecorderPaths:
    snapshots_jsonl: Path
    markets_csv: Path
    books_csv: Path
    trades_csv: Path
    probabilities_csv: Path
    btc_prices_csv: Path
    btc_candles_csv: Path
    btc_kline_html: Path
    chainlink_btc_csv: Path
    official_settlement_csv: Path
    final_settlements_csv: Path
    execution_status_csv: Path
    btc_external_prices_csv: Path


def _utc(ts: int | float | None) -> str:
    if ts is None:
        return ""
    return datetime.fromtimestamp(float(ts), timezone.utc).isoformat()


def _json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value:
        try:
            loaded = json.loads(value)
        except json.JSONDecodeError:
            return []
        return loaded if isinstance(loaded, list) else []
    return []


def _float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _first_value(row: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return None


def _bool_or_blank(value: Any) -> bool | str:
    if value in (None, ""):
        return ""
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "y"}:
        return True
    if text in {"false", "0", "no", "n"}:
        return False
    return bool(value)


def _timestamp(value: Any) -> float | None:
    if value in (None, ""):
        return None
    number = _float(value)
    if number is not None:
        return number / 1000.0 if number > 10_000_000_000 else number
    text = str(value).strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text).timestamp()
    except ValueError:
        return None


def _utc_from_value(value: Any) -> str:
    return _utc(_timestamp(value))


def _normalized_outcome(value: Any) -> str:
    if value in (None, ""):
        return ""
    text = str(value).strip().strip('"')
    lowered = text.lower()
    if lowered in {"up", "yes", "true"}:
        return "Up"
    if lowered in {"down", "no", "false"}:
        return "Down"
    return text


def _outcome_index(outcomes: list[str], outcome: str) -> int | None:
    if not outcome:
        return None
    normalized = _normalized_outcome(outcome).lower()
    for idx, item in enumerate(outcomes):
        if _normalized_outcome(item).lower() == normalized:
            return idx
    return None


def _valid_winner_outcome(outcomes: list[str], outcome: str) -> bool:
    if not outcome:
        return False
    return outcome.strip().lower() in {"up", "down"} or _outcome_index(outcomes, outcome) is not None


def _parse_index(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _winning_index_from_prices(prices: list[float | None]) -> int | None:
    numeric_prices = [(idx, price) for idx, price in enumerate(prices) if price is not None]
    if len(numeric_prices) < 2:
        return None
    winner_idx, winner_price = max(numeric_prices, key=lambda item: item[1])
    loser_price = min(price for _, price in numeric_prices)
    if winner_price >= 0.999 or (winner_price >= 0.99 and loser_price <= 0.01):
        return winner_idx
    return None


def _json_compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def _safe_div(num: float, den: float, default: float = 0.0) -> float:
    return default if abs(den) < 1e-12 else num / den


def _append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")


def _append_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if write_header:
            writer.writeheader()
        writer.writerows(rows)


def _levels(levels: tuple[OrderBookSide, ...], *, reverse: bool, top_levels: int) -> list[dict[str, float]]:
    sorted_levels = sorted(levels, key=lambda item: item.price, reverse=reverse)
    return [{"price": item.price, "size": item.size} for item in sorted_levels[:top_levels]]


def _trade_key(row: dict[str, Any]) -> str:
    values = (
        row.get("transactionHash") or row.get("transaction_hash"),
        row.get("asset"),
        row.get("timestamp") or row.get("trade_timestamp"),
        row.get("side"),
        row.get("price"),
        row.get("size"),
    )
    return "|".join(str(value or "") for value in values)


def _normalize_rows(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        for key in ("value", "data", "trades", "markets"):
            rows = payload.get(key)
            if isinstance(rows, list):
                return [row for row in rows if isinstance(row, dict)]
    return []


def _displayed_prices_by_outcome(market_row: dict[str, Any], displayed_prices: list[str]) -> tuple[float | None, float | None]:
    outcomes = [str(item).strip().lower() for item in _json_list(market_row.get("outcomes"))]
    prices = [_float(item) for item in displayed_prices]
    up_price = prices[0] if len(prices) > 0 else None
    down_price = prices[1] if len(prices) > 1 else None
    if len(outcomes) == len(prices):
        for outcome, price in zip(outcomes, prices):
            if outcome in {"up", "yes"}:
                up_price = price
            elif outcome in {"down", "no"}:
                down_price = price
    return up_price, down_price


class Btc5mDataRecorder:
    def __init__(
        self,
        config: CaptureConfig,
        output_dir: Path,
        prefix: str = "poly_btc_5m_capture",
        include_trades: bool = True,
        top_levels: int = 5,
        btc_candle_granularity_seconds: int = 60,
        btc_candle_limit: int = 120,
        gamma_refresh_seconds: float = 1.0,
    ):
        self.config = config
        self.taker_fee_rate = config.taker_fee_rate
        self.discovery = MarketDiscovery(config)
        self.books = LiveOrderBookClient(config)
        self.btc_prices = CoinbaseBTCFeed(config)
        self.btc_candles = CoinbaseBTCCandleFeed(config)
        self.chainlink_btc = ChainlinkDataStreamsBTCFeed(config)
        self.include_trades = include_trades
        self.top_levels = max(1, top_levels)
        self.btc_candle_granularity_seconds = max(60, int(btc_candle_granularity_seconds))
        self.btc_candle_limit = min(300, max(1, int(btc_candle_limit)))
        self.gamma_refresh_seconds = max(0.0, float(gamma_refresh_seconds))
        self.paths = RecorderPaths(
            snapshots_jsonl=output_dir / f"{prefix}_snapshots.jsonl",
            markets_csv=output_dir / f"{prefix}_markets.csv",
            books_csv=output_dir / f"{prefix}_books.csv",
            trades_csv=output_dir / f"{prefix}_trades.csv",
            probabilities_csv=output_dir / f"{prefix}_probabilities.csv",
            btc_prices_csv=output_dir / f"{prefix}_btc_prices.csv",
            btc_candles_csv=output_dir / f"{prefix}_btc_candles.csv",
            btc_kline_html=output_dir / f"{prefix}_btc_kline.html",
            chainlink_btc_csv=output_dir / f"{prefix}_chainlink_btc.csv",
            official_settlement_csv=output_dir / f"{prefix}_official_settlement.csv",
            final_settlements_csv=output_dir / f"{prefix}_final_settlements.csv",
            execution_status_csv=output_dir / f"{prefix}_execution_status.csv",
            btc_external_prices_csv=output_dir / f"{prefix}_btc_external_prices.csv",
        )
        self.sample_id = self._load_next_sample_id()
        self.seen_trades = self._load_seen_trades()
        self.seen_candles = self._load_seen_candles()
        self.finalized_settlements = self._load_finalized_settlements()
        self.pending_settlement_markets: dict[str, LiveMarket] = {}
        self.pending_settlement_checked_at: dict[str, float] = {}
        self.last_chainlink_price = self._load_last_chainlink_price()
        self.current_market: LiveMarket | None = None
        self.current_event: dict[str, Any] = {}
        self.current_market_row: dict[str, Any] = {}
        self.current_gamma_refreshed_at: float = 0.0
        self.current_gamma_error: str | None = None

    def run(self, iterations: int | None, poll_seconds: float) -> dict[str, Any]:
        last: dict[str, Any] = {}
        count = 0
        interval = max(0.1, float(poll_seconds))
        next_run_at = time.monotonic()
        while iterations is None or count < iterations:
            try:
                last = self.step()
                print(json.dumps(last, ensure_ascii=False))
            except Exception as exc:
                last = {
                    "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
                    "error": str(exc),
                    "outputs": self.output_paths(),
                }
                _append_jsonl(self.paths.snapshots_jsonl, last)
                print(json.dumps(last, ensure_ascii=False))
            count += 1
            if iterations is not None and count >= iterations:
                break
            next_run_at += interval
            sleep_seconds = next_run_at - time.monotonic()
            if sleep_seconds > 0:
                time.sleep(sleep_seconds)
            else:
                next_run_at = time.monotonic()
        return last

    def step(self) -> dict[str, Any]:
        step_started_at = time.monotonic()
        now_ts = int(time.time())
        market = self._current_market(now_ts)
        snapshot = self.books.fetch_snapshot(market)
        event = self.current_event
        market_row = self.current_market_row
        gamma_error = self.current_gamma_error
        displayed_prices = [str(item) for item in _json_list(market_row.get("outcomePrices"))]
        trades, trades_error = self._safe_trades(market)
        btc_price, btc_error = self._safe_btc_price()
        btc_candles, btc_candles_error = self._safe_btc_candles()
        chainlink_report, chainlink_error = self._safe_chainlink_report()

        probability_row = self._probability_row(snapshot, market_row, displayed_prices)
        btc_price_row = self._btc_price_row(snapshot, btc_price) if btc_price is not None else None
        btc_candle_rows = self._btc_candle_rows(snapshot, btc_candles)
        chainlink_row = self._chainlink_row(snapshot, chainlink_report) if chainlink_report is not None else None
        official_settlement_row = self._official_settlement_row(snapshot, market, market_row, gamma_error)
        execution_status_row = self._execution_status_row(
            snapshot,
            market_row,
            trades,
            gamma_error=gamma_error,
            btc_error=btc_error,
            btc_candles_error=btc_candles_error,
            chainlink_error=chainlink_error,
            trades_error=trades_error,
        )
        btc_external_price_row = self._btc_external_price_row(
            snapshot,
            btc_price_row,
            chainlink_row,
            btc_error=btc_error,
            chainlink_error=chainlink_error,
        )

        payload = self._snapshot_payload(
            snapshot,
            market,
            event,
            market_row,
            displayed_prices,
            trades,
            probability_row,
            btc_price_row,
            btc_candles,
            chainlink_row,
            official_settlement_row,
            execution_status_row,
            btc_external_price_row,
            gamma_error=gamma_error,
            trades_error=trades_error,
            btc_error=btc_error,
            btc_candles_error=btc_candles_error,
            chainlink_error=chainlink_error,
        )
        _append_jsonl(self.paths.snapshots_jsonl, payload)
        _append_csv(self.paths.markets_csv, MARKET_FIELDS, [self._market_row(snapshot, market, market_row, displayed_prices)])
        _append_csv(self.paths.books_csv, BOOK_FIELDS, self._book_rows(snapshot, market_row, displayed_prices))
        _append_csv(self.paths.probabilities_csv, PROBABILITY_FIELDS, [probability_row])
        _append_csv(self.paths.official_settlement_csv, OFFICIAL_SETTLEMENT_FIELDS, [official_settlement_row])
        final_settlement_rows = self._final_settlement_rows(official_settlement_row)
        _append_csv(self.paths.final_settlements_csv, FINAL_SETTLEMENT_FIELDS, final_settlement_rows)
        _append_csv(self.paths.execution_status_csv, EXECUTION_STATUS_FIELDS, [execution_status_row])
        _append_csv(self.paths.btc_external_prices_csv, BTC_EXTERNAL_PRICE_FIELDS, [btc_external_price_row])
        if btc_price_row is not None:
            _append_csv(self.paths.btc_prices_csv, BTC_PRICE_FIELDS, [btc_price_row])
        _append_csv(self.paths.btc_candles_csv, BTC_CANDLE_FIELDS, btc_candle_rows)
        if btc_candles:
            render_btc_kline_html(self.paths.btc_kline_html, btc_candles)
        if chainlink_row is not None:
            _append_csv(self.paths.chainlink_btc_csv, CHAINLINK_BTC_FIELDS, [chainlink_row])
            self.last_chainlink_price = chainlink_report.price if chainlink_report is not None else self.last_chainlink_price
        new_trade_rows = self._trade_rows(snapshot, trades)
        _append_csv(self.paths.trades_csv, TRADE_FIELDS, new_trade_rows)

        summary = {
            "sample_id": self.sample_id,
            "recorded_at_utc": snapshot.recorded_at_utc,
            "market_slug": snapshot.market_slug,
            "seconds_to_end": snapshot.seconds_to_end,
            "up_bid": snapshot.yes.best_bid,
            "up_ask": snapshot.yes.best_ask,
            "up_probability": probability_row["up_probability"],
            "up_probability_percent": probability_row["up_probability_percent"],
            "down_bid": snapshot.no.best_bid,
            "down_ask": snapshot.no.best_ask,
            "taker_fee_rate": self.taker_fee_rate,
            "taker_pair_buy_cost": execution_status_row["taker_pair_buy_cost_per_share"],
            "taker_pair_buy_edge": execution_status_row["taker_pair_buy_edge_per_share"],
            "maker_pair_bid_cost": execution_status_row["maker_pair_bid_cost_per_share"],
            "maker_pair_bid_edge": execution_status_row["maker_pair_bid_edge_per_share"],
            "btc_price": btc_price.price if btc_price is not None else None,
            "new_btc_candles": len(btc_candle_rows),
            "chainlink_btc_price": chainlink_row["price"] if chainlink_row is not None else None,
            "chainlink_estimated_change": chainlink_row["estimated_change"] if chainlink_row is not None else None,
            "chainlink_estimated_change_percent": (
                chainlink_row["estimated_change_percent"] if chainlink_row is not None else None
            ),
            "official_settled": official_settlement_row["official_settled"],
            "winning_outcome": official_settlement_row["winning_outcome"],
            "new_final_settlements": len(final_settlement_rows),
            "execution_state": execution_status_row["execution_state"],
            "selected_external_btc_price": btc_external_price_row["selected_external_price"],
            "selected_external_btc_price_source": btc_external_price_row["selected_external_price_source"],
            "gamma_error": gamma_error,
            "btc_error": btc_error,
            "btc_candles_error": btc_candles_error,
            "chainlink_error": chainlink_error,
            "trades_error": trades_error,
            "new_trades": len(new_trade_rows),
            "step_elapsed_seconds": round(time.monotonic() - step_started_at, 6),
            "outputs": self.output_paths(),
        }
        self.sample_id += 1
        return summary

    def _current_market(self, now_ts: int) -> LiveMarket:
        market_changed = self.current_market is None or now_ts >= self.current_market.market_end_ts
        if market_changed:
            if self.current_market is not None:
                self._track_pending_settlement(self.current_market)
            self.current_market = self.discovery.find_btc_5m_market(now_ts=now_ts)
            self.current_event, self.current_market_row = {}, {}
            self.current_gamma_refreshed_at = 0.0
            self.current_gamma_error = None
            self._seed_recent_pending_settlements(now_ts)

        assert self.current_market is not None
        should_refresh_gamma = (
            self.current_gamma_refreshed_at <= 0.0
            or self.gamma_refresh_seconds <= 0.0
            or time.monotonic() - self.current_gamma_refreshed_at >= self.gamma_refresh_seconds
        )
        if should_refresh_gamma:
            self._refresh_gamma_payload(self.current_market, clear_on_error=market_changed)
        return self.current_market

    def _refresh_gamma_payload(self, market: LiveMarket, clear_on_error: bool = False) -> None:
        try:
            self.current_event, self.current_market_row = self._fetch_gamma_payload(market.slug)
            self.current_gamma_error = None
        except Exception as exc:
            if clear_on_error:
                self.current_event, self.current_market_row = {}, {}
            self.current_gamma_error = str(exc)
        self.current_gamma_refreshed_at = time.monotonic()

    def output_paths(self) -> dict[str, str]:
        def display(path: Path) -> str:
            try:
                return str(path.relative_to(Path.cwd()))
            except ValueError:
                return path.name

        return {
            "snapshots_jsonl": display(self.paths.snapshots_jsonl),
            "markets_csv": display(self.paths.markets_csv),
            "books_csv": display(self.paths.books_csv),
            "trades_csv": display(self.paths.trades_csv),
            "probabilities_csv": display(self.paths.probabilities_csv),
            "btc_prices_csv": display(self.paths.btc_prices_csv),
            "btc_candles_csv": display(self.paths.btc_candles_csv),
            "btc_kline_html": display(self.paths.btc_kline_html),
            "chainlink_btc_csv": display(self.paths.chainlink_btc_csv),
            "official_settlement_csv": display(self.paths.official_settlement_csv),
            "final_settlements_csv": display(self.paths.final_settlements_csv),
            "execution_status_csv": display(self.paths.execution_status_csv),
            "btc_external_prices_csv": display(self.paths.btc_external_prices_csv),
        }

    def _fetch_gamma_payload(self, slug: str) -> tuple[dict[str, Any], dict[str, Any]]:
        event: dict[str, Any] = {}
        try:
            payload = get_json(
                f"{self.config.gamma_api_url.rstrip('/')}/events/slug/{slug}",
                timeout=self.config.http_timeout_seconds,
                proxy=self.config.https_proxy,
                retries=self.config.http_retries,
                retry_delay_seconds=self.config.http_retry_delay_seconds,
            )
            if isinstance(payload, dict):
                event = payload
                markets = payload.get("markets")
                if isinstance(markets, list) and markets and isinstance(markets[0], dict):
                    return event, markets[0]
        except Exception:
            event = {}

        payload = get_json(
            f"{self.config.gamma_api_url.rstrip('/')}/markets",
            params={"slug": slug},
            timeout=self.config.http_timeout_seconds,
            proxy=self.config.https_proxy,
            retries=self.config.http_retries,
            retry_delay_seconds=self.config.http_retry_delay_seconds,
        )
        rows = _normalize_rows(payload)
        return event, rows[0] if rows else {}

    def _fetch_trades(self, market: LiveMarket) -> list[dict[str, Any]]:
        if not market.condition_id:
            return []
        payload = get_json(
            f"{self.config.data_api_url.rstrip('/')}/trades",
            params={"market": market.condition_id, "limit": 100},
            timeout=self.config.http_timeout_seconds,
            proxy=self.config.https_proxy,
            retries=self.config.http_retries,
            retry_delay_seconds=self.config.http_retry_delay_seconds,
        )
        return _normalize_rows(payload)

    def _settlement_key_for_market(self, market: LiveMarket) -> str:
        return market.condition_id or market.slug

    def _settlement_key_for_row(self, row: dict[str, Any]) -> str:
        return str(row.get("condition_id") or row.get("market_slug") or "")

    def _has_final_winner(self, row: dict[str, Any]) -> bool:
        return bool(row.get("winning_outcome") or row.get("winning_token_id")) and row.get("settlement_status") == "resolved"

    def _remember_final_settlement(self, row: dict[str, Any]) -> None:
        keys = {
            str(row.get("condition_id") or "").strip(),
            str(row.get("market_slug") or "").strip(),
        }
        for key in keys:
            if not key:
                continue
            self.finalized_settlements.add(key)
            self.pending_settlement_markets.pop(key, None)
            self.pending_settlement_checked_at.pop(key, None)

    def _track_pending_settlement(self, market: LiveMarket) -> None:
        key = self._settlement_key_for_market(market)
        if not key or key in self.finalized_settlements:
            return
        self.pending_settlement_markets[key] = market

    def _seed_recent_pending_settlements(self, now_ts: int) -> None:
        base_start = (now_ts // 300) * 300
        for offset in range(1, FINAL_SETTLEMENT_SEED_WINDOWS + 1):
            slug = f"btc-updown-5m-{base_start - 300 * offset}"
            try:
                _, market_row = self._fetch_gamma_payload(slug)
            except Exception:
                continue
            market = parse_live_market(market_row)
            if market is not None:
                self._track_pending_settlement(market)

    def _snapshot_for_settlement_market(self, market: LiveMarket, market_row: dict[str, Any]) -> MarketSnapshot:
        now_ts = int(time.time())
        return MarketSnapshot(
            sample_id=self.sample_id,
            recorded_ts=now_ts,
            recorded_at_utc=datetime.now(timezone.utc).isoformat(),
            market_slug=market.slug,
            question=market.question,
            condition_id=market.condition_id,
            market_start_ts=market.market_start_ts,
            market_end_ts=market.market_end_ts,
            active=bool(market_row.get("active", market.active)),
            closed=bool(market_row.get("closed", market.closed)),
            winning_outcome=None,
            yes=OutcomeBook(Outcome.YES, market.yes_token_id, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0, 0),
            no=OutcomeBook(Outcome.NO, market.no_token_id, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0, 0),
        )

    def _fetch_settlement_row_for_market(self, market: LiveMarket) -> dict[str, Any]:
        _, market_row = self._fetch_gamma_payload(market.slug)
        refreshed_market = parse_live_market(market_row) or market
        snapshot = self._snapshot_for_settlement_market(refreshed_market, market_row)
        return self._official_settlement_row(snapshot, refreshed_market, market_row, None)

    def _final_settlement_rows(self, current_row: dict[str, Any]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        if self._has_final_winner(current_row):
            key = self._settlement_key_for_row(current_row)
            if key and key not in self.finalized_settlements:
                rows.append(current_row)
            self._remember_final_settlement(current_row)

        now_mono = time.monotonic()
        now_ts = int(time.time())
        for key, market in list(self.pending_settlement_markets.items()):
            if key in self.finalized_settlements:
                self._remember_final_settlement({"condition_id": key})
                continue
            if now_ts - market.market_end_ts > FINAL_SETTLEMENT_LOOKBACK_SECONDS:
                self.pending_settlement_markets.pop(key, None)
                self.pending_settlement_checked_at.pop(key, None)
                continue
            checked_at = self.pending_settlement_checked_at.get(key, 0.0)
            if now_mono - checked_at < FINAL_SETTLEMENT_RECHECK_SECONDS:
                continue
            self.pending_settlement_checked_at[key] = now_mono
            try:
                row = self._fetch_settlement_row_for_market(market)
            except Exception:
                continue
            if self._has_final_winner(row):
                row_key = self._settlement_key_for_row(row)
                if row_key and row_key not in self.finalized_settlements:
                    rows.append(row)
                self._remember_final_settlement(row)
        return rows

    def _market_from_capture_row(self, row: dict[str, Any]) -> LiveMarket | None:
        slug = str(row.get("market_slug") or row.get("slug") or "")
        if not slug:
            return None
        start_ts = _timestamp(row.get("market_start_ts") or row.get("start_ts"))
        end_ts = _timestamp(row.get("market_end_ts") or row.get("end_ts"))
        if start_ts is None:
            suffix = slug.rsplit("-", 1)[-1]
            start_ts = float(suffix) if suffix.isdigit() else None
        if start_ts is None:
            return None
        if end_ts is None:
            end_ts = start_ts + 300
        active = _bool_or_blank(row.get("active"))
        closed = _bool_or_blank(row.get("closed"))
        return LiveMarket(
            slug=slug,
            question=str(row.get("question") or slug),
            condition_id=str(row.get("condition_id") or row.get("conditionId") or ""),
            market_start_ts=int(start_ts),
            market_end_ts=int(end_ts),
            yes_token_id=str(row.get("up_token_id") or row.get("yes_token_id") or ""),
            no_token_id=str(row.get("down_token_id") or row.get("no_token_id") or ""),
            active=active if isinstance(active, bool) else False,
            closed=closed if isinstance(closed, bool) else False,
        )

    def _load_settlement_candidates(self) -> list[LiveMarket]:
        candidates: dict[str, LiveMarket] = {}
        for path in (self.paths.markets_csv, self.paths.official_settlement_csv):
            if not path.exists() or path.stat().st_size == 0:
                continue
            try:
                with path.open("r", encoding="utf-8", newline="") as f:
                    for row in csv.DictReader(f):
                        market = self._market_from_capture_row(row)
                        if market is None:
                            continue
                        key = self._settlement_key_for_market(market)
                        if key and key not in candidates:
                            candidates[key] = market
            except Exception:
                continue
        return sorted(candidates.values(), key=lambda item: item.market_end_ts)

    def backfill_final_settlements(self, limit: int | None = None) -> dict[str, Any]:
        candidates = self._load_settlement_candidates()
        now_ts = int(time.time())
        rows: list[dict[str, Any]] = []
        checked = 0
        already_finalized = 0
        open_markets = 0
        unresolved = 0
        errors: list[dict[str, str]] = []

        for market in candidates:
            key = self._settlement_key_for_market(market)
            if key in self.finalized_settlements:
                already_finalized += 1
                continue
            if market.market_end_ts > now_ts:
                open_markets += 1
                continue
            if limit is not None and checked >= limit:
                break
            checked += 1
            try:
                row = self._fetch_settlement_row_for_market(market)
            except Exception as exc:
                errors.append({"market_slug": market.slug, "error": str(exc)})
                continue
            if self._has_final_winner(row):
                row_key = self._settlement_key_for_row(row)
                if row_key and row_key not in self.finalized_settlements:
                    rows.append(row)
                self._remember_final_settlement(row)
            else:
                unresolved += 1

        _append_csv(self.paths.final_settlements_csv, FINAL_SETTLEMENT_FIELDS, rows)
        return {
            "candidate_markets": len(candidates),
            "checked": checked,
            "written_final_settlements": len(rows),
            "already_finalized": already_finalized,
            "open_markets_skipped": open_markets,
            "unresolved_after_check": unresolved,
            "errors": errors[:20],
            "error_count": len(errors),
            "outputs": self.output_paths(),
        }

    def _snapshot_payload(
        self,
        snapshot: MarketSnapshot,
        market: LiveMarket,
        event: dict[str, Any],
        market_row: dict[str, Any],
        displayed_prices: list[str],
        trades: list[dict[str, Any]],
        probability_row: dict[str, Any],
        btc_price_row: dict[str, Any] | None,
        btc_candles: list[BTCCandle],
        chainlink_row: dict[str, Any] | None,
        official_settlement_row: dict[str, Any],
        execution_status_row: dict[str, Any],
        btc_external_price_row: dict[str, Any],
        gamma_error: str | None = None,
        trades_error: str | None = None,
        btc_error: str | None = None,
        btc_candles_error: str | None = None,
        chainlink_error: str | None = None,
    ) -> dict[str, Any]:
        return {
            "sample_id": self.sample_id,
            "recorded_at_utc": snapshot.recorded_at_utc,
            "recorded_ts": snapshot.recorded_ts,
            "source": SOURCE,
            "event_url": f"https://polymarket.com/event/{snapshot.market_slug}",
            "event": {
                "id": event.get("id"),
                "slug": event.get("slug") or snapshot.market_slug,
                "title": event.get("title") or snapshot.question,
                "startTime": event.get("startTime"),
                "endDate": event.get("endDate") or market_row.get("endDate"),
                "volume": event.get("volume"),
                "volume24hr": event.get("volume24hr"),
                "liquidity": event.get("liquidity"),
                "openInterest": event.get("openInterest"),
            },
            "market": self._market_row(snapshot, market, market_row, displayed_prices),
            "books": self._book_rows(snapshot, market_row, displayed_prices),
            "probability": probability_row,
            "official_settlement": official_settlement_row,
            "execution_status": execution_status_row,
            "gamma_error": gamma_error,
            "btc": {
                "price": btc_price_row,
                "latest_candle": self._btc_candle_payload(btc_candles[-1]) if btc_candles else None,
                "kline_html": str(self.paths.btc_kline_html),
                "price_error": btc_error,
                "candles_error": btc_candles_error,
            },
            "chainlink": {
                "source_url": chainlink_row["source_url"] if chainlink_row is not None else "",
                "price": chainlink_row,
                "error": chainlink_error,
            },
            "btc_external_price": btc_external_price_row,
            "trades_error": trades_error,
            "recent_trades": trades,
        }

    def _market_row(
        self,
        snapshot: MarketSnapshot,
        market: LiveMarket,
        market_row: dict[str, Any],
        displayed_prices: list[str],
    ) -> dict[str, Any]:
        up_displayed_price, down_displayed_price = _displayed_prices_by_outcome(market_row, displayed_prices)
        pair_metrics = two_leg_buy_metrics(snapshot.yes.best_ask, snapshot.no.best_ask, self.taker_fee_rate)
        maker_pair_bid_cost = snapshot.yes.best_bid + snapshot.no.best_bid
        return {
            "sample_id": self.sample_id,
            "recorded_at_utc": snapshot.recorded_at_utc,
            "recorded_ts": snapshot.recorded_ts,
            "source": SOURCE,
            "market_slug": snapshot.market_slug,
            "event_url": f"https://polymarket.com/event/{snapshot.market_slug}",
            "question": snapshot.question,
            "condition_id": snapshot.condition_id,
            "market_start_ts": snapshot.market_start_ts,
            "market_end_ts": snapshot.market_end_ts,
            "market_start_utc": _utc(snapshot.market_start_ts),
            "market_end_utc": _utc(snapshot.market_end_ts),
            "seconds_to_end": snapshot.seconds_to_end,
            "active": snapshot.active,
            "closed": snapshot.closed,
            "accepting_orders": market_row.get("acceptingOrders"),
            "up_token_id": market.yes_token_id,
            "down_token_id": market.no_token_id,
            "up_displayed_price": up_displayed_price if up_displayed_price is not None else "",
            "down_displayed_price": down_displayed_price if down_displayed_price is not None else "",
            "up_best_bid": snapshot.yes.best_bid,
            "up_best_ask": snapshot.yes.best_ask,
            "down_best_bid": snapshot.no.best_bid,
            "down_best_ask": snapshot.no.best_ask,
            "taker_fee_rate": self.taker_fee_rate,
            "up_ask_taker_fee_per_share": pair_metrics.yes_taker_fee_per_share,
            "down_ask_taker_fee_per_share": pair_metrics.no_taker_fee_per_share,
            "up_bid_taker_sell_proceeds_per_share": taker_sell_proceeds_per_share(
                snapshot.yes.best_bid, self.taker_fee_rate
            ),
            "down_bid_taker_sell_proceeds_per_share": taker_sell_proceeds_per_share(
                snapshot.no.best_bid, self.taker_fee_rate
            ),
            "taker_pair_buy_cost_per_share": pair_metrics.taker_pair_cost_per_share,
            "taker_pair_buy_edge_per_share": pair_metrics.taker_pair_edge_per_share,
            "maker_pair_bid_cost_per_share": maker_pair_bid_cost,
            "maker_pair_bid_edge_per_share": 1.0 - maker_pair_bid_cost,
            "gamma_best_bid": market_row.get("bestBid"),
            "gamma_best_ask": market_row.get("bestAsk"),
            "gamma_spread": market_row.get("spread"),
            "last_trade_price": market_row.get("lastTradePrice"),
            "volume": market_row.get("volumeNum") or market_row.get("volume"),
            "volume_24hr": market_row.get("volume24hr"),
            "liquidity": market_row.get("liquidityNum") or market_row.get("liquidity"),
            "open_interest": market_row.get("openInterest"),
        }

    def _book_rows(
        self,
        snapshot: MarketSnapshot,
        market_row: dict[str, Any],
        displayed_prices: list[str],
    ) -> list[dict[str, Any]]:
        up_displayed_price, down_displayed_price = _displayed_prices_by_outcome(market_row, displayed_prices)
        return [
            self._book_row(snapshot, "Up", snapshot.yes, up_displayed_price if up_displayed_price is not None else ""),
            self._book_row(snapshot, "Down", snapshot.no, down_displayed_price if down_displayed_price is not None else ""),
        ]

    def _book_row(
        self,
        snapshot: MarketSnapshot,
        outcome: str,
        book: OutcomeBook,
        displayed_price: str,
    ) -> dict[str, Any]:
        top_bids = _levels(book.bids, reverse=True, top_levels=self.top_levels)
        top_asks = _levels(book.asks, reverse=False, top_levels=self.top_levels)
        ask_fee = taker_fee_per_share(book.best_ask, self.taker_fee_rate)
        bid_fee = taker_fee_per_share(book.best_bid, self.taker_fee_rate)
        return {
            "sample_id": self.sample_id,
            "recorded_at_utc": snapshot.recorded_at_utc,
            "recorded_ts": snapshot.recorded_ts,
            "source": SOURCE,
            "market_slug": snapshot.market_slug,
            "question": snapshot.question,
            "condition_id": snapshot.condition_id,
            "market_start_ts": snapshot.market_start_ts,
            "market_end_ts": snapshot.market_end_ts,
            "market_start_utc": _utc(snapshot.market_start_ts),
            "market_end_utc": _utc(snapshot.market_end_ts),
            "seconds_to_end": snapshot.seconds_to_end,
            "active": snapshot.active,
            "closed": snapshot.closed,
            "outcome": outcome,
            "token_id": book.token_id,
            "displayed_price": displayed_price,
            "best_bid_price": book.best_bid,
            "best_bid_size": book.best_bid_size,
            "best_ask_price": book.best_ask,
            "best_ask_size": book.best_ask_size,
            "mid_price": book.mid,
            "spread": book.spread,
            "taker_fee_rate": self.taker_fee_rate,
            "ask_taker_fee_per_share": ask_fee,
            "ask_taker_buy_cost_per_share": book.best_ask + ask_fee,
            "bid_taker_fee_per_share": bid_fee,
            "bid_taker_sell_proceeds_per_share": book.best_bid - bid_fee,
            "bid_levels": book.bid_levels,
            "ask_levels": book.ask_levels,
            "top_bids": json.dumps(top_bids, separators=(",", ":")),
            "top_asks": json.dumps(top_asks, separators=(",", ":")),
        }

    def _probability_row(
        self,
        snapshot: MarketSnapshot,
        market_row: dict[str, Any],
        displayed_prices: list[str],
    ) -> dict[str, Any]:
        gamma_up, gamma_down = _displayed_prices_by_outcome(market_row, displayed_prices)
        pair_metrics = two_leg_buy_metrics(snapshot.yes.best_ask, snapshot.no.best_ask, self.taker_fee_rate)
        maker_pair_bid_cost = snapshot.yes.best_bid + snapshot.no.best_bid
        clob_up_probability = _safe_div(snapshot.yes.mid, snapshot.yes.mid + snapshot.no.mid, default=0.5)
        if gamma_up is not None:
            up_probability = gamma_up
            source = "gamma_outcome_price"
        else:
            up_probability = clob_up_probability
            source = "clob_mid_normalized"
        return {
            "sample_id": self.sample_id,
            "recorded_at_utc": snapshot.recorded_at_utc,
            "recorded_ts": snapshot.recorded_ts,
            "source": SOURCE,
            "market_slug": snapshot.market_slug,
            "event_url": f"https://polymarket.com/event/{snapshot.market_slug}",
            "question": snapshot.question,
            "condition_id": snapshot.condition_id,
            "seconds_to_end": snapshot.seconds_to_end,
            "up_probability": up_probability,
            "up_probability_percent": up_probability * 100.0,
            "probability_source": source,
            "gamma_up_price": gamma_up,
            "gamma_down_price": gamma_down,
            "clob_up_mid": snapshot.yes.mid,
            "clob_down_mid": snapshot.no.mid,
            "clob_up_best_bid": snapshot.yes.best_bid,
            "clob_up_best_ask": snapshot.yes.best_ask,
            "clob_down_best_bid": snapshot.no.best_bid,
            "clob_down_best_ask": snapshot.no.best_ask,
            "taker_fee_rate": self.taker_fee_rate,
            "clob_up_ask_taker_fee_per_share": pair_metrics.yes_taker_fee_per_share,
            "clob_down_ask_taker_fee_per_share": pair_metrics.no_taker_fee_per_share,
            "clob_taker_pair_buy_cost_per_share": pair_metrics.taker_pair_cost_per_share,
            "clob_taker_pair_buy_edge_per_share": pair_metrics.taker_pair_edge_per_share,
            "clob_maker_pair_bid_cost_per_share": maker_pair_bid_cost,
            "clob_maker_pair_bid_edge_per_share": 1.0 - maker_pair_bid_cost,
        }

    def _btc_price_row(self, snapshot: MarketSnapshot, btc_price: BTCPrice) -> dict[str, Any]:
        return {
            "sample_id": self.sample_id,
            "recorded_at_utc": snapshot.recorded_at_utc,
            "recorded_ts": snapshot.recorded_ts,
            "source": btc_price.source,
            "price": btc_price.price,
        }

    def _btc_candle_rows(self, snapshot: MarketSnapshot, candles: list[BTCCandle]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for candle in candles:
            key = f"{self.btc_candle_granularity_seconds}|{candle.ts}"
            if key in self.seen_candles:
                continue
            self.seen_candles.add(key)
            rows.append(
                {
                    "sample_id": self.sample_id,
                    "recorded_at_utc": snapshot.recorded_at_utc,
                    "candle_ts": candle.ts,
                    "candle_time_utc": _utc(candle.ts),
                    "granularity_seconds": self.btc_candle_granularity_seconds,
                    "source": "coinbase",
                    "open": candle.open,
                    "high": candle.high,
                    "low": candle.low,
                    "close": candle.close,
                    "volume": candle.volume,
                }
            )
        return rows

    def _btc_candle_payload(self, candle: BTCCandle) -> dict[str, Any]:
        return {
            "candle_ts": candle.ts,
            "candle_time_utc": _utc(candle.ts),
            "granularity_seconds": self.btc_candle_granularity_seconds,
            "source": "coinbase",
            "open": candle.open,
            "high": candle.high,
            "low": candle.low,
            "close": candle.close,
            "volume": candle.volume,
        }

    def _official_settlement_row(
        self,
        snapshot: MarketSnapshot,
        market: LiveMarket,
        market_row: dict[str, Any],
        gamma_error: str | None,
    ) -> dict[str, Any]:
        outcomes = [str(item) for item in _json_list(market_row.get("outcomes"))]
        token_ids = [str(item) for item in _json_list(market_row.get("clobTokenIds"))]
        winner_raw = _first_value(
            market_row,
            "winningOutcome",
            "winning_outcome",
            "winning_side",
            "winner",
            "resolvedOutcome",
            "resolved_outcome",
            "resolution",
            "outcome",
        )
        winning_outcome = _normalized_outcome(winner_raw)
        winner_source = "gamma_winner_field" if _valid_winner_outcome(outcomes, winning_outcome) else ""
        if not winner_source:
            winning_outcome = ""
        winning_index = _first_value(
            market_row,
            "winningOutcomeIndex",
            "winning_outcome_index",
            "winnerIndex",
            "winner_index",
            "resolvedOutcomeIndex",
            "resolved_outcome_index",
        )
        winning_index_int = _parse_index(winning_index)
        if winning_index_int is not None:
            winner_source = winner_source or "gamma_winner_index"
        if winning_index_int is None and winning_outcome:
            winning_index_int = _outcome_index(outcomes, winning_outcome)
        if not winning_outcome and winning_index_int is not None and 0 <= winning_index_int < len(outcomes):
            winning_outcome = _normalized_outcome(outcomes[winning_index_int])
        elif not winning_outcome and winning_index_int == 0:
            winning_outcome = _normalized_outcome(market.yes_outcome)
        elif not winning_outcome and winning_index_int == 1:
            winning_outcome = _normalized_outcome(market.no_outcome)

        winning_token_id = _first_value(
            market_row,
            "winningTokenId",
            "winning_token_id",
            "winnerTokenId",
            "winner_token_id",
            "resolvedTokenId",
            "resolved_token_id",
        )
        if winning_token_id not in (None, ""):
            winner_source = winner_source or "gamma_winner_token"
        resolved = _bool_or_blank(_first_value(market_row, "resolved", "isResolved", "finalized", "isFinalized"))
        closed = _bool_or_blank(_first_value(market_row, "closed", "isClosed"))
        if winning_index_int is None and not winning_outcome and (resolved is True or closed is True):
            displayed_prices = [_float(item) for item in _json_list(market_row.get("outcomePrices"))]
            winning_index_int = _winning_index_from_prices(displayed_prices)
            if winning_index_int is not None and 0 <= winning_index_int < len(outcomes):
                winning_outcome = _normalized_outcome(outcomes[winning_index_int])
                winner_source = "gamma_final_outcome_price"
            elif winning_index_int == 0:
                winning_outcome = _normalized_outcome(market.yes_outcome)
                winner_source = "gamma_final_outcome_price"
            elif winning_index_int == 1:
                winning_outcome = _normalized_outcome(market.no_outcome)
                winner_source = "gamma_final_outcome_price"
        if winning_token_id in (None, "") and winning_index_int is not None and 0 <= winning_index_int < len(token_ids):
            winning_token_id = token_ids[winning_index_int]
        if winning_token_id in (None, "") and winning_outcome:
            lowered = winning_outcome.lower()
            if lowered == "up":
                winning_token_id = market.yes_token_id
            elif lowered == "down":
                winning_token_id = market.no_token_id

        archived = _bool_or_blank(_first_value(market_row, "archived", "isArchived"))
        official_settled = bool(winning_outcome or winning_token_id or resolved is True)
        if winning_outcome or winning_token_id:
            settlement_status = "resolved"
        elif resolved is True or snapshot.closed:
            settlement_status = "closed_without_winner"
        else:
            settlement_status = "open"

        resolution_time = _first_value(
            market_row,
            "resolvedTime",
            "resolved_time",
            "resolutionTime",
            "resolution_time",
            "resolutionTimestamp",
            "resolution_timestamp",
        )
        closed_time = _first_value(market_row, "closedTime", "closed_time", "closedAt", "closed_at")
        raw_keys = [
            "outcomes",
            "clobTokenIds",
            "outcomePrices",
            "winningOutcome",
            "winning_outcome",
            "winning_side",
            "winner",
            "resolvedOutcome",
            "resolved_outcome",
            "winningOutcomeIndex",
            "winningTokenId",
            "winnerTokenId",
            "resolvedTokenId",
            "resolved",
            "closed",
            "archived",
            "active",
            "acceptingOrders",
            "resolvedBy",
            "resolutionSource",
            "closedTime",
            "resolvedTime",
            "updatedAt",
        ]
        return {
            "sample_id": self.sample_id,
            "recorded_at_utc": snapshot.recorded_at_utc,
            "recorded_ts": snapshot.recorded_ts,
            "source": SOURCE,
            "source_url": f"{self.config.gamma_api_url.rstrip('/')}/markets?slug={snapshot.market_slug}",
            "market_slug": snapshot.market_slug,
            "event_url": f"https://polymarket.com/event/{snapshot.market_slug}",
            "question": snapshot.question,
            "condition_id": snapshot.condition_id,
            "market_start_ts": snapshot.market_start_ts,
            "market_end_ts": snapshot.market_end_ts,
            "market_end_utc": _utc(snapshot.market_end_ts),
            "seconds_to_end": snapshot.seconds_to_end,
            "active": snapshot.active,
            "closed": snapshot.closed,
            "archived": archived,
            "resolved": resolved,
            "official_settled": official_settled,
            "settlement_status": settlement_status,
            "winning_outcome": winning_outcome,
            "winning_outcome_index": winning_index_int if winning_index_int is not None else "",
            "winning_token_id": winning_token_id or "",
            "winner_raw": winner_raw or "",
            "winner_source": winner_source,
            "resolution_source": _first_value(market_row, "resolutionSource", "resolution_source", "settlementSource", "settlement_source")
            or "gamma_market",
            "resolved_by": _first_value(market_row, "resolvedBy", "resolved_by", "resolver") or "",
            "resolution_time": resolution_time or "",
            "resolution_time_utc": _utc_from_value(resolution_time),
            "closed_time": closed_time or "",
            "closed_time_utc": _utc_from_value(closed_time),
            "updated_at": _first_value(market_row, "updatedAt", "updated_at") or "",
            "fetch_error": gamma_error or "",
            "settlement_raw": _json_compact({key: market_row.get(key) for key in raw_keys if key in market_row}),
        }

    def _execution_status_row(
        self,
        snapshot: MarketSnapshot,
        market_row: dict[str, Any],
        trades: list[dict[str, Any]],
        *,
        gamma_error: str | None,
        btc_error: str | None,
        btc_candles_error: str | None,
        chainlink_error: str | None,
        trades_error: str | None,
    ) -> dict[str, Any]:
        accepting_orders = _bool_or_blank(_first_value(market_row, "acceptingOrders", "accepting_orders"))
        enable_order_book = _bool_or_blank(_first_value(market_row, "enableOrderBook", "enable_order_book"))
        funded = _bool_or_blank(_first_value(market_row, "funded", "isFunded"))
        ready = _bool_or_blank(_first_value(market_row, "ready", "isReady"))
        archived = _bool_or_blank(_first_value(market_row, "archived", "isArchived"))
        up_book_available = bool(snapshot.yes.bid_levels or snapshot.yes.ask_levels)
        down_book_available = bool(snapshot.no.bid_levels or snapshot.no.ask_levels)
        book_available = up_book_available and down_book_available
        book_has_depth = bool(
            snapshot.yes.bid_levels
            and snapshot.yes.ask_levels
            and snapshot.no.bid_levels
            and snapshot.no.ask_levels
        )
        if snapshot.closed or archived is True:
            execution_state = "closed"
        elif accepting_orders is False or enable_order_book is False:
            execution_state = "not_accepting_orders"
        elif not book_available:
            execution_state = "book_unavailable"
        elif book_has_depth:
            execution_state = "tradable"
        else:
            execution_state = "thin_book"
        pair_metrics = two_leg_buy_metrics(snapshot.yes.best_ask, snapshot.no.best_ask, self.taker_fee_rate)
        maker_pair_bid_cost = snapshot.yes.best_bid + snapshot.no.best_bid

        return {
            "sample_id": self.sample_id,
            "recorded_at_utc": snapshot.recorded_at_utc,
            "recorded_ts": snapshot.recorded_ts,
            "source": SOURCE,
            "market_slug": snapshot.market_slug,
            "event_url": f"https://polymarket.com/event/{snapshot.market_slug}",
            "question": snapshot.question,
            "condition_id": snapshot.condition_id,
            "active": snapshot.active,
            "closed": snapshot.closed,
            "archived": archived,
            "accepting_orders": accepting_orders,
            "enable_order_book": enable_order_book,
            "funded": funded,
            "ready": ready,
            "execution_state": execution_state,
            "book_available": book_available,
            "book_has_depth": book_has_depth,
            "up_book_available": up_book_available,
            "down_book_available": down_book_available,
            "up_bid_levels": snapshot.yes.bid_levels,
            "up_ask_levels": snapshot.yes.ask_levels,
            "down_bid_levels": snapshot.no.bid_levels,
            "down_ask_levels": snapshot.no.ask_levels,
            "up_best_bid": snapshot.yes.best_bid,
            "up_best_ask": snapshot.yes.best_ask,
            "down_best_bid": snapshot.no.best_bid,
            "down_best_ask": snapshot.no.best_ask,
            "taker_fee_rate": self.taker_fee_rate,
            "up_ask_taker_fee_per_share": pair_metrics.yes_taker_fee_per_share,
            "down_ask_taker_fee_per_share": pair_metrics.no_taker_fee_per_share,
            "up_bid_taker_sell_proceeds_per_share": taker_sell_proceeds_per_share(
                snapshot.yes.best_bid, self.taker_fee_rate
            ),
            "down_bid_taker_sell_proceeds_per_share": taker_sell_proceeds_per_share(
                snapshot.no.best_bid, self.taker_fee_rate
            ),
            "taker_pair_buy_cost_per_share": pair_metrics.taker_pair_cost_per_share,
            "taker_pair_buy_edge_per_share": pair_metrics.taker_pair_edge_per_share,
            "maker_pair_bid_cost_per_share": maker_pair_bid_cost,
            "maker_pair_bid_edge_per_share": 1.0 - maker_pair_bid_cost,
            "recent_trades_requested": self.include_trades,
            "recent_trades_available": bool(trades),
            "recent_trades_count": len(trades),
            "gamma_capture_ok": gamma_error is None,
            "btc_price_capture_ok": btc_error is None,
            "btc_candles_capture_ok": btc_candles_error is None,
            "chainlink_capture_ok": chainlink_error is None,
            "trades_capture_ok": trades_error is None,
            "gamma_error": gamma_error or "",
            "btc_error": btc_error or "",
            "btc_candles_error": btc_candles_error or "",
            "chainlink_error": chainlink_error or "",
            "trades_error": trades_error or "",
        }

    def _btc_external_price_row(
        self,
        snapshot: MarketSnapshot,
        btc_price_row: dict[str, Any] | None,
        chainlink_row: dict[str, Any] | None,
        *,
        btc_error: str | None,
        chainlink_error: str | None,
    ) -> dict[str, Any]:
        coinbase_price = _float(btc_price_row.get("price")) if btc_price_row is not None else None
        chainlink_price = _float(chainlink_row.get("price")) if chainlink_row is not None else None
        diff = chainlink_price - coinbase_price if coinbase_price is not None and chainlink_price is not None else None
        diff_percent = (
            _safe_div(diff, coinbase_price, default=0.0) * 100.0
            if diff is not None and coinbase_price not in (None, 0.0)
            else None
        )
        source_count = int(coinbase_price is not None) + int(chainlink_price is not None)
        if chainlink_price is not None:
            selected_price = chainlink_price
            selected_source = "chainlink_data_streams"
        elif coinbase_price is not None:
            selected_price = coinbase_price
            selected_source = str(btc_price_row.get("source") or "coinbase") if btc_price_row is not None else "coinbase"
        else:
            selected_price = ""
            selected_source = ""

        return {
            "sample_id": self.sample_id,
            "recorded_at_utc": snapshot.recorded_at_utc,
            "recorded_ts": snapshot.recorded_ts,
            "source": "btc_external_price_aggregated",
            "coinbase_source": btc_price_row.get("source") if btc_price_row is not None else "coinbase",
            "coinbase_price": coinbase_price if coinbase_price is not None else "",
            "coinbase_error": btc_error or "",
            "chainlink_source_url": chainlink_row.get("source_url") if chainlink_row is not None else "",
            "chainlink_feed_id": chainlink_row.get("feed_id") if chainlink_row is not None else "",
            "chainlink_api_feed_id": chainlink_row.get("api_feed_id") if chainlink_row is not None else "",
            "chainlink_price": chainlink_price if chainlink_price is not None else "",
            "chainlink_bid": chainlink_row.get("bid") if chainlink_row is not None else "",
            "chainlink_ask": chainlink_row.get("ask") if chainlink_row is not None else "",
            "chainlink_error": chainlink_error or "",
            "chainlink_coinbase_diff": diff if diff is not None else "",
            "chainlink_coinbase_diff_percent": diff_percent if diff_percent is not None else "",
            "external_price_source_count": source_count,
            "selected_external_price": selected_price,
            "selected_external_price_source": selected_source,
        }

    def _chainlink_row(self, snapshot: MarketSnapshot, report: ChainlinkBTCReport) -> dict[str, Any]:
        previous_price = self.last_chainlink_price
        estimated_change = report.price - previous_price if previous_price is not None else None
        estimated_change_percent = (
            _safe_div(estimated_change, previous_price, default=0.0) * 100.0
            if estimated_change is not None and previous_price not in (None, 0.0)
            else None
        )
        if estimated_change is None:
            direction = "unknown"
        elif abs(estimated_change) < 1e-12:
            direction = "flat"
        elif estimated_change > 0:
            direction = "up"
        else:
            direction = "down"
        bid_ask_spread = report.ask - report.bid
        return {
            "sample_id": self.sample_id,
            "recorded_at_utc": snapshot.recorded_at_utc,
            "recorded_ts": snapshot.recorded_ts,
            "source": "chainlink_data_streams",
            "source_url": report.source_url,
            "feed_id": report.feed_id,
            "api_feed_id": report.api_feed_id,
            "valid_from_timestamp": report.valid_from_timestamp,
            "observations_timestamp": report.observations_timestamp,
            "expires_at": report.expires_at,
            "price": report.price,
            "bid": report.bid,
            "ask": report.ask,
            "decimals": report.decimals,
            "price_raw": report.price_raw,
            "bid_raw": report.bid_raw,
            "ask_raw": report.ask_raw,
            "bid_ask_spread": bid_ask_spread,
            "bid_ask_spread_percent": _safe_div(bid_ask_spread, report.price, default=0.0) * 100.0,
            "previous_price": previous_price if previous_price is not None else "",
            "estimated_change": estimated_change if estimated_change is not None else "",
            "estimated_change_percent": estimated_change_percent if estimated_change_percent is not None else "",
            "estimated_direction": direction,
        }

    def _safe_btc_price(self) -> tuple[BTCPrice | None, str | None]:
        try:
            return self.btc_prices.latest(), None
        except Exception as exc:
            return None, str(exc)

    def _safe_btc_candles(self) -> tuple[list[BTCCandle], str | None]:
        try:
            return (
                self.btc_candles.latest(
                    granularity_seconds=self.btc_candle_granularity_seconds,
                    limit=self.btc_candle_limit,
                ),
                None,
            )
        except Exception as exc:
            return [], str(exc)

    def _safe_trades(self, market: LiveMarket) -> tuple[list[dict[str, Any]], str | None]:
        if not self.include_trades:
            return [], None
        try:
            return self._fetch_trades(market), None
        except Exception as exc:
            return [], str(exc)

    def _safe_chainlink_report(self) -> tuple[ChainlinkBTCReport | None, str | None]:
        try:
            return self.chainlink_btc.latest(), None
        except Exception as exc:
            return None, str(exc)

    def _trade_rows(self, snapshot: MarketSnapshot, trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for trade in trades:
            key = _trade_key(trade)
            if not key.strip("|") or key in self.seen_trades:
                continue
            self.seen_trades.add(key)
            trade_ts = _float(trade.get("timestamp"))
            rows.append(
                {
                    "sample_id": self.sample_id,
                    "recorded_at_utc": snapshot.recorded_at_utc,
                    "market_slug": snapshot.market_slug,
                    "condition_id": snapshot.condition_id,
                    "trade_timestamp": int(trade_ts) if trade_ts is not None else "",
                    "trade_time_utc": _utc(trade_ts) if trade_ts is not None else "",
                    "side": trade.get("side"),
                    "outcome": trade.get("outcome"),
                    "outcome_index": trade.get("outcomeIndex"),
                    "asset": trade.get("asset"),
                    "price": trade.get("price"),
                    "size": trade.get("size"),
                    "proxy_wallet": trade.get("proxyWallet"),
                    "transaction_hash": trade.get("transactionHash"),
                    "slug": trade.get("slug"),
                    "event_slug": trade.get("eventSlug"),
                    "name": trade.get("name"),
                    "pseudonym": trade.get("pseudonym"),
                }
            )
        return rows

    def _load_next_sample_id(self) -> int:
        path = self.paths.markets_csv
        if not path.exists() or path.stat().st_size == 0:
            return 1
        try:
            with path.open("r", encoding="utf-8", newline="") as f:
                rows = csv.DictReader(f)
                sample_ids = [int(row["sample_id"]) for row in rows if row.get("sample_id")]
        except Exception:
            return 1
        return (max(sample_ids) + 1) if sample_ids else 1

    def _load_seen_trades(self) -> set[str]:
        path = self.paths.trades_csv
        if not path.exists() or path.stat().st_size == 0:
            return set()
        seen: set[str] = set()
        try:
            with path.open("r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    seen.add(
                        "|".join(
                            str(row.get(key) or "")
                            for key in ("transaction_hash", "asset", "trade_timestamp", "side", "price", "size")
                        )
                    )
        except Exception:
            return set()
        return seen

    def _load_seen_candles(self) -> set[str]:
        path = self.paths.btc_candles_csv
        if not path.exists() or path.stat().st_size == 0:
            return set()
        seen: set[str] = set()
        try:
            with path.open("r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    granularity = row.get("granularity_seconds") or str(self.btc_candle_granularity_seconds)
                    candle_ts = row.get("candle_ts")
                    if candle_ts:
                        seen.add(f"{granularity}|{candle_ts}")
        except Exception:
            return set()
        return seen

    def _load_finalized_settlements(self) -> set[str]:
        path = self.paths.final_settlements_csv
        if not path.exists() or path.stat().st_size == 0:
            return set()
        seen: set[str] = set()
        try:
            with path.open("r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    for key in (row.get("condition_id"), row.get("market_slug")):
                        if key:
                            seen.add(key)
        except Exception:
            return set()
        return seen

    def _load_last_chainlink_price(self) -> float | None:
        path = self.paths.chainlink_btc_csv
        if not path.exists() or path.stat().st_size == 0:
            return None
        last_price: float | None = None
        try:
            with path.open("r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    price = _float(row.get("price"))
                    if price is not None:
                        last_price = price
        except Exception:
            return None
        return last_price
