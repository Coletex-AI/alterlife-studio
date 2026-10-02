"""Testes do transporte experimental Bearer e do hijack_bypass."""

from __future__ import annotations

import json
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from alterlife.production.playwright_bridge import _JS_HIJACK_BYPASS
from alterlife.production.transports.experimental.bearer import (
    AuthExpiredError,
    AuthMissingError,
    BearerTransport,
    NetworkError,
    TransportTimeoutError,
    _BearerCache,
    _CachedAuth,
)
from alterlife.production.transports.fingerprint import BrowserFingerprint, REQUIRED_HEADERS


# ---------------------------------------------------------------------------
# BrowserFingerprint tests
# ---------------------------------------------------------------------------


class TestBrowserFingerprint:
    def test_headers_lowercased_on_to_dict(self) -> None:
        raw = {"User-Agent": "TestUA/1.0", "Accept-Language": "pt-BR"}
        fp = BrowserFingerprint(headers=raw)
        result = fp.to_dict()
        assert result == {"user-agent": "TestUA/1.0", "accept-language": "pt-BR"}

    def test_json_roundtrip(self) -> None:
        fp = BrowserFingerprint(headers={"user-agent": "Chrome/128", "sec-ch-ua": '"Chromium";v="128"'})
        serialized = fp.to_json()
        restored = BrowserFingerprint.from_json(serialized)
        assert restored.to_dict() == fp.to_dict()

    def test_from_json_empty_or_invalid(self) -> None:
        fp = BrowserFingerprint.from_json("{}")
        assert fp.headers == {}

    def test_required_headers_contains_critical(self) -> None:
        assert "user-agent" in REQUIRED_HEADERS
        assert "sec-ch-ua" in REQUIRED_HEADERS
        assert "origin" in REQUIRED_HEADERS
        assert "referer" in REQUIRED_HEADERS


# ---------------------------------------------------------------------------
# _CachedAuth tests
# ---------------------------------------------------------------------------


class TestCachedAuth:
    def test_is_expired_true_when_near_or_past(self) -> None:
        now = time.time()
        auth = _CachedAuth(
            token="ya29.test",
            expires_at=now + 30.0,
            fingerprint=BrowserFingerprint(headers={"user-agent": "test"}),
        )
        # Margem de 60s -> token que expira em 30s é considerado expirado (proativo)
        assert auth.is_expired(safety_margin_s=60.0) is True

    def test_is_expired_false_when_fresh(self) -> None:
        now = time.time()
        auth = _CachedAuth(
            token="ya29.test",
            expires_at=now + 3600.0,
            fingerprint=BrowserFingerprint(headers={"user-agent": "test"}),
        )
        assert auth.is_expired(safety_margin_s=60.0) is False


# ---------------------------------------------------------------------------
# _BearerCache tests
# ---------------------------------------------------------------------------


class TestBearerCache:
    def test_save_and_load(self, tmp_path: Path) -> None:
        cache_file = tmp_path / "transport_bearer.json"
        cache = _BearerCache(cache_file)
        assert cache.load() is None

        fp = BrowserFingerprint(headers={"user-agent": "AlterLife/1.0"})
        cache.save(token="bearer-1234", expires_at=1800000000.0, fingerprint=fp)

        loaded = cache.load()
        assert loaded is not None
        assert loaded.token == "bearer-1234"
        assert loaded.expires_at == 1800000000.0
        assert loaded.fingerprint.to_dict()["user-agent"] == "AlterLife/1.0"

    def test_corrupted_json_returns_none(self, tmp_path: Path) -> None:
        cache_file = tmp_path / "transport_bearer.json"
        cache_file.write_text("invalid json syntax", encoding="utf-8")
        cache = _BearerCache(cache_file)
        assert cache.load() is None


# ---------------------------------------------------------------------------
# BearerTransport tests
# ---------------------------------------------------------------------------


class TestBearerTransport:
    @pytest.mark.asyncio
    async def test_setup_hits_cache(self, tmp_path: Path) -> None:
        cache_file = tmp_path / "transport_bearer.json"
        cache = _BearerCache(cache_file)
        fp = BrowserFingerprint(headers={"user-agent": "test-agent"})
        future_time = time.time() + 7200.0
        cache.save(token="cached-token", expires_at=future_time, fingerprint=fp)

        transport = BearerTransport()
        await transport.setup(tmp_path)
        assert transport._cached is not None
        assert transport._cached.token == "cached-token"
        await transport.teardown()
        assert transport._cached is None

    @pytest.mark.asyncio
    async def test_call_api_without_setup_raises(self) -> None:
        transport = BearerTransport()
        with pytest.raises(AuthMissingError, match="setup.*was not called"):
            await transport.call_api("https://test.local")

    @pytest.mark.asyncio
    async def test_call_api_replays_fingerprint_headers(self, tmp_path: Path) -> None:
        transport = BearerTransport()
        fp = BrowserFingerprint(headers={"user-agent": "browser-chrome", "sec-ch-ua": '"Chrome"'})
        transport._cached = _CachedAuth(token="secret-token", expires_at=time.time() + 1000, fingerprint=fp)
        transport._profile_dir = tmp_path

        fake_resp = MagicMock(status_code=200)

        with patch.object(transport, "_http_call", new_callable=AsyncMock) as mock_http:
            mock_http.return_value = fake_resp
            resp = await transport.call_api("https://aisandbox-pa.googleapis.com/v1/projects/123", body={"query": "test"})
            assert resp.status_code == 200

            call_args = mock_http.call_args
            headers = call_args.kwargs["headers"]
            assert headers["user-agent"] == "browser-chrome"
            assert headers["sec-ch-ua"] == '"Chrome"'
            assert headers["authorization"] == "Bearer secret-token"

    @pytest.mark.asyncio
    async def test_call_api_401_triggers_refresh_and_retry(self, tmp_path: Path) -> None:
        transport = BearerTransport()
        fp = BrowserFingerprint(headers={"user-agent": "browser-chrome"})
        transport._cached = _CachedAuth(token="old-token", expires_at=time.time() + 1000, fingerprint=fp)
        transport._profile_dir = tmp_path

        resp_401 = MagicMock(status_code=401)
        resp_200 = MagicMock(status_code=200)

        with (
            patch.object(transport, "_http_call", new_callable=AsyncMock) as mock_http,
            patch.object(transport, "refresh_auth", new_callable=AsyncMock) as mock_refresh,
        ):
            mock_http.side_effect = [resp_401, resp_200]

            async def _fake_refresh() -> None:
                transport._cached = _CachedAuth(token="new-token", expires_at=time.time() + 1000, fingerprint=fp)

            mock_refresh.side_effect = _fake_refresh

            resp = await transport.call_api("https://aisandbox-pa.googleapis.com/v1/projects/123", body={})
            assert resp.status_code == 200
            assert mock_refresh.await_count == 1
            assert mock_http.await_count == 2


# ---------------------------------------------------------------------------
# hijack_bypass integration tests
# ---------------------------------------------------------------------------


class TestHijackBypass:
    def test_extension_hijack_bypass_file_exists(self) -> None:
        p = Path(__file__).parents[2] / "extensao" / "alterlife-flow" / "hijack_bypass.js"
        assert p.is_file(), f"Arquivo não encontrado: {p}"
        content = p.read_text(encoding="utf-8")
        assert "window.__fk_hijack" in content
        assert "extension_hijack_detected" in content
        assert "cleanAllTraps" in content

    def test_extension_manifest_includes_hijack_bypass(self) -> None:
        p = Path(__file__).parents[2] / "extensao" / "alterlife-flow" / "manifest.json"
        manifest = json.loads(p.read_text(encoding="utf-8"))
        scripts = manifest.get("content_scripts", [])
        start_script = next((s for s in scripts if s.get("run_at") == "document_start"), None)
        assert start_script is not None
        assert "hijack_bypass.js" in start_script.get("js", [])
        assert start_script.get("world") == "MAIN"

    def test_playwright_bridge_contains_hijack_script(self) -> None:
        assert "__fk_hijack" in _JS_HIJACK_BYPASS
        assert "extension_hijack_detected" in _JS_HIJACK_BYPASS
