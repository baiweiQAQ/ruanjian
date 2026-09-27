from __future__ import annotations

from dataclasses import dataclass

from poly_capture.config import CaptureConfig
from poly_capture.http import get_json


@dataclass(frozen=True)
class BTCPrice:
    source: str
    price: float


@dataclass(frozen=True)
class BTCCandle:
    ts: int
    open: float
    high: float
    low: float
    close: float
    volume: float


class CoinbaseBTCFeed:
    def __init__(self, config: CaptureConfig):
        self.config = config
        self.url = getattr(config, "coinbase_ticker_url", CaptureConfig.coinbase_ticker_url)

    def latest(self) -> BTCPrice:
        payload = get_json(
            self.url,
            timeout=self.config.http_timeout_seconds,
            proxy=self.config.https_proxy,
            retries=self.config.http_retries,
            retry_delay_seconds=self.config.http_retry_delay_seconds,
        )
        price = float(payload["price"])
        return BTCPrice(source="coinbase", price=price)


class CoinbaseBTCCandleFeed:
    def __init__(self, config: CaptureConfig):
        self.config = config
        self.url = "https://api.exchange.coinbase.com/products/BTC-USD/candles"

    def latest(self, granularity_seconds: int = 60, limit: int = 120) -> list[BTCCandle]:
        payload = get_json(
            self.url,
            params={"granularity": int(granularity_seconds)},
            timeout=self.config.http_timeout_seconds,
            proxy=self.config.https_proxy,
            retries=self.config.http_retries,
            retry_delay_seconds=self.config.http_retry_delay_seconds,
        )
        if not isinstance(payload, list):
            return []
        candles: list[BTCCandle] = []
        for row in payload:
            if not isinstance(row, list) or len(row) < 6:
                continue
            ts, low, high, open_price, close, volume = row[:6]
            candles.append(
                BTCCandle(
                    ts=int(float(ts)),
                    open=float(open_price),
                    high=float(high),
                    low=float(low),
                    close=float(close),
                    volume=float(volume),
                )
            )
        candles.sort(key=lambda item: item.ts)
        return candles[-min(300, max(1, int(limit))) :]
