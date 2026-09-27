from __future__ import annotations

import base64
import hashlib
import hmac
import time
import urllib.parse
from dataclasses import dataclass
from typing import Any

from poly_capture.config import CaptureConfig
from poly_capture.http import get_json


CHAINLINK_STREAM_PAGE_URL = "https://data.chain.link/streams/btc-usd-cexprice-streams"
EMPTY_BODY_SHA256 = hashlib.sha256(b"").hexdigest()


class ChainlinkStreamError(RuntimeError):
    pass


@dataclass(frozen=True)
class ChainlinkBTCReport:
    feed_id: str
    api_feed_id: str
    valid_from_timestamp: int
    observations_timestamp: int
    expires_at: int
    native_fee_raw: int
    link_fee_raw: int
    price_raw: int
    bid_raw: int
    ask_raw: int
    price: float
    bid: float
    ask: float
    decimals: int
    source_url: str = CHAINLINK_STREAM_PAGE_URL


def _encoded_bytes(value: Any) -> bytes:
    if isinstance(value, bytes):
        return value
    if isinstance(value, bytearray):
        return bytes(value)
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("0x"):
            return bytes.fromhex(text[2:])
        try:
            return bytes.fromhex(text)
        except ValueError:
            try:
                return base64.b64decode(text, validate=True)
            except Exception as exc:
                raise ChainlinkStreamError("fullReport is neither hex nor base64") from exc
    raise ChainlinkStreamError(f"Unsupported fullReport type: {type(value).__name__}")


def _word(data: bytes, offset: int) -> bytes:
    end = offset + 32
    if offset < 0 or end > len(data):
        raise ChainlinkStreamError("Report data is shorter than expected")
    return data[offset:end]


def _uint_word(data: bytes, offset: int) -> int:
    return int.from_bytes(_word(data, offset), byteorder="big", signed=False)


def _int_word(data: bytes, offset: int) -> int:
    value = _uint_word(data, offset)
    return value - (1 << 256) if value >= (1 << 255) else value


def _abi_bytes_at(data: bytes, offset: int) -> bytes:
    length = _uint_word(data, offset)
    start = offset + 32
    end = start + length
    if end > len(data):
        raise ChainlinkStreamError("Dynamic bytes field exceeds report length")
    return data[start:end]


def _scale(raw: int, decimals: int) -> float:
    return raw / float(10**decimals)


def decode_chainlink_v3_full_report(full_report: Any, decimals: int = 18) -> ChainlinkBTCReport:
    data = _encoded_bytes(full_report)
    if data[:2] == b"\x00\x03":
        return decode_chainlink_v3_report_blob(data, decimals=decimals, api_feed_id="")

    if len(data) < 7 * 32:
        raise ChainlinkStreamError("fullReport is too short to decode as a Chainlink report envelope")
    report_blob_offset = _uint_word(data, 3 * 32)
    report_blob = _abi_bytes_at(data, report_blob_offset)
    return decode_chainlink_v3_report_blob(report_blob, decimals=decimals, api_feed_id="")


def decode_chainlink_v3_report_blob(blob: bytes, decimals: int = 18, api_feed_id: str = "") -> ChainlinkBTCReport:
    if len(blob) < 9 * 32:
        raise ChainlinkStreamError("Chainlink v3 report blob is too short")
    feed_id = "0x" + _word(blob, 0).hex()
    if not feed_id.startswith("0x0003"):
        raise ChainlinkStreamError(f"Unsupported Chainlink report schema in feed ID: {feed_id[:10]}")
    valid_from = _uint_word(blob, 1 * 32)
    observed_at = _uint_word(blob, 2 * 32)
    native_fee = _uint_word(blob, 3 * 32)
    link_fee = _uint_word(blob, 4 * 32)
    expires_at = _uint_word(blob, 5 * 32)
    price_raw = _int_word(blob, 6 * 32)
    bid_raw = _int_word(blob, 7 * 32)
    ask_raw = _int_word(blob, 8 * 32)
    return ChainlinkBTCReport(
        feed_id=feed_id,
        api_feed_id=api_feed_id,
        valid_from_timestamp=valid_from,
        observations_timestamp=observed_at,
        expires_at=expires_at,
        native_fee_raw=native_fee,
        link_fee_raw=link_fee,
        price_raw=price_raw,
        bid_raw=bid_raw,
        ask_raw=ask_raw,
        price=_scale(price_raw, decimals),
        bid=_scale(bid_raw, decimals),
        ask=_scale(ask_raw, decimals),
        decimals=decimals,
    )


class ChainlinkDataStreamsBTCFeed:
    def __init__(self, config: CaptureConfig):
        self.config = config

    @property
    def enabled(self) -> bool:
        return bool(
            self.config.chainlink_streams_api_key
            and self.config.chainlink_streams_api_secret
            and self.config.chainlink_btc_feed_id
        )

    def latest(self) -> ChainlinkBTCReport:
        if not self.enabled:
            raise ChainlinkStreamError(
                "Set POLY_CHAINLINK_STREAMS_API_KEY, POLY_CHAINLINK_STREAMS_API_SECRET, "
                "and POLY_CHAINLINK_BTC_FEED_ID to capture Chainlink BTC Data Streams"
            )
        feed_id = self.config.chainlink_btc_feed_id.strip()
        query = urllib.parse.urlencode({"feedID": feed_id})
        full_path = f"/api/v1/reports/latest?{query}"
        url = f"{self.config.chainlink_streams_api_url.rstrip('/')}{full_path}"
        payload = get_json(
            url,
            timeout=self.config.http_timeout_seconds,
            proxy=self.config.https_proxy,
            headers=self._auth_headers("GET", full_path, b""),
            retries=self.config.http_retries,
            retry_delay_seconds=self.config.http_retry_delay_seconds,
        )
        if not isinstance(payload, dict):
            raise ChainlinkStreamError("Chainlink latest report response is not a JSON object")
        report = payload.get("report") if isinstance(payload.get("report"), dict) else payload
        if not isinstance(report, dict) or "fullReport" not in report:
            raise ChainlinkStreamError("Chainlink latest report response is missing report.fullReport")
        decoded = decode_chainlink_v3_full_report(
            report["fullReport"],
            decimals=self.config.chainlink_price_decimals,
        )
        return ChainlinkBTCReport(
            **{
                **decoded.__dict__,
                "api_feed_id": str(report.get("feedID") or feed_id),
            }
        )

    def _auth_headers(
        self,
        method: str,
        full_path: str,
        body: bytes,
        timestamp_ms: str | None = None,
    ) -> dict[str, str]:
        timestamp = timestamp_ms or str(int(time.time() * 1000))
        body_hash = hashlib.sha256(body).hexdigest()
        api_key = self.config.chainlink_streams_api_key
        to_sign = f"{method.upper()} {full_path} {body_hash} {api_key} {timestamp}"
        signature = hmac.new(
            self.config.chainlink_streams_api_secret.encode("utf-8"),
            to_sign.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return {
            "Authorization": api_key,
            "X-Authorization-Timestamp": timestamp,
            "X-Authorization-Signature-SHA256": signature,
        }
