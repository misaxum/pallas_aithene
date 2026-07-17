import asyncio
import logging

import httpx

from ..config import settings

log = logging.getLogger("indexing.fetch")

FILTER_LISTE_ID = 101


async def _request_with_retries(client: httpx.AsyncClient, method: str, url: str, timeout: float | None = None, **kwargs):
    last_exc: Exception | None = None
    timeout = timeout if timeout is not None else settings.index_timeout_s
    for attempt in range(1, settings.index_retries + 1):
        try:
            resp = await client.request(method, url, timeout=timeout, **kwargs)
            if resp.status_code == 200:
                return resp
            if resp.status_code in (429, 502, 503, 504):
                raise httpx.HTTPStatusError(
                    f"retryable status {resp.status_code}", request=resp.request, response=resp
                )
            resp.raise_for_status()
            return resp
        except (httpx.HTTPError, httpx.TimeoutException) as exc:
            last_exc = exc
            if attempt < settings.index_retries:
                backoff = 0.5 * (2 ** (attempt - 1))
                log.warning("request failed (attempt %s/%s) %s: %s — retrying in %.1fs",
                            attempt, settings.index_retries, url, exc, backoff)
                await asyncio.sleep(backoff)
    assert last_exc is not None
    raise last_exc


async def fetch_filter_all(client: httpx.AsyncClient, gp_codes: list[str] | None, nrbr: list[str]) -> dict:
    """Fetches every matching row in a single request via showAll=true,
    instead of paging through ~pagesize=100 chunks. The filter API happily
    returns everything (tens of thousands of rows, several MB of JSON) in one
    response — one respectful request beats hundreds of small ones.

    gp_codes=None (or empty) omits GP_CODE from the request body entirely,
    which the filter API treats as "no restriction on legislative period" —
    i.e. every GP that matches NRBR."""
    url = f"{settings.parliament_base_url}/Filter/api/filter/data/{FILTER_LISTE_ID}?js=eval&showAll=true"
    body: dict = {"NRBR": nrbr}
    if gp_codes:
        body["GP_CODE"] = gp_codes
    resp = await _request_with_retries(
        client,
        "POST",
        url,
        json=body,
        headers={"content-type": "application/json"},
        timeout=settings.index_showall_timeout_s,
    )
    return resp.json()


async def fetch_detail(client: httpx.AsyncClient, url_path: str) -> dict | None:
    url = f"{settings.parliament_base_url}{url_path}?json=true"
    try:
        resp = await _request_with_retries(client, "GET", url)
    except (httpx.HTTPError, httpx.TimeoutException) as exc:
        log.error("giving up on detail fetch %s: %s", url_path, exc)
        return None
    try:
        return resp.json()
    except ValueError:
        log.error("non-JSON detail response for %s", url_path)
        return None


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={
            "User-Agent": settings.user_agent,
            "Accept": "*/*",
            "Accept-Language": "de,en-US;q=0.7,en;q=0.3",
        },
        follow_redirects=True,
    )
