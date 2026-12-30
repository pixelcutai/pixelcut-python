from __future__ import annotations

import random
import time
from typing import Any

import httpx

from ._errors import PixelcutError

MAX_DELAY = 30.0


def send(
    http: httpx.Client,
    method: str,
    url: str,
    *,
    max_retries: int,
    repeatable: bool,
    **kwargs: Any,
) -> httpx.Response:
    """Send a request and raise PixelcutError unless it succeeds.

    Rate limits are always retried. Server and network errors are retried only when
    ``repeatable``, because repeating an edit could be billed twice.
    """
    attempt = 0
    while True:
        try:
            response = http.request(method, url, **kwargs)
        except httpx.TransportError as error:
            if repeatable and attempt < max_retries:
                time.sleep(_backoff(attempt))
                attempt += 1
                continue
            if isinstance(error, httpx.TimeoutException):
                raise PixelcutError("The request timed out", "timeout") from error
            raise PixelcutError("Could not reach Pixelcut", "connection_error") from error

        if response.is_success:
            return response
        retry = response.status_code == 429 or (repeatable and response.status_code >= 500)
        if not retry or attempt >= max_retries:
            raise _to_error(response)
        time.sleep(min(MAX_DELAY, max(_retry_after(response), _backoff(attempt))))
        attempt += 1


def _backoff(attempt: int) -> float:
    return 0.5 * 2.0**attempt + random.random() * 0.25


def _retry_after(response: httpx.Response) -> float:
    try:
        return float(response.headers.get("Retry-After", 0))
    except ValueError:
        return 0


def _to_error(response: httpx.Response) -> PixelcutError:
    status = response.status_code
    if status == 429:
        return PixelcutError("Rate limit exceeded", "rate_limited", status=status)
    try:
        body = response.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        body = {}
    return PixelcutError(
        str(body.get("error") or f"Request failed with status {status}"),
        str(body.get("error_code") or "unexpected_response"),
        status=status,
    )
