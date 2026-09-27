from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from typing import Any


class HttpJsonError(RuntimeError):
    pass


def _read_response(request: urllib.request.Request, timeout: float, proxy: str) -> str:
    if proxy:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
        with opener.open(request, timeout=timeout) as response:
            return response.read().decode("utf-8")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8")


def _request_json(
    label: str,
    request: urllib.request.Request,
    timeout: float,
    proxy: str,
    retries: int,
    retry_delay_seconds: float,
) -> Any:
    attempts = max(0, int(retries)) + 1
    delay = max(0.0, float(retry_delay_seconds))
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            data = _read_response(request, timeout=timeout, proxy=proxy)
            return json.loads(data)
        except json.JSONDecodeError as exc:
            last_error = exc
            error_kind = "returned non-JSON data"
        except Exception as exc:
            last_error = exc
            error_kind = f"failed: {exc}"
        if attempt < attempts - 1 and delay > 0:
            time.sleep(delay * (attempt + 1))
    if isinstance(last_error, json.JSONDecodeError):
        raise HttpJsonError(f"{label} returned non-JSON data after {attempts} attempt(s)") from last_error
    raise HttpJsonError(f"{label} {error_kind} after {attempts} attempt(s)") from last_error


def get_json(
    url: str,
    params: dict[str, Any] | None = None,
    timeout: float = 8.0,
    proxy: str = "",
    headers: dict[str, str] | None = None,
    retries: int = 2,
    retry_delay_seconds: float = 0.25,
) -> Any:
    if params:
        query = urllib.parse.urlencode(params)
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}{query}"
    request_headers = {"User-Agent": "poly-bot-research/0.1"}
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(url, headers=request_headers)
    return _request_json(
        f"GET {url}",
        request,
        timeout=timeout,
        proxy=proxy,
        retries=retries,
        retry_delay_seconds=retry_delay_seconds,
    )


def post_json(
    url: str,
    payload: Any,
    timeout: float = 8.0,
    proxy: str = "",
    headers: dict[str, str] | None = None,
    retries: int = 2,
    retry_delay_seconds: float = 0.25,
) -> Any:
    body = json.dumps(payload).encode("utf-8")
    request_headers = {"User-Agent": "poly-bot-research/0.1", "Content-Type": "application/json"}
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(
        url,
        data=body,
        headers=request_headers,
        method="POST",
    )
    return _request_json(
        f"POST {url}",
        request,
        timeout=timeout,
        proxy=proxy,
        retries=retries,
        retry_delay_seconds=retry_delay_seconds,
    )
