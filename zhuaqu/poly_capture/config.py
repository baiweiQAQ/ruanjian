from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from poly_capture.fees import DEFAULT_TAKER_FEE_RATE, validate_fee_rate


ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = ROOT.parent


@dataclass(frozen=True)
class CaptureConfig:
    gamma_api_url: str = "https://gamma-api.polymarket.com"
    data_api_url: str = "https://data-api.polymarket.com"
    clob_api_url: str = "https://clob.polymarket.com"
    http_timeout_seconds: float = 8.0
    http_retries: int = 2
    http_retry_delay_seconds: float = 0.25
    https_proxy: str = ""
    coinbase_ticker_url: str = "https://api.exchange.coinbase.com/products/BTC-USD/ticker"
    condition_id: str = ""
    chainlink_streams_api_url: str = "https://api.dataengine.chain.link"
    chainlink_streams_api_key: str = ""
    chainlink_streams_api_secret: str = ""
    chainlink_btc_feed_id: str = ""
    chainlink_price_decimals: int = 18
    taker_fee_rate: float = DEFAULT_TAKER_FEE_RATE


def load_capture_config_from_env() -> CaptureConfig:
    def f(name: str, default: float) -> float:
        value = os.getenv(name)
        return default if value is None or value == "" else float(value)

    def s(name: str, default: str) -> str:
        value = os.getenv(name)
        return default if value is None or value == "" else value

    return CaptureConfig(
        gamma_api_url=s("POLY_GAMMA_API_URL", CaptureConfig.gamma_api_url),
        data_api_url=s("POLY_DATA_API_URL", CaptureConfig.data_api_url),
        clob_api_url=s("POLY_CLOB_API_URL", CaptureConfig.clob_api_url),
        http_timeout_seconds=f("POLY_HTTP_TIMEOUT_SECONDS", CaptureConfig.http_timeout_seconds),
        http_retries=int(f("POLY_HTTP_RETRIES", CaptureConfig.http_retries)),
        http_retry_delay_seconds=f("POLY_HTTP_RETRY_DELAY_SECONDS", CaptureConfig.http_retry_delay_seconds),
        https_proxy=s("POLY_HTTPS_PROXY", CaptureConfig.https_proxy),
        coinbase_ticker_url=s("POLY_COINBASE_TICKER_URL", CaptureConfig.coinbase_ticker_url),
        condition_id=s("POLY_CONDITION_ID", CaptureConfig.condition_id),
        chainlink_streams_api_url=s("POLY_CHAINLINK_STREAMS_API_URL", CaptureConfig.chainlink_streams_api_url),
        chainlink_streams_api_key=s("POLY_CHAINLINK_STREAMS_API_KEY", CaptureConfig.chainlink_streams_api_key),
        chainlink_streams_api_secret=s("POLY_CHAINLINK_STREAMS_API_SECRET", CaptureConfig.chainlink_streams_api_secret),
        chainlink_btc_feed_id=s("POLY_CHAINLINK_BTC_FEED_ID", CaptureConfig.chainlink_btc_feed_id),
        chainlink_price_decimals=int(f("POLY_CHAINLINK_PRICE_DECIMALS", CaptureConfig.chainlink_price_decimals)),
        taker_fee_rate=validate_fee_rate(f("POLY_TAKER_FEE_RATE", CaptureConfig.taker_fee_rate)),
    )


def capture_config_from_object(config: Any) -> CaptureConfig:
    """Adapt the legacy TradingConfig shape without importing the trading package."""
    return CaptureConfig(
        gamma_api_url=str(getattr(config, "gamma_api_url", CaptureConfig.gamma_api_url)),
        data_api_url=str(getattr(config, "data_api_url", CaptureConfig.data_api_url)),
        clob_api_url=str(getattr(config, "clob_api_url", CaptureConfig.clob_api_url)),
        http_timeout_seconds=float(getattr(config, "http_timeout_seconds", CaptureConfig.http_timeout_seconds)),
        http_retries=int(getattr(config, "http_retries", CaptureConfig.http_retries)),
        http_retry_delay_seconds=float(
            getattr(config, "http_retry_delay_seconds", CaptureConfig.http_retry_delay_seconds)
        ),
        https_proxy=str(getattr(config, "https_proxy", CaptureConfig.https_proxy)),
        coinbase_ticker_url=str(getattr(config, "coinbase_ticker_url", CaptureConfig.coinbase_ticker_url)),
        condition_id=str(getattr(config, "condition_id", CaptureConfig.condition_id)),
        chainlink_streams_api_url=str(
            getattr(config, "chainlink_streams_api_url", CaptureConfig.chainlink_streams_api_url)
        ),
        chainlink_streams_api_key=str(
            getattr(config, "chainlink_streams_api_key", CaptureConfig.chainlink_streams_api_key)
        ),
        chainlink_streams_api_secret=str(
            getattr(config, "chainlink_streams_api_secret", CaptureConfig.chainlink_streams_api_secret)
        ),
        chainlink_btc_feed_id=str(getattr(config, "chainlink_btc_feed_id", CaptureConfig.chainlink_btc_feed_id)),
        chainlink_price_decimals=int(
            getattr(config, "chainlink_price_decimals", CaptureConfig.chainlink_price_decimals)
        ),
        taker_fee_rate=validate_fee_rate(float(getattr(config, "taker_fee_rate", CaptureConfig.taker_fee_rate))),
    )
