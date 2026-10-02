"""Browser fingerprint capture and replay helper for transport strategies.

Google's WAF correlates credentials with browser-shaped headers.
An httpx call carrying valid auth but a python-httpx User-Agent is rejected or throttled.
Transports clone browser headers and replay them on every request.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from playwright.async_api import Page, Request

REQUIRED_HEADERS: frozenset[str] = frozenset(
    {
        "user-agent",
        "accept",
        "accept-language",
        "sec-ch-ua",
        "sec-ch-ua-platform",
        "sec-ch-ua-mobile",
        "sec-fetch-dest",
        "sec-fetch-mode",
        "sec-fetch-site",
        "origin",
        "referer",
    },
)

_PREFLIGHT_URL = "https://aisandbox-pa.googleapis.com/v1/internal/healthz"


@dataclass(frozen=True)
class BrowserFingerprint:
    """Immutable snapshot of the browser headers needed for WAF bypass.

    Attributes:
        headers: Header dict captured from a browser request.
                 to_dict() normalises keys to lowercase for httpx compatibility.
    """

    headers: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, str]:
        """Return headers with all keys lowercased (httpx canonical form)."""
        return {k.lower(): v for k, v in self.headers.items()}

    def to_json(self) -> str:
        """Serialise to a JSON string (uses lowercase keys)."""
        return json.dumps({"headers": self.to_dict()})

    @classmethod
    def from_json(cls, raw: str) -> BrowserFingerprint:
        """Deserialise from a JSON string produced by to_json()."""
        parsed = cast("dict[str, object]", json.loads(raw))
        headers_raw = parsed.get("headers", {})
        if isinstance(headers_raw, dict):
            headers = {str(k): str(v) for k, v in headers_raw.items()}
        else:
            headers = {}
        return cls(headers=headers)


async def capture_fingerprint(page: Page) -> BrowserFingerprint:
    """Capture browser outgoing headers filtered to REQUIRED_HEADERS."""
    captured: dict[str, str] = {}

    def _on_request(req: Request) -> None:
        nonlocal captured
        if not captured:
            req_headers = req.headers
            captured = {k.lower(): v for k, v in req_headers.items() if k.lower() in REQUIRED_HEADERS}

    page.on("request", _on_request)
    try:
        await page.evaluate(
            f"""async () => {{
                try {{
                    await fetch('{_PREFLIGHT_URL}', {{ method: 'OPTIONS', credentials: 'omit' }});
                }} catch (e) {{}}
            }}"""
        )
    finally:
        page.remove_listener("request", _on_request)

    return BrowserFingerprint(headers=captured)
