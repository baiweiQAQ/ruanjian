from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from poly_capture.fees import DEFAULT_TAKER_FEE_RATE, taker_fee_per_share, two_leg_buy_metrics


class Outcome(str, Enum):
    YES = "YES"
    NO = "NO"

    @classmethod
    def from_polymarket(cls, value: str) -> "Outcome":
        text = value.strip().lower()
        if text in {"yes", "up"}:
            return cls.YES
        if text in {"no", "down"}:
            return cls.NO
        raise ValueError(f"Unsupported outcome: {value!r}")


@dataclass(frozen=True)
class OrderBookSide:
    price: float
    size: float


@dataclass(frozen=True)
class OutcomeBook:
    outcome: Outcome
    token_id: str
    best_bid: float
    best_bid_size: float
    best_ask: float
    best_ask_size: float
    mid: float
    spread: float
    bid_levels: int
    ask_levels: int
    bids: tuple[OrderBookSide, ...] = ()
    asks: tuple[OrderBookSide, ...] = ()


@dataclass(frozen=True)
class MarketSnapshot:
    sample_id: int
    recorded_ts: int
    recorded_at_utc: str
    market_slug: str
    question: str
    condition_id: str
    market_start_ts: int
    market_end_ts: int
    active: bool
    closed: bool
    winning_outcome: Outcome | None
    yes: OutcomeBook
    no: OutcomeBook

    @property
    def elapsed_seconds(self) -> int:
        return max(0, int(self.recorded_ts - self.market_start_ts))

    @property
    def seconds_to_end(self) -> int:
        return max(0, int(self.market_end_ts - self.recorded_ts))

    @property
    def yes_ask_no_ask(self) -> float:
        return self.yes.best_ask + self.no.best_ask

    @property
    def yes_bid_no_bid(self) -> float:
        return self.yes.best_bid + self.no.best_bid

    def taker_pair_cost(self, fee_rate: float = DEFAULT_TAKER_FEE_RATE) -> float:
        return two_leg_buy_metrics(self.yes.best_ask, self.no.best_ask, fee_rate).taker_pair_cost_per_share

    def taker_pair_edge(self, fee_rate: float = DEFAULT_TAKER_FEE_RATE) -> float:
        return 1.0 - self.taker_pair_cost(fee_rate)

    def maker_pair_cost(self) -> float:
        return self.yes.best_bid + self.no.best_bid

    def maker_pair_edge(self) -> float:
        return 1.0 - self.maker_pair_cost()

    def taker_fee_for(self, outcome: Outcome, fee_rate: float = DEFAULT_TAKER_FEE_RATE) -> float:
        return taker_fee_per_share(self.book_for(outcome).best_ask, fee_rate)

    def book_for(self, outcome: Outcome) -> OutcomeBook:
        return self.yes if outcome == Outcome.YES else self.no
