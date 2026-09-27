from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from poly_capture.config import CaptureConfig
from poly_capture.http import get_json


BTC_5M_RE = re.compile(r"btc-updown-5m-(\d+)$")


@dataclass(frozen=True)
class LiveMarket:
    slug: str
    question: str
    condition_id: str
    market_start_ts: int
    market_end_ts: int
    yes_token_id: str
    no_token_id: str
    yes_outcome: str = "Up"
    no_outcome: str = "Down"
    active: bool = True
    closed: bool = False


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


def _market_times(slug: str, row: dict[str, Any]) -> tuple[int, int]:
    match = BTC_5M_RE.search(slug)
    if match:
        start_ts = int(match.group(1))
        return start_ts, start_ts + 300
    end_ts = int(float(row.get("endTimestamp") or row.get("end_ts") or time.time()))
    start_ts = int(float(row.get("startTimestamp") or row.get("start_ts") or end_ts - 300))
    return start_ts, end_ts


def _iso_ts(value: Any) -> int | None:
    if not value:
        return None
    text = str(value).replace("Z", "+00:00")
    try:
        return int(datetime.fromisoformat(text).timestamp())
    except ValueError:
        return None


def _find_up_down_indexes(outcomes: list[str]) -> tuple[int, int] | None:
    yes_idx: int | None = None
    no_idx: int | None = None
    for i, outcome in enumerate(outcomes):
        lowered = outcome.strip().lower()
        if lowered in {"up", "yes"}:
            yes_idx = i
        elif lowered in {"down", "no"}:
            no_idx = i
    if yes_idx is None or no_idx is None:
        return None
    return yes_idx, no_idx


def parse_live_market(row: dict[str, Any]) -> LiveMarket | None:
    slug = str(row.get("slug") or "")
    if not BTC_5M_RE.search(slug):
        return None
    outcomes = [str(item) for item in _json_list(row.get("outcomes"))]
    token_ids = [str(item) for item in _json_list(row.get("clobTokenIds"))]
    if len(token_ids) < 2:
        return None
    indexes = _find_up_down_indexes(outcomes)
    if indexes is None:
        return None
    yes_idx, no_idx = indexes
    start_ts, end_ts = _market_times(slug, row)
    return LiveMarket(
        slug=slug,
        question=str(row.get("question") or ""),
        condition_id=str(row.get("conditionId") or row.get("condition_id") or ""),
        market_start_ts=start_ts,
        market_end_ts=end_ts,
        yes_token_id=token_ids[yes_idx],
        no_token_id=token_ids[no_idx],
        yes_outcome=outcomes[yes_idx] if len(outcomes) > yes_idx else "Up",
        no_outcome=outcomes[no_idx] if len(outcomes) > no_idx else "Down",
        active=bool(row.get("active", True)),
        closed=bool(row.get("closed", False)),
    )


def parse_clob_condition_market(row: dict[str, Any], fallback_condition_id: str = "") -> LiveMarket | None:
    tokens_raw = row.get("tokens") or row.get("t") or []
    if not isinstance(tokens_raw, list) or len(tokens_raw) < 2:
        return None

    outcomes: list[str] = []
    token_ids: list[str] = []
    for token in tokens_raw:
        if not isinstance(token, dict):
            continue
        outcome = token.get("outcome") or token.get("o")
        token_id = token.get("token_id") or token.get("t")
        if outcome is None or token_id is None:
            continue
        outcomes.append(str(outcome))
        token_ids.append(str(token_id))
    if len(token_ids) < 2:
        return None

    indexes = _find_up_down_indexes(outcomes)
    if indexes is None:
        return None
    yes_idx, no_idx = indexes

    condition_id = str(row.get("condition_id") or row.get("c") or fallback_condition_id)
    slug = str(row.get("market_slug") or row.get("slug") or "")
    if BTC_5M_RE.search(slug):
        start_ts, end_ts = _market_times(slug, row)
    else:
        start_ts = (
            _iso_ts(row.get("game_start_time"))
            or _iso_ts(row.get("gst"))
            or _iso_ts(row.get("start_date_iso"))
            or int(time.time())
        )
        end_ts = _iso_ts(row.get("end_date_iso")) or start_ts + 300
    if not slug:
        slug = f"btc-updown-5m-{start_ts}"

    return LiveMarket(
        slug=slug,
        question=str(row.get("question") or f"BTC Up or Down 5m {condition_id}"),
        condition_id=condition_id,
        market_start_ts=start_ts,
        market_end_ts=end_ts,
        yes_token_id=token_ids[yes_idx],
        no_token_id=token_ids[no_idx],
        yes_outcome=outcomes[yes_idx],
        no_outcome=outcomes[no_idx],
        active=row.get("active") is not False,
        closed=bool(row.get("closed", False)),
    )


class MarketDiscovery:
    def __init__(self, config: CaptureConfig):
        self.config = config

    def find_btc_5m_market(self, now_ts: int | None = None, lookahead_windows: int = 3) -> LiveMarket:
        now_ts = int(time.time()) if now_ts is None else now_ts
        base_start = (now_ts // 300) * 300
        candidates = [base_start + 300 * offset for offset in range(0, lookahead_windows + 1)]
        candidates.append(base_start - 300)
        errors: list[str] = []
        for start_ts in candidates:
            slug = f"btc-updown-5m-{start_ts}"
            try:
                rows = self._markets_by_slug(slug)
            except Exception as exc:
                errors.append(f"{slug}: {exc}")
                continue
            for row in rows:
                market = parse_live_market(row)
                if market and not market.closed:
                    return market
        suffix = f"; errors: {' | '.join(errors)}" if errors else ""
        raise LookupError(f"No active BTC 5m market found from Gamma API candidates{suffix}")

    def find_by_condition_id(self, condition_id: str) -> LiveMarket:
        normalized = condition_id.strip()
        if not re.fullmatch(r"0x[0-9a-fA-F]{64}", normalized):
            raise ValueError("condition_id must look like 0x followed by 64 hex characters")
        row = self._clob_market_by_condition_id(normalized)
        market = parse_clob_condition_market(row, fallback_condition_id=normalized)
        if market is None:
            raise LookupError(
                "Condition ID resolved, but it is not a BTC Up/Down style binary market or token IDs are missing"
            )
        return market

    def _clob_market_by_condition_id(self, condition_id: str) -> dict[str, Any]:
        url = f"{self.config.clob_api_url.rstrip('/')}/clob-markets/{condition_id}"
        payload = get_json(
            url,
            timeout=self.config.http_timeout_seconds,
            proxy=self.config.https_proxy,
            retries=self.config.http_retries,
            retry_delay_seconds=self.config.http_retry_delay_seconds,
        )
        if not isinstance(payload, dict):
            raise LookupError(f"CLOB market lookup returned unexpected data for {condition_id}")
        return payload

    def _markets_by_slug(self, slug: str) -> list[dict[str, Any]]:
        errors: list[str] = []
        for path in ("markets", "events"):
            url = f"{self.config.gamma_api_url.rstrip('/')}/{path}"
            try:
                payload = get_json(
                    url,
                    params={"slug": slug},
                    timeout=self.config.http_timeout_seconds,
                    proxy=self.config.https_proxy,
                    retries=self.config.http_retries,
                    retry_delay_seconds=self.config.http_retry_delay_seconds,
                )
            except Exception as exc:
                errors.append(f"{path}: {exc}")
                continue
            rows = self._extract_market_rows(payload)
            if rows:
                return rows
        if errors:
            raise LookupError("; ".join(errors))
        return []

    def _extract_market_rows(self, payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            rows: list[dict[str, Any]] = []
            for item in payload:
                if not isinstance(item, dict):
                    continue
                markets = item.get("markets")
                if isinstance(markets, list):
                    rows.extend(row for row in markets if isinstance(row, dict))
                else:
                    rows.append(item)
            return rows
        if isinstance(payload, dict):
            markets = payload.get("markets")
            if isinstance(markets, list):
                return [row for row in markets if isinstance(row, dict)]
            for key in ("data", "value"):
                rows = payload.get(key)
                if isinstance(rows, list):
                    return self._extract_market_rows(rows)
        return []
