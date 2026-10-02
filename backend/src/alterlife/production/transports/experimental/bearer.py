"""S2 BearerTransport — capture Bearer once via Playwright, pure httpx after.

Per spec §§ 5.4.1 + 5.4.2:
  - Browser-fingerprint headers MUST be cloned on every httpx call (WAF bypass).
  - Proactive TTL refresh: check expiry before each call; single-retry-on-401.
  - Playwright is only invoked during setup() / refresh_auth() — kept lazy.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from playwright.async_api import Page, Request as PlaywrightRequest

from ..fingerprint import BrowserFingerprint, capture_fingerprint

logger = logging.getLogger(__name__)

BEARER_DEFAULT_TTL_S = 3600.0
REFRESH_SAFETY_MARGIN_S = 60.0
PER_CALL_TIMEOUT_S = 120.0
FLOW_URL = "https://labs.google/fx/tools/flow"


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class AuthExpiredError(RuntimeError):
    """Raised when Bearer auth expires or fails to refresh."""


class AuthMissingError(RuntimeError):
    """Raised when setup() was not called before attempting an operation."""


class TransportTimeoutError(TimeoutError):
    """Raised when an HTTP operation exceeds PER_CALL_TIMEOUT_S."""


class NetworkError(RuntimeError):
    """Raised on network or connection errors."""


# ---------------------------------------------------------------------------
# Persistence helpers
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _CachedAuth:
    """In-memory representation of a captured Bearer session."""

    token: str
    expires_at: float
    fingerprint: BrowserFingerprint

    def is_expired(self, safety_margin_s: float = REFRESH_SAFETY_MARGIN_S) -> bool:
        """True when the token will expire within *safety_margin_s* seconds."""
        return time.time() + safety_margin_s >= self.expires_at


class _BearerCache:
    """Persist / load Bearer auth to ``profile_dir / "transport_bearer.json"``.

    WARNING: contains live OAuth Bearer token — ``transport_bearer.json`` must
    NOT be committed to version control.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    def save(
        self,
        *,
        token: str,
        expires_at: float,
        fingerprint: BrowserFingerprint,
    ) -> None:
        """Write cache atomically (tmp → rename)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "token": token,
            "expires_at": expires_at,
            "fingerprint": json.loads(fingerprint.to_json()),
        }
        tmp_path = self.path.with_name(f".tmp_{os.urandom(4).hex()}")
        tmp_path.write_text(json.dumps(payload), encoding="utf-8")
        try:
            tmp_path.chmod(0o600)
        except OSError:
            pass  # On Windows chmod(0o600) may be a no-op
        os.replace(tmp_path, self.path)

    def load(self) -> _CachedAuth | None:
        """Return a ``_CachedAuth`` from disk, or ``None`` if absent or corrupted."""
        if not self.path.exists():
            return None
        try:
            data: dict[str, Any] = json.loads(self.path.read_text(encoding="utf-8"))
            fp_raw: Any = data.get("fingerprint", {})
            fp_headers: dict[str, str] = (
                cast("dict[str, str]", fp_raw["headers"])
                if isinstance(fp_raw, dict) and "headers" in fp_raw
                else {}
            )
            fingerprint = BrowserFingerprint(headers=fp_headers)
            return _CachedAuth(
                token=str(data["token"]),
                expires_at=float(data["expires_at"]),
                fingerprint=fingerprint,
            )
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("bearer.cache_corrupt_ignored: %s (%s)", self.path, exc)
            return None


# ---------------------------------------------------------------------------
# Transport
# ---------------------------------------------------------------------------


class BearerTransport:
    """S2: capture Bearer + fingerprint once via Playwright, replay via httpx."""

    name = "bearer"

    def __init__(self) -> None:
        self._cache: _BearerCache | None = None
        self._cached: _CachedAuth | None = None
        self._profile_dir: Path | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def setup(self, profile_dir: Path, *, page: Page | None = None) -> None:
        """Initialise transport.

        The ``page`` kwarg is accepted for shared-page protocol conformance,
        allowing reuse of an existing Playwright page if provided.
        """
        self._profile_dir = profile_dir
        self._cache = _BearerCache(profile_dir / "transport_bearer.json")

        loaded = self._cache.load()
        if loaded is not None and not loaded.is_expired():
            self._cached = loaded
            logger.info("bearer.setup_cache_hit (expires_at=%.1f)", loaded.expires_at)
            return

        token, expires_at, fp = await self._capture_bearer_via_playwright(profile_dir, page=page)
        self._cache.save(token=token, expires_at=expires_at, fingerprint=fp)
        self._cached = _CachedAuth(token=token, expires_at=expires_at, fingerprint=fp)
        logger.info("bearer.setup_capture_done (expires_at=%.1f)", expires_at)

    async def teardown(self) -> None:
        """Drop in-memory Bearer. Idempotent. Disk cache is preserved."""
        await asyncio.sleep(0)
        self._cached = None

    # ------------------------------------------------------------------
    # Auth management
    # ------------------------------------------------------------------

    async def refresh_auth(self) -> None:
        """Re-capture Bearer via Playwright and update cache."""
        self._cached = None
        if self._profile_dir is None:
            msg = "bearer: cannot refresh — setup() was never called"
            raise AuthExpiredError(msg)
        try:
            token, expires_at, fp = await self._capture_bearer_via_playwright(self._profile_dir)
        except AuthExpiredError:
            raise
        except Exception as exc:
            msg = f"bearer: refresh failed: {exc}"
            raise AuthExpiredError(msg) from exc

        if self._cache is not None:
            self._cache.save(token=token, expires_at=expires_at, fingerprint=fp)
        self._cached = _CachedAuth(token=token, expires_at=expires_at, fingerprint=fp)
        logger.info("bearer.refresh_done (expires_at=%.1f)", expires_at)

    async def _capture_bearer_via_playwright(
        self,
        profile_dir: Path,
        *,
        page: Page | None = None,
    ) -> tuple[str, float, BrowserFingerprint]:
        """Launch Playwright or use existing page to intercept outgoing Bearer from Flow."""
        captured_token: str | None = None
        captured_fp = BrowserFingerprint()

        from playwright.async_api import async_playwright

        if page is not None:
            # Reusing existing live page
            def _on_page_request(req: PlaywrightRequest) -> None:
                nonlocal captured_token
                auth: str = req.headers.get("authorization", "")
                if auth.startswith("Bearer ") and captured_token is None:
                    captured_token = auth[len("Bearer ") :].strip()

            page.on("request", _on_page_request)
            try:
                captured_fp = await capture_fingerprint(page)
                # Wait briefly for auth header if not captured yet
                for _ in range(20):
                    if captured_token:
                        break
                    await asyncio.sleep(0.2)
            finally:
                page.remove_listener("request", _on_page_request)
        else:
            async with async_playwright() as pw:
                ctx = await pw.chromium.launch_persistent_context(
                    user_data_dir=str(profile_dir),
                    headless=True,
                    args=["--password-store=basic"],
                )
                try:
                    p = await ctx.new_page()

                    def _on_req(req: PlaywrightRequest) -> None:
                        nonlocal captured_token
                        if "aisandbox-pa.googleapis.com" not in req.url and "flow" not in req.url:
                            return
                        auth: str = req.headers.get("authorization", "")
                        if auth.startswith("Bearer ") and captured_token is None:
                            captured_token = auth[len("Bearer ") :].strip()

                    p.on("request", _on_req)
                    await p.goto(FLOW_URL, wait_until="networkidle", timeout=60_000)
                    captured_fp = await capture_fingerprint(p)
                finally:
                    await ctx.close()

        if not captured_token:
            msg = (
                "bearer: failed to intercept Bearer token from Flow page. "
                "Ensure Chrome is signed into Google Flow."
            )
            raise AuthExpiredError(msg)

        expires_at = time.time() + BEARER_DEFAULT_TTL_S
        return captured_token, expires_at, captured_fp

    # ------------------------------------------------------------------
    # HTTP execution
    # ------------------------------------------------------------------

    async def call_api(self, url: str, body: bytes | dict[str, Any] | None = None, method: str = "POST") -> Any:
        """Call Google Flow API using cached Bearer token and cloned browser fingerprint."""
        if self._cached is None:
            msg = "bearer: setup() was not called before call_api()"
            raise AuthMissingError(msg)

        if self._cached.is_expired(REFRESH_SAFETY_MARGIN_S):
            await self.refresh_auth()

        content = json.dumps(body).encode("utf-8") if isinstance(body, dict) else (body or b"")
        resp = await self._call_once(url, content, method=method)

        if resp.status_code == 401:
            await self.refresh_auth()
            resp = await self._call_once(url, content, method=method)
            if resp.status_code == 401:
                msg = "bearer: refresh succeeded but retry still returned 401"
                raise AuthExpiredError(msg)

        return resp

    async def _call_once(self, url: str, body_bytes: bytes, method: str = "POST") -> Any:
        """Build headers from current cached auth and execute one HTTP call."""
        if self._cached is None:
            msg = "bearer: _cached is None inside _call_once"
            raise AuthMissingError(msg)

        headers: dict[str, str] = {
            **self._cached.fingerprint.to_dict(),
            "authorization": f"Bearer {self._cached.token}",
            "content-type": "application/json;charset=UTF-8",
        }
        coro = self._http_call(
            method, url, headers=headers, content=body_bytes, call_timeout=PER_CALL_TIMEOUT_S
        )
        try:
            return await asyncio.wait_for(coro, timeout=PER_CALL_TIMEOUT_S)
        except TimeoutError as exc:
            msg = f"bearer: hung > {PER_CALL_TIMEOUT_S}s on {method} {url}"
            raise TransportTimeoutError(msg) from exc
        except Exception as exc:
            msg = f"bearer: request error: {exc}"
            raise NetworkError(msg) from exc

    async def _http_call(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str],
        content: bytes,
        call_timeout: float,
    ) -> Any:
        """Injectable seam: real httpx call. Tests replace this with a fake."""
        try:
            import httpx
        except ImportError:
            raise RuntimeError("httpx not installed. Run: pip install httpx")

        async with httpx.AsyncClient(timeout=call_timeout, follow_redirects=False) as client:
            return await client.request(method, url, headers=headers, content=content)
