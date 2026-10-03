"""Bloqueios da revisão integrada da rodada 2: fala que atravessa o limite (D5) e propostas superadas (D4)."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import BlockPatch
from alterlife.domain.narrative import BlockReading
from alterlife.narrative.prompt_proposals import dialogue_text
from alterlife.projects.service import get_workspace
from alterlife.storyboard.service import update_block
from alterlife.storyboard.speech import Span, speech_owner
from alterlife.timeline.outputs import preview_segment
from alterlife.timeline.service import get_timeline
from test_prompts import _criar, piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"

B06 = Span("b06", 6, 27_790_000, 38_000_000)
B07 = Span("b07", 7, 38_000_000, 47_825_000)
ANDA = {"id": "s16", "text": "Anda logo.", "start_us": 37_780_000, "end_us": 38_780_000}


def test_fala_que_atravessa_o_limite_fica_inteira_no_bloco_dono_e_nao_duplica():
    """Corte em 38,00 s com “Anda logo.” em 37,78–38,78 s: a fala vai inteira à cena 07, com os 0,22 s antes do
    corte ditos; a cena 06 só recebe a instrução de não gerá-la."""
    assert speech_owner(ANDA["start_us"], ANDA["end_us"], [B06, B07]) is B07
    segments = {"s16": ANDA}
    r07 = BlockReading.model_validate(
        {"block_id": "b07", "title": "t", "dialogue": [{"segment_id": "s16", "speaker": "Pai", "basis": "dito"}]}
    )
    text07 = dialogue_text(r07, {}, segments, B07, [B06, B07])
    assert "Pai: “Anda logo.” (0,00–0,78 s nesta cena; a voz entra 0,22 s antes do início desta cena, sobre o fim " \
        "da cena 06)" in text07
    r06 = BlockReading.model_validate({"block_id": "b06", "title": "t"})
    text06 = dialogue_text(r06, {}, segments, B06, [B06, B07])
    assert text06 == "Sem fala gerada no fim desta cena (0,22 s): “Anda logo.” é gerada na cena 07, onde fica a maior " \
        "parte dela."
    # Mesmo se a leitura da 06 citar a fala, ela não é gerada duas vezes.
    r06b = BlockReading.model_validate(
        {"block_id": "b06", "title": "t", "dialogue": [{"segment_id": "s16", "speaker": "Pai", "basis": "dito"}]}
    )
    assert "Pai:" not in dialogue_text(r06b, {}, segments, B06, [B06, B07])


def test_montagem_e_previa_isolada_explicam_a_fala_que_atravessa(settings, db, store, piloto):  # noqa: F811
    ws = get_workspace(db, store, piloto)
    seg = next(s for s in ws.segments if s.end_us - s.start_us > 600_000)
    first = next(b for b in ws.blocks if b.source_start_us <= seg.start_us < b.source_end_us)
    i = ws.blocks.index(first)
    if i + 1 >= len(ws.blocks):
        first, i = ws.blocks[i - 1], i - 1
    nxt = ws.blocks[i + 1]
    cut = seg.start_us + 200_000  # o limite passa a cortar a fala 0,2 s depois do começo dela
    assert first.source_start_us + 100_000 < cut < nxt.source_end_us - 100_000, "fixture sem fala adequada"
    update_block(db, nxt.id, nxt.revision, BlockPatch(source_start_us=cut), actor="Coletex")
    timeline = get_timeline(db, store, piloto)
    crosses = [x for x in timeline.issues if x.kind == "speech_crosses" and seg.text in x.message]
    assert crosses and crosses[0].severity == "info" and crosses[0].block_id == nxt.id  # maior parte depois do corte
    assert f"“{seg.text}”" in crosses[0].message and "não a gera" in crosses[0].message
    _view, segment, _silent = preview_segment(timeline, [nxt.id], "original")
    notes = segment["speech_notes"]
    assert any(seg.text in n and "começa 0,20 s antes deste trecho" in n and "cortada no começo" in n for n in notes)
    # Na legenda da montagem a fala sai uma vez, com o tempo original.
    assert sum(1 for item in timeline.speech_items if item.id == seg.id) == 1


def test_proposta_mais_nova_supera_as_anteriores_sem_apagar(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    prompt = _criar(db, store, piloto, 1)

    def send(text, fields=("action",)):
        doc = {
            "format": "alterlife.prompt_proposal/1", "project_id": piloto, "agent": "Claude (teste)",
            "proposals": [{"prompt_id": prompt.id, "base_revision": prompt.revision,
                           "fields": {f: f"{text} ({f})" for f in fields}}],
        }  # fmt: skip
        r = client.post(f"/api/projects/{piloto}/prompt-proposals", content=json.dumps(doc).encode(),
                        headers={"content-type": "application/octet-stream"})  # fmt: skip
        assert r.status_code in (200, 201), r.text
        return r.json()["proposals"][0]["id"]

    old = send("primeira", ("action", "dialogue"))
    partial = send("só a ação")  # não cobre "dialogue": não supera a primeira
    pending = client.get(f"/api/projects/{piloto}/prompt-proposals?status=pending").json()
    assert {p["id"] for p in pending} == {old, partial}
    newest = send("terceira", ("action", "dialogue"))
    pending = client.get(f"/api/projects/{piloto}/prompt-proposals?status=pending").json()
    assert [p["id"] for p in pending] == [newest]
    superseded = client.get(f"/api/projects/{piloto}/prompt-proposals?status=superseded").json()
    assert {p["id"]: p["superseded_by"] for p in superseded} == {old: newest, partial: newest}
    refused = client.post(f"/api/prompt-proposals/{old}/accept",
                          json={"expected_prompt_revision": prompt.revision, "fields": ["action"]})  # fmt: skip
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "proposal_superseded"
    board = client.get(f"/api/projects/{piloto}/prompts").json()
    entry = next(e for e in board["entries"] if e["prompt"] and e["prompt"]["id"] == prompt.id)
    assert entry["prompt"]["pending_proposals"] == 1
    history = client.get(f"/api/projects/{piloto}/history?limit=3").json()
    assert "ficaram superadas" in history[0]["summary"]
    # Nada foi aplicado sozinho.
    assert client.get(f"/api/prompts/{prompt.id}").json()["revision"] == prompt.revision
