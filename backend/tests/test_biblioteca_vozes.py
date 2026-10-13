"""V05 — biblioteca de vozes: ELTON copiado sem alterar a origem, referência validada, testes gravados com hash,
ElevenLabs simulado (chave fora do banco, teto mensal), voz de personagem só pela pessoa e falas do roteiro."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import sqlite3
import struct
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.mcp.server import build_server
from alterlife.voices import engines
from alterlife.voices.engines import HttpResult
from obra_autoral_apoio import cena, decidir, elenco, projeto_vazio, propor

BASE = "http://127.0.0.1:8742"
KEY = "sk-teste-nao-vazar-1234567890"


def wav(seconds: float, rate: int = 24000, tone: int = 0) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(b"".join(struct.pack("<h", (i * 37 + tone) % 2000 - 1000) for i in range(int(seconds * rate))))
    return out.getvalue()


class FakeHttp:
    """Serviço local e ElevenLabs simulados; guarda cada chamada (sem rede)."""

    def __init__(self, local_up: bool = True):
        self.local_up = local_up
        self.calls: list[tuple[str, str, dict, bytes | None]] = []
        self.eleven_status = 200

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((method, url, dict(headers), body))
        if url.startswith("http://127.0.0.1"):
            if not self.local_up:
                raise OSError("recusada")
            if url.endswith("/saude"):
                return HttpResult(200, {}, json.dumps({"servico": "alterlife-voz", "dispositivo": "cuda",
                                                       "gpu": "RTX simulada", "carregado": True, "edge": True}).encode())
            if url.endswith("/chatterbox"):
                return HttpResult(200, {"content-type": "audio/wav", "x-voz-info": '{"dispositivo": "cuda"}'},
                                  wav(1.5, tone=len(body)))
            if url.endswith("/edge"):
                return HttpResult(200, {"content-type": "audio/mpeg"}, b"ID3mp3-simulado")
        if url.startswith(engines.ELEVEN_BASE):
            if self.eleven_status != 200:
                return HttpResult(self.eleven_status, {}, json.dumps({"detail": {"message": "invalid api key"}}).encode())
            if url.endswith("/v1/voices"):
                return HttpResult(200, {}, json.dumps({"voices": [
                    {"voice_id": "el-1", "name": "Beatriz", "category": "cloned", "preview_url": "https://prev/el-1.mp3",
                     "labels": {"gender": "female", "age": "young", "accent": "brazilian", "description": "calma"}},
                    {"voice_id": "el-2", "name": "Rui", "category": "premade", "preview_url": None, "labels": {}},
                ]}).encode())  # fmt: skip
            if url.endswith("/v1/user/subscription"):
                return HttpResult(200, {}, json.dumps({"character_count": 120, "character_limit": 30000,
                                                       "tier": "free"}).encode())  # fmt: skip
            if "/v1/text-to-speech/" in url:
                return HttpResult(200, {"content-type": "audio/mpeg"}, b"ID3eleven")
        if url.startswith("https://prev/"):
            return HttpResult(200, {}, b"ID3preview")
        raise AssertionError(f"rede inesperada: {url}")


@pytest.fixture
def fake(monkeypatch):
    http = FakeHttp()
    monkeypatch.setattr(engines, "HTTP", http)
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    return http


@pytest.fixture
def elton(tmp_path: Path) -> Path:
    folder = tmp_path / "ELTON-VOICE" / "vozes"
    folder.mkdir(parents=True)
    for i, name in enumerate(("Andrea", "Carlos", "Monique")):
        (folder / f"{name}.wav").write_bytes(wav(3 + i, tone=i))
        (folder / f"{name}.json").write_text(json.dumps({"genero": "", "tags": [], "favorita": name == "Monique"}),
                                             encoding="utf-8")  # fmt: skip
    (folder / "Curta.wav").write_bytes(wav(0.5))
    return folder


@pytest.fixture
def client(settings, elton, fake):
    return TestClient(create_app(settings.with_overrides(elton_voices_dir=elton)), base_url=BASE)


def _hashes(folder: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}


def test_elton_import_copies_without_touching_origin_and_is_idempotent(client, elton, settings):
    before = _hashes(elton)
    result = client.post("/api/voices/import/elton").json()
    assert [v["name"] for v in result["imported"]] == ["Andrea", "Carlos", "Monique"]
    assert [s["name"] for s in result["skipped"]] == ["Curta"]  # 0,5 s não serve de referência
    assert _hashes(elton) == before
    voices = {v["name"]: v for v in client.get("/api/voices").json()}
    assert voices["Monique"]["tags"] == ["ELTON", "favorita"]
    assert "autorizado por Coletex em 11/10/2026" in voices["Andrea"]["origin"]
    copy = settings.voices_dir / "referencias" / f"{voices['Carlos']['reference_sha256']}.wav"
    assert copy.read_bytes() == (elton / "Carlos.wav").read_bytes()
    assert client.get(f"/api/voices/{voices['Andrea']['id']}/sample").content == (elton / "Andrea.wav").read_bytes()
    again = client.post("/api/voices/import/elton").json()
    assert again["imported"] == [] and len(client.get("/api/voices").json()) == 3


def test_reference_upload_validates_format_duration_provenance_and_duplicates(client):
    query = "name=Minha&origin=gravação+própria&license=consentimento+de+Coletex"
    not_wav = client.post(f"/api/voices/reference?{query}", content=b"ID3 nao e wav")
    assert not_wav.status_code == 422 and not_wav.json()["detail"]["code"] == "voice_reference_not_wav"
    too_long = client.post(f"/api/voices/reference?{query}", content=wav(61, rate=8000))
    assert too_long.json()["detail"]["code"] == "voice_reference_duration"
    blank = client.post("/api/voices/reference?name=Minha&origin=+&license=x", content=wav(3))
    assert blank.json()["detail"]["code"] == "voice_provenance_required"
    created = client.post(f"/api/voices/reference?{query}&gender=feminina&tags=calma,narradora", content=wav(3))
    assert created.status_code == 201
    assert created.json()["engine"] == "chatterbox-local" and created.json()["tags"] == ["calma", "narradora"]
    duplicate = client.post(f"/api/voices/reference?{query}", content=wav(3))
    assert duplicate.json()["detail"]["code"] == "voice_duplicate"


def test_chatterbox_take_saves_audio_hash_and_reproducible_params(client, fake, settings, monkeypatch):
    client.post("/api/voices/import/elton")
    andrea = next(v for v in client.get("/api/voices").json() if v["name"] == "Andrea")
    take = client.post(f"/api/voices/{andrea['id']}/takes",
                       json={"text": "  Que bom   ver você!", "params": {"exaggeration": 0.7, "cfg_weight": 0.3}})
    assert take.status_code == 201, take.text
    data = take.json()
    audio = client.get(f"/api/voices/takes/{data['id']}/audio").content
    assert data["sha256"] == hashlib.sha256(audio).hexdigest() and data["mime"] == "audio/wav"
    assert data["text"] == "Que bom ver você!" and data["duration_s"] == 1.5
    params = data["params"]
    assert params["exaggeration"] == 0.7 and params["cfg_weight"] == 0.3 and params["seed"] > 0
    assert params["reference_sha256"] == andrea["reference_sha256"] and params["device"] == "cuda"
    sent = json.loads(next(c for c in fake.calls if c[1].endswith("/chatterbox"))[3])
    assert sent["seed"] == params["seed"] and sent["idioma"] == "pt"
    assert Path(sent["referencia"]).read_bytes() == (settings.voices_dir / "referencias" /
                                                     f"{andrea['reference_sha256']}.wav").read_bytes()

    fake.local_up = False
    # Desligado e sem motor instalado: diz como instalar, nada é gravado.
    stopped = client.post(f"/api/voices/{andrea['id']}/takes", json={"text": "De novo"})
    assert stopped.status_code == 503 and stopped.json()["detail"]["code"] == "voice_engine_not_installed"
    assert "instalar-tudo.bat" in stopped.json()["detail"]["message"]
    assert len(client.get(f"/api/voices/{andrea['id']}/takes").json()) == 1
    # Desligado e instalado: pedir a voz liga o motor e gera (E2E 12/10: "Testar" não ligava).
    started = []

    def start(s, wait_s=60.0):  # noqa: ANN001, ANN202
        started.append(1)
        fake.local_up = True

    monkeypatch.setattr(engines, "start_local", start)
    again = client.post(f"/api/voices/{andrea['id']}/takes", json={"text": "De novo"})
    assert again.status_code == 201, again.text
    assert started == [1] and len(client.get(f"/api/voices/{andrea['id']}/takes").json()) == 2


def test_elevenlabs_key_never_stored_and_monthly_cap_enforced(client, fake, settings):
    state = client.get("/api/voices/engines").json()["elevenlabs"]
    assert state["configured"] is False and state["monthly_cap"] == 2000
    assert client.get("/api/voices/elevenlabs/account-voices").json()["detail"]["code"] == "elevenlabs_not_configured"

    (settings.data_dir / "segredos").mkdir(parents=True)
    (settings.data_dir / "segredos" / "elevenlabs.key").write_text(KEY + "\n", encoding="utf-8")
    listed = client.get("/api/voices/elevenlabs/account-voices").json()
    assert [v["voice_id"] for v in listed] == ["el-1", "el-2"]
    assert all(c[2].get("xi-api-key") == KEY for c in fake.calls if c[1].startswith(engines.ELEVEN_BASE))
    imported = client.post("/api/voices/import/elevenlabs", json={"voice_ids": ["el-1", "nao-existe"]}).json()
    assert len(imported["imported"]) == 1 and imported["skipped"][0]["reason"] == "não está na conta"
    beatriz = next(v for v in client.get("/api/voices").json() if v["engine"] == "elevenlabs")
    assert beatriz["has_sample"] and client.get(f"/api/voices/{beatriz['id']}/sample").content == b"ID3preview"
    assert beatriz["license"] == "Plano grátis do ElevenLabs: uso comercial exige plano pago e atribuição."

    tts_calls = lambda: [c for c in fake.calls if "/text-to-speech/" in c[1]]  # noqa: E731
    client.put("/api/voices/settings", json={"elevenlabs_monthly_cap": 0})
    off = client.post(f"/api/voices/{beatriz['id']}/takes", json={"text": "Olá"})
    assert off.json()["detail"]["code"] == "elevenlabs_cap_off" and tts_calls() == []
    client.put("/api/voices/settings", json={"elevenlabs_monthly_cap": 10})
    ok = client.post(f"/api/voices/{beatriz['id']}/takes", json={"text": "Olá, tudo", "params": {"stability": 0.3}})
    assert ok.status_code == 201 and ok.json()["characters"] == 9
    over = client.post(f"/api/voices/{beatriz['id']}/takes", json={"text": "Mais"})
    assert over.json()["detail"]["code"] == "elevenlabs_cap_reached" and len(tts_calls()) == 1
    engines_state = client.get("/api/voices/engines").json()["elevenlabs"]
    assert engines_state["used_this_month"] == 9 and engines_state["account"]["character_limit"] == 30000
    assert engines_state["key_source"] == "arquivo segredos/elevenlabs.key"

    fake.eleven_status = 401
    refused = client.get("/api/voices/elevenlabs/account-voices").json()["detail"]["message"]
    assert "401" in refused and KEY not in refused
    dump = "\n".join(sqlite3.connect(settings.db_path).iterdump())
    assert KEY not in dump and KEY not in json.dumps(client.get("/api/voices/engines").json())


def test_character_voice_link_proposal_and_script_lines(settings, db, store, fake, elton):
    project = projeto_vazio(db)
    cast = elenco(db, store, project)
    propor(db, cast, [cena(cast, "Chegada", 6, falas=[("Mãe, entra logo!", 0.5, 2.5)])], kind="agent")
    decidir(db, project)
    human = TestClient(create_app(settings.with_overrides(elton_voices_dir=elton)), base_url=BASE)
    agent = TestClient(create_app(settings.with_overrides(elton_voices_dir=elton, reviewer_kind="agent")),
                       base_url="http://127.0.0.1:8799")  # fmt: skip
    human.post("/api/voices/import/elton")
    voices = {v["name"]: v["id"] for v in human.get("/api/voices").json()}
    framboesa, setting = cast.ids["framboesa"], cast.ids["entrada"]

    assert agent.put(f"/api/library/entities/{framboesa}/voice",
                     json={"voice_id": voices["Andrea"]}).json()["detail"]["code"] == "voices_human_required"
    assert human.put(f"/api/library/entities/{setting}/voice",
                     json={"voice_id": voices["Andrea"]}).json()["detail"]["code"] == "voice_not_character"
    unlinked = human.post(f"/api/projects/{project}/voice-lines/speak", json={"speaker": "Framboesa", "text": "Oi"})
    assert unlinked.json()["detail"]["code"] == "voice_not_linked"

    async def via_mcp():
        async with Client(build_server(settings, db, store)) as mcp:
            proposed = await mcp.call_tool("propose_character_voice", {
                "entity_id": framboesa, "voice_id": voices["Monique"], "reason": "jovem e ansiosa", "agent": "Claude"})
            assert not proposed.is_error, proposed.content
            return (await mcp.call_tool("list_voices", {"project_id": project})).structured_content

    payload = asyncio.run(via_mcp())
    character = next(c for c in payload["characters"] if c["entity_id"] == framboesa)
    assert character["voice"] is None and character["proposal"]["voice"]["name"] == "Monique"

    decided = human.post(f"/api/voices/proposals/{character['proposal']['id']}/decision",
                         json={"decision": "approved"}).json()  # fmt: skip
    assert decided["voice"]["name"] == "Monique" and decided["proposal"] is None
    lines = human.get(f"/api/projects/{project}/voice-lines").json()
    assert lines["script_status"] == "approved"
    assert [(line["speaker"], line["voice"]["name"]) for line in lines["lines"]] == [("Framboesa", "Monique")]

    spoken = human.post(f"/api/projects/{project}/voice-lines/speak",
                        json={"speaker": "framboesa", "text": "Mãe, entra logo!", "line_ref": "C1:F1"})
    assert spoken.status_code == 201, spoken.text
    assert spoken.json()["voice_name"] == "Monique" and spoken.json()["entity_id"] == framboesa
    assert agent.post(f"/api/projects/{project}/voice-lines/speak",
                      json={"speaker": "Framboesa", "text": "Oi"}).json()["detail"]["code"] == "voices_human_required"
