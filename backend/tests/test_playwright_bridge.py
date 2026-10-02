"""Testes do playwright_bridge e playwright_worker — sem Chrome real, tudo mockado."""

from __future__ import annotations

import asyncio
import base64
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from alterlife.production.playwright_bridge import (
    DEBUGGING_URL,
    FLOW_URL_RE,
    PlaywrightSession,
    _inject,
    _playwright_available,
    _SELECTORS,
    find_chrome,
    get_flow_pages,
)
from alterlife.production.playwright_worker import (
    PLAYWRIGHT_LINK_ID,
    PlaywrightManager,
    PlaywrightWorker,
    ensure_playwright_link,
)
from alterlife.domain.flow_queue import PlaywrightStatus


# ── Testes da regex de URL do Flow ────────────────────────────────────────────


class TestFlowUrlRegex:
    def test_labs_google(self) -> None:
        m = FLOW_URL_RE.search("https://labs.google/fx/tools/flow/project/12345678-1234-1234-1234-123456789abc")
        assert m is not None
        assert m.group(2) == "12345678-1234-1234-1234-123456789abc"

    def test_flow_google_com(self) -> None:
        m = FLOW_URL_RE.search("https://flow.google.com/project/aabbccdd-1122-3344-5566-778899aabbcc")
        assert m is not None
        assert m.group(2) == "aabbccdd-1122-3344-5566-778899aabbcc"

    def test_no_match(self) -> None:
        assert FLOW_URL_RE.search("https://google.com/") is None


# ── Testes do _inject (substituição de marcadores) ────────────────────────────


class TestInject:
    def test_replaces_selectors(self) -> None:
        script = "foo(SELECTORS_ARG)"
        result = _inject(script)
        assert "SELECTORS_ARG" not in result
        parsed = json.loads(result[len("foo("):-1])
        assert "promptInput" in parsed

    def test_replaces_custom_args(self) -> None:
        script = "f(TEXT_ARG, REFS_ARG)"
        result = _inject(script, text="hello", refs=[1, 2])
        assert '"hello"' in result
        assert "[1, 2]" in result


# ── Testes do find_chrome (mockado) ───────────────────────────────────────────


class TestFindChrome:
    @pytest.mark.asyncio
    async def test_chrome_available(self) -> None:
        fake_response = MagicMock()
        fake_response.read.return_value = json.dumps({"Browser": "Chrome/131"}).encode()
        with patch("alterlife.production.playwright_bridge.urllib.request.urlopen", return_value=fake_response):
            assert await find_chrome() is True

    @pytest.mark.asyncio
    async def test_chrome_unavailable(self) -> None:
        with patch("alterlife.production.playwright_bridge.urllib.request.urlopen", side_effect=ConnectionRefusedError):
            assert await find_chrome() is False


# ── Testes do get_flow_pages (mockado) ────────────────────────────────────────


class TestGetFlowPages:
    @pytest.mark.asyncio
    async def test_returns_pages(self) -> None:
        tabs = [
            {"url": "https://labs.google/fx/tools/flow/project/11111111-2222-3333-4444-555555555555", "id": "tab1"},
            {"url": "https://google.com", "id": "tab2"},
        ]
        fake = MagicMock()
        fake.read.return_value = json.dumps(tabs).encode()
        with patch("alterlife.production.playwright_bridge.urllib.request.urlopen", return_value=fake):
            pages = await get_flow_pages()
        assert len(pages) == 1
        assert pages[0]["project_id"] == "11111111-2222-3333-4444-555555555555"

    @pytest.mark.asyncio
    async def test_empty_on_error(self) -> None:
        with patch("alterlife.production.playwright_bridge.urllib.request.urlopen", side_effect=OSError):
            assert await get_flow_pages() == []


# ── Testes do PlaywrightSession (mockado) ─────────────────────────────────────


class TestPlaywrightSession:
    @pytest.mark.asyncio
    async def test_connect_fails_without_chrome(self) -> None:
        with patch("alterlife.production.playwright_bridge.find_chrome", new_callable=AsyncMock, return_value=False):
            session = PlaywrightSession()
            with pytest.raises(RuntimeError, match="Chrome não encontrado"):
                await session.connect()

    @pytest.mark.asyncio
    async def test_ping_returns_error_without_connection(self) -> None:
        session = PlaywrightSession()
        result = await session.ping()
        assert result["ok"] is False
        assert "Sessão não conectada" in result.get("error", "")

    @pytest.mark.asyncio
    async def test_get_flow_page_not_connected(self) -> None:
        session = PlaywrightSession()
        with pytest.raises(RuntimeError, match="Sessão não conectada"):
            await session.get_flow_page()


# ── Testes do PlaywrightStatus model ──────────────────────────────────────────


class TestPlaywrightStatusModel:
    def test_defaults(self) -> None:
        status = PlaywrightStatus(chrome_available=False, flow_open=False, worker_running=False)
        assert status.error is None
        assert status.project_id is None
        assert "chrome.exe" in status.how_to_enable

    def test_serialization(self) -> None:
        status = PlaywrightStatus(
            chrome_available=True, flow_open=True,
            project_id="abc-123", worker_running=True,
        )
        data = status.model_dump(mode="json")
        assert data["chrome_available"] is True
        assert data["project_id"] == "abc-123"


# ── Testes do ensure_playwright_link ──────────────────────────────────────────


class TestEnsurePlaywrightLink:
    def test_creates_link(self, db) -> None:  # noqa: ANN001 — fixture do conftest
        link_id = ensure_playwright_link(db)
        assert link_id == PLAYWRIGHT_LINK_ID
        with db.read() as conn:
            row = conn.execute("SELECT * FROM bridge_links WHERE id = ?", (PLAYWRIGHT_LINK_ID,)).fetchone()
        assert row is not None
        assert row["label"] == "Playwright CDP Worker"

    def test_idempotent(self, db) -> None:  # noqa: ANN001
        ensure_playwright_link(db)
        ensure_playwright_link(db)  # não deve lançar
        with db.read() as conn:
            count = conn.execute("SELECT count(*) FROM bridge_links WHERE id = ?", (PLAYWRIGHT_LINK_ID,)).fetchone()[0]
        assert count == 1


# ── Teste da flag _playwright_available ───────────────────────────────────────


def test_playwright_available() -> None:
    """A flag acompanha a instalação: True com o perfil cdp/dev, False no perfil padrão (só a extensão)."""
    import importlib.util

    assert _playwright_available is (importlib.util.find_spec("playwright") is not None)
