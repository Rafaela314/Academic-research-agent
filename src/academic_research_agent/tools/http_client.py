"""Shared HTTP helpers for OpenAlex and Crossref."""

from __future__ import annotations

import httpx

DEFAULT_TIMEOUT = httpx.Timeout(30.0, connect=10.0)
MAX_RETRIES = 2


def build_client(*, mailto: str, app_name: str = "academic-research-agent") -> httpx.Client:
    """Create a client with polite User-Agent and standard timeouts."""
    user_agent = f"{app_name}/0.1 (mailto:{mailto})"
    return httpx.Client(
        timeout=DEFAULT_TIMEOUT,
        headers={"User-Agent": user_agent},
        follow_redirects=True,
    )


def get_json(
    client: httpx.Client,
    url: str,
    *,
    params: dict | None = None,
    max_retries: int = MAX_RETRIES,
) -> dict:
    """GET JSON with simple retries on transient failures."""
    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            response = client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError(f"Expected JSON object from {url}")
            return data
        except (httpx.HTTPError, ValueError) as exc:
            last_error = exc
            if attempt >= max_retries:
                break
    assert last_error is not None
    raise last_error
