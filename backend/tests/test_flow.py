"""Etapa 5 (Flow assistido, parte sem Windows): exportar prompts aprovados com manifesto e importar resultados.

- só prompts aprovados na revisão atual entram; os demais aparecem como "de fora" com o motivo; nada é gerado;
- o manifesto liga cada item à revisão exata do prompt, do bloco e das referências;
- o arquivo volta pelo prefixo AL-<código>-B<nn>; sem prefixo fica sem item até a pessoa escolher;
- vários arquivos para o mesmo bloco: a pessoa escolhe; aprovar outro exige confirmar a troca (substituído);
- rejeitado não some; resultado de prompt que mudou depois fica desatualizado e não pode ser aprovado.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.library import ReferenceAttach
from alterlife.domain.models import Decision, SubjectType
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.library.service import attach_reference, record_library_decision, upload_reference_image
from alterlife.prompts.service import update_prompt
from midia_sintetica import make_video, needs_ffmpeg
from test_biblioteca import png
from test_prompts import _criar, _criar_aprovado, _entidade, piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"


@pytest.fixture
def cenario(settings, db, store, piloto):  # noqa: F811
    six = _entidade(db, store, piloto, "6 verde")
    asset = upload_reference_image(db, store, piloto, png()).asset
    ref = attach_reference(db, store, six.id, ReferenceAttach(asset_id=asset.id, caption="Frente"))
    record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
    )
    approved = _criar_aprovado(db, store, piloto, 1)
    draft = _criar(db, store, piloto, 2)
    client = TestClient(create_app(settings), base_url=BASE)
    return client, piloto, approved, draft, asset


def _export(client, project, **body):
    response = client.post(f"/api/projects/{project}/flow/exports", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _upload(client, project, data: bytes, name: str):
    return client.post(
        f"/api/projects/{project}/flow/results", content=data, headers={"x-nome-arquivo": name}
    )


def test_exporta_so_aprovados_com_manifesto_e_nada_gerado(cenario):
    client, project, approved, draft, asset = cenario
    export = _export(client, project, media_kind="video")
    assert [i["code"] for i in export["items"]] == ["B01"]
    item = export["items"][0]
    assert item["prompt_id"] == approved.id and item["prompt_revision"] == approved.revision
    assert item["file_prefix"] == f"AL-{export['code']}-B01"
    assert item["planned_duration_us"] == approved.fields.planned_duration_us
    refs = item["reference_versions"]
    assert any(r["asset_id"] == asset.id and r["sha256"] == asset.sha256 for r in refs)
    skipped = {s["block_position"]: s["reason"] for s in export["skipped"]}
    assert skipped[2] == "prompt ainda não aprovado" and skipped[3] == "sem prompt"
    assert "nada foi gerado" in export["note"].lower()

    package = client.get(f"/api/flow-exports/{export['id']}/package.zip")
    assert package.status_code == 200
    archive = zipfile.ZipFile(io.BytesIO(package.content))
    names = set(archive.namelist())
    assert {"manifesto.json", "prompts.txt", "LEIA-ME.txt", f"prompts/{item['file_prefix']}.txt"} <= names
    assert any(n.startswith("referencias/B01/") for n in names)
    manifest = json.loads(archive.read("manifesto.json"))
    assert manifest["generated"] is False and manifest["format"] == "alterlife.flow_export/1"
    assert manifest["items"][0]["block_revision"] == item["block_revision"]
    assert "NADA FOI GERADO" in archive.read("LEIA-ME.txt").decode()
    history = client.get(f"/api/projects/{project}/history").json()
    assert history[0]["event_kind"] == "flow_export_created" and "Nada foi gerado" in history[0]["summary"]


def test_nada_aprovado_recusa(settings, db, store, piloto):  # noqa: F811
    _criar(db, store, piloto, 1)
    client = TestClient(create_app(settings), base_url=BASE)
    response = client.post(f"/api/projects/{piloto}/flow/exports", json={})
    assert response.status_code == 422 and response.json()["detail"]["code"] == "nothing_approved"


def test_resultados_associacao_escolha_rejeicao_e_desatualizado(cenario, db):
    client, project, approved, _draft, _asset = cenario
    export = _export(client, project, media_kind="image")
    prefix = export["items"][0]["file_prefix"]

    first = _upload(client, project, png(8, 8, (10, 200, 10)), f"{prefix}_tentativa1.png")
    assert first.status_code == 201, first.text
    one = first.json()["result"]
    assert one["association"] == "matched" and one["item_code"] == "B01" and one["block_position"] == 1
    assert one["status"] == "needs_review" and one["width"] == 8
    again = _upload(client, project, png(8, 8, (10, 200, 10)), "copia.png")
    assert again.status_code == 200 and again.json()["created"] is False

    loose = _upload(client, project, png(9, 9, (200, 200, 10)), "sem-prefixo.png").json()["result"]
    assert loose["association"] == "unassigned" and "escolha o item" in loose["association_note"]
    cannot = client.post(
        f"/api/flow-results/{loose['id']}/decision", json={"expected_revision": 1, "decision": "approved"}
    )
    assert cannot.json()["detail"]["code"] == "unassigned"
    loose = client.post(
        f"/api/flow-results/{loose['id']}/assign",
        json={"expected_revision": 1, "export_id": export["id"], "item_code": "B01"},
    ).json()
    assert loose["association"] == "chosen" and loose["competing"] == 1

    ok = client.post(
        f"/api/flow-results/{one['id']}/decision", json={"expected_revision": 1, "decision": "approved"}
    ).json()
    assert ok["status"] == "approved" and ok["decided_by"] == "Revisor de teste"
    clash = client.post(
        f"/api/flow-results/{loose['id']}/decision", json={"expected_revision": 2, "decision": "approved"}
    )
    assert clash.status_code == 422 and clash.json()["detail"]["code"] == "already_approved"
    swapped = client.post(
        f"/api/flow-results/{loose['id']}/decision",
        json={"expected_revision": 2, "decision": "approved", "replace": True},
    ).json()
    assert swapped["status"] == "approved"
    results = {r["id"]: r for r in client.get(f"/api/projects/{project}/flow/results").json()}
    assert results[one["id"]]["status"] == "superseded"

    third = _upload(client, project, png(7, 7, (1, 2, 3)), f"{prefix}_ruim.png").json()["result"]
    rejected = client.post(
        f"/api/flow-results/{third['id']}/decision",
        json={"expected_revision": 1, "decision": "rejected", "note": "rosto errado"},
    ).json()
    assert rejected["status"] == "rejected" and rejected["decision_note"] == "rosto errado"
    assert len(client.get(f"/api/projects/{project}/flow/results").json()) == 3  # nada some

    # O prompt muda depois da exportação: os resultados ficam desatualizados e não podem ser aprovados.
    update_prompt(db, approved.id, approved.revision, PromptFieldsPatch(camera="Outra câmera."), "Coletex")
    stale = {r["id"]: r for r in client.get(f"/api/projects/{project}/flow/results").json()}
    assert stale[loose["id"]]["stale"] is True and "mudou" in stale[loose["id"]]["stale_reason"]
    blocked = client.post(
        f"/api/flow-results/{third['id']}/decision", json={"expected_revision": 2, "decision": "approved"}
    )
    assert blocked.json()["detail"]["code"] == "stale_result"


def test_codigo_de_outro_projeto_e_formato_invalido(cenario):
    client, project, *_ = cenario
    other = _upload(client, project, png(5, 5), "AL-zzzzzz-B01_x.png").json()["result"]
    assert (
        other["association"] == "unassigned"
        and "não é de uma exportação deste projeto" in other["association_note"]
    )
    bad = _upload(client, project, b"texto qualquer", "AL-x.txt")
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "unsupported_result"


@needs_ffmpeg
def test_video_importado_mede_duracao_e_compara_com_planejado(cenario, tmp_path: Path):
    client, project, approved, *_ = cenario
    export = _export(client, project)
    prefix = export["items"][0]["file_prefix"]
    video = make_video(tmp_path / "v.mp4", [("grade", 2)], audio=[(0.2, 1.5)])
    result = _upload(client, project, video.read_bytes(), f"{prefix}.mp4").json()["result"]
    assert result["media_kind"] == "video" and result["has_audio"] is True
    assert abs(result["duration_us"] - 2_000_000) < 100_000
    assert result["duration_delta_us"] == result["duration_us"] - approved.fields.planned_duration_us
    content = client.get(f"/api/flow-results/{result['id']}/content")
    assert content.status_code == 200 and content.headers["content-type"] == "video/mp4"


# ------------------------------------------------------------- correções da revisão no Windows (3caf25b)


def _approve(client, result):
    return client.post(
        f"/api/flow-results/{result['id']}/decision",
        json={"expected_revision": result["revision"], "decision": "approved"},
    )


def test_mesmo_arquivo_com_prefixo_de_outro_pacote_cria_a_ligacao_nova(cenario):
    """P2: os mesmos bytes com o prefixo de outro pacote valem para o item novo; o mesmo item não duplica."""
    client, project, *_ = cenario
    first = _export(client, project, media_kind="image")
    second = _export(client, project, media_kind="image")
    data = png(8, 8, (40, 90, 200))
    one = _upload(client, project, data, f"{first['items'][0]['file_prefix']}_a.png")
    assert one.status_code == 201
    two = _upload(client, project, data, f"{second['items'][0]['file_prefix']}_a.png")
    assert two.status_code == 201, two.text
    a, b = one.json()["result"], two.json()["result"]
    assert b["export_id"] == second["id"] and a["export_id"] == first["id"] and a["id"] != b["id"]
    assert a["sha256"] == b["sha256"] and "outro item" in b["association_note"]
    again = _upload(client, project, data, f"{second['items'][0]['file_prefix']}_b.png")
    assert (
        again.status_code == 200
        and again.json()["created"] is False
        and again.json()["result"]["id"] == b["id"]
    )
    # O arquivo é guardado uma vez; as duas ligações abrem o mesmo conteúdo.
    assert client.get(f"/api/flow-results/{a['id']}/content").content == data
    assert client.get(f"/api/flow-results/{b['id']}/content").content == data
    results = client.get(f"/api/projects/{project}/flow/results").json()
    assert len(results) == 2


def test_resultado_desatualizado_nao_entra_na_selecao_da_montagem(cenario, db):
    """P2: aprovado e depois o prompt muda → a listagem mostra stale e a seleção para a montagem o exclui."""
    from alterlife.production.flow import approved_results

    client, project, approved, *_ = cenario
    export = _export(client, project, media_kind="image")
    result = _upload(
        client, project, png(6, 6, (9, 9, 9)), f"{export['items'][0]['file_prefix']}.png"
    ).json()["result"]
    assert _approve(client, result).status_code == 200
    with db.read() as conn:
        assert set(approved_results(conn, project)) == {approved.block_id}
    update_prompt(db, approved.id, approved.revision, PromptFieldsPatch(camera="Outra."), "Coletex")
    listed = {r["id"]: r for r in client.get(f"/api/projects/{project}/flow/results").json()}
    assert listed[result["id"]]["stale"] is True
    with db.read() as conn:
        assert approved_results(conn, project) == {}
        assert set(approved_results(conn, project, include_stale=True)) == {approved.block_id}


def test_video_invalido_nao_pode_ser_aprovado(cenario):
    """P2: cabeçalho ftypisom sem vídeo de verdade: importado como inválido, aprovação recusada."""
    client, project, *_ = cenario
    export = _export(client, project)
    broken = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 2000
    result = _upload(client, project, broken, f"{export['items'][0]['file_prefix']}.mp4").json()["result"]
    assert result["media_kind"] == "video"
    if result["media_check"] == "unchecked":
        pytest.skip("sem ffprobe aqui: o arquivo não pôde ser conferido")
    assert result["media_check"] == "invalid" and "Substitua o arquivo" in result["media_problem"]
    refused = _approve(client, result)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "invalid_media"
    rejected = client.post(
        f"/api/flow-results/{result['id']}/decision", json={"expected_revision": 1, "decision": "rejected"}
    )
    assert rejected.status_code == 200  # rejeitar continua possível


@needs_ffmpeg
def test_video_sem_ferramenta_fica_por_conferir_e_e_conferido_ao_aprovar(
    cenario, tmp_path: Path, monkeypatch
):
    """Ferramenta ausente ≠ arquivo inválido: fica "unchecked" e é conferido de novo antes de aprovar."""
    from alterlife.domain.errors import ToolUnavailable
    from alterlife.production import flow as flow_module

    client, project, *_ = cenario
    export = _export(client, project)
    video = make_video(tmp_path / "ok.mp4", [("grade", 1)])

    def missing(*_args, **_kwargs):
        raise ToolUnavailable("ffprobe não encontrado.")

    real_probe = flow_module.probe_media
    monkeypatch.setattr(flow_module, "probe_media", missing)
    result = _upload(client, project, video.read_bytes(), f"{export['items'][0]['file_prefix']}.mp4").json()[
        "result"
    ]
    assert result["media_check"] == "unchecked" and result["duration_us"] is None
    refused = _approve(client, result)
    assert refused.json()["detail"]["code"] == "unchecked_media"
    monkeypatch.setattr(flow_module, "probe_media", real_probe)
    ok = _approve(client, result)
    assert ok.status_code == 200, ok.text
    assert ok.json()["media_check"] == "ok" and abs(ok.json()["duration_us"] - 1_000_000) < 100_000


def test_arquivo_ausente_nao_pode_ser_aprovado(cenario, store):
    client, project, *_ = cenario
    export = _export(client, project, media_kind="image")
    result = _upload(
        client, project, png(5, 7, (1, 1, 1)), f"{export['items'][0]['file_prefix']}.png"
    ).json()["result"]
    path = next((store.project_dir(project) / "flow" / "resultados").glob(f"{result['id']}.*"))
    path.unlink()
    refused = _approve(client, result)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "file_missing"


def test_falas_ptbr_so_no_texto_de_video(settings, db, store, piloto):  # noqa: F811
    """Falas da adaptação (pt-BR): camada do prompt; entram no texto de vídeo e ficam fora do de imagem."""
    from alterlife.domain.models import Decision as D
    from alterlife.prompts.service import get_prompt, record_prompt_decision

    prompt = _criar(db, store, piloto, 1)
    assert "Falas (pt-BR)" not in prompt.text  # vazio = bloco sem fala, sem "(a definir)"
    fala = "6 verde (provável): “Ela até que parece comigo.”"
    changed = update_prompt(
        db,
        prompt.id,
        prompt.revision,
        PromptFieldsPatch(dialogue=fala, camera="Plano médio.", negatives="Sem legendas."),
        "Coletex",
    )
    assert changed.fields.dialogue == fala and f"Falas (pt-BR): {fala}" in changed.text
    record_prompt_decision(db, changed.id, changed.revision, D.APPROVED, "Coletex")
    assert get_prompt(db, changed.id).review.state.value == "approved"
    client = TestClient(create_app(settings), base_url=BASE)
    video = _export(client, piloto, media_kind="video", block_ids=[changed.block_id])
    image = _export(client, piloto, media_kind="image", block_ids=[changed.block_id])
    assert fala in video["items"][0]["text"]
    assert "Falas (pt-BR)" not in image["items"][0]["text"] and fala not in image["items"][0]["text"]
    assert image["items"][0]["text"].startswith("Bloco 01")
    # A transcrição original não muda.
    segments = client.get(f"/api/projects/{piloto}").json()["segments"]
    assert segments[1]["text"] == "She kind of looks like me."


def test_prompt_antigo_sem_falas_continua_abrindo():
    from alterlife.domain.prompts import PromptFields

    antigo = {"identity": "i", "style": "s", "composition": "c", "action": "a", "camera": "", "continuity": "",
              "negatives": "", "planned_duration_us": 5_500_000}  # fmt: skip
    assert PromptFields(**antigo).dialogue == ""


def test_textos_de_imagem_e_video_coerentes_e_falas_sem_voz_gerada_bloqueiam(settings, db, store, piloto):  # noqa: F811
    """Texto de imagem: sem câmera, sem falas, sem duração; o quadro inicial no lugar da ação. Texto de vídeo: ação,
    câmera e falas. Falas pt-BR com o "sem voz gerada" do modelo padrão em "Evitar" não aprovam."""
    from alterlife.domain.models import Decision as D
    from alterlife.domain.prompts import PromptFieldsPatch as Patch
    from alterlife.prompts.service import get_prompt, record_prompt_decision

    prompt = _criar(db, store, piloto, 1)
    assert "sem voz gerada" in prompt.fields.negatives  # o padrão (áudio original na montagem)
    p = update_prompt(
        db, prompt.id, prompt.revision,
        Patch(dialogue="6 verde: “Ela até que parece comigo.”", camera="Dolly-in lento.",
              still="A 6 verde olha o cartaz com a mão no queixo."),
        "Coletex",
    )  # fmt: skip
    assert not p.can_approve
    assert any(b.label == "Falas × Evitar" and "sem voz gerada" in b.message for b in p.blockers)
    assert (
        "Câmera: Dolly-in lento." in p.text and "Falas (pt-BR):" in p.text and "Quadro inicial" not in p.text
    )
    assert "Ação:" in p.text and "Duração planejada" in p.text
    image = p.image_text
    assert "Quadro inicial (imagem): A 6 verde olha o cartaz com a mão no queixo." in image
    for absent in ("Câmera", "Falas (pt-BR)", "Duração planejada", "Ação:"):
        assert absent not in image, absent
    fixed = update_prompt(
        db,
        p.id,
        p.revision,
        Patch(negatives="Sem legendas nem marcas d'água; nenhum texto em inglês."),
        "Coletex",
    )
    assert not any(b.label == "Falas × Evitar" for b in fixed.blockers)
    record_prompt_decision(db, fixed.id, fixed.revision, D.APPROVED, "Coletex")
    assert get_prompt(db, fixed.id).review.state.value == "approved"
    client = TestClient(create_app(settings), base_url=BASE)
    exported = _export(client, piloto, media_kind="image", block_ids=[fixed.block_id])
    assert exported["items"][0]["text"] == get_prompt(db, fixed.id).image_text
