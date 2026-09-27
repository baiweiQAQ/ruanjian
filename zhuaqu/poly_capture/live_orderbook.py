from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

from poly_capture.config import CaptureConfig
from poly_capture.http import HttpJsonError, get_json, post_json
from poly_capture.market_discovery import LiveMarket
from poly_capture.models import MarketSnapshot, OrderBookSide, Outcome, OutcomeBook


def _float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _levels(rows: Any) -> tuple[OrderBookSide, ...]:
    if not isinstance(rows, list):
        return ()
    levels: list[OrderBookSide] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        levels.append(OrderBookSide(price=_float(row.get("price")), size=_float(row.get("size"))))
    return tuple(levels)


def _best_bid(levels: tuple[OrderBookSide, ...]) -> OrderBookSide:
    if not levels:
        return OrderBookSide(price=0.0, size=0.0)
    return max(levels, key=lambda level: level.price)


def _best_ask(levels: tuple[OrderBookSide, ...]) -> OrderBookSide:
    if not levels:
        return OrderBookSide(price=1.0, size=0.0)
    return min(levels, key=lambda level: level.price)


class LiveOrderBookClient:
    def __init__(self, config: CaptureConfig):
        self.config = config

    def fetch_outcome_book(self, token_id: str, outcome: Outcome) -> OutcomeBook:
        payload = self._fetch_book_payload(token_id)
        bids = _levels(payload.get("bids") if isinstance(payload, dict) else [])
        asks = _levels(payload.get("asks") if isinstance(payload, dict) else [])
        best_bid = _best_bid(bids)
        best_ask = _best_ask(asks)
        mid = (best_bid.price + best_ask.price) / 2 if best_bid.price > 0 and best_ask.price < 1 else max(best_bid.price, 1 - best_ask.price)
        return OutcomeBook(
            outcome=outcome,
            token_id=token_id,
            best_bid=best_bid.price,
            best_bid_size=best_bid.size,
            best_ask=best_ask.price,
            best_ask_size=best_ask.size,
            mid=mid,
            spread=max(0.0, best_ask.price - best_bid.price),
            bid_levels=len(bids),
            ask_levels=len(asks),
            bids=bids,
            asks=asks,
        )

    def _fetch_book_payload(self, token_id: str) -> dict[str, Any]:
        base = self.config.clob_api_url.rstrip("/")
        try:
            payload = get_json(
                f"{base}/book",
                params={"token_id": token_id},
                timeout=self.config.http_timeout_seconds,
                proxy=self.config.https_proxy,
                retries=self.config.http_retries,
                retry_delay_seconds=self.config.http_retry_delay_seconds,
            )
            if isinstance(payload, dict):
                return payload
        except HttpJsonError:
            pass

        payload = post_json(
            f"{base}/books",
            payload=[{"token_id": token_id}],
            timeout=self.config.http_timeout_seconds,
            proxy=self.config.https_proxy,
            retries=self.config.http_retries,
            retry_delay_seconds=self.config.http_retry_delay_seconds,
        )
        if isinstance(payload, list) and payload and isinstance(payload[0], dict):
            return payload[0]
        raise HttpJsonError(f"No order book returned from CLOB for token_id={token_id}")

    def fetch_snapshot(self, market: LiveMarket) -> MarketSnapshot:
        now_ts = int(time.time())
        yes = self.fetch_outcome_book(market.yes_token_id, Outcome.YES)
        no = self.fetch_outcome_book(market.no_token_id, Outcome.NO)
        return MarketSnapshot(
            sample_id=now_ts,
            recorded_ts=now_ts,
            recorded_at_utc=datetime.now(timezone.utc).isoformat(),
            market_slug=market.slug,
            question=market.question,
            condition_id=market.condition_id,
            market_start_ts=market.market_start_ts,
            market_end_ts=market.market_end_ts,
            active=market.active,
            closed=market.closed,
            winning_outcome=None,
            yes=yes,
            no=no,
        )
