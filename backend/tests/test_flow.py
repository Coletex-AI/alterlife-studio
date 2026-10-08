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
from quadro_aprovado import aprovar_quadro, identidade_ok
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
    # Pacote de vídeo (Elementos, desde 04/10/2026): parte do quadro inicial aprovado, fixado no pacote. As imagens do
    # elenco escolhidas para o prompt continuam no pacote de IMAGEM (mesma escolha, mesmas versões).
    frame = aprovar_quadro(client, project, approved.block_id)
    still = _export(client, project, media_kind="image", block_ids=[approved.block_id])
    refs = still["items"][0]["reference_versions"]
    assert any(r["asset_id"] == asset.id and r["sha256"] == asset.sha256 for r in refs)
    export = _export(client, project, media_kind="video")
    assert [i["code"] for i in export["items"]] == ["B01"]
    item = export["items"][0]
    assert item["prompt_id"] == approved.id and item["prompt_revision"] == approved.revision
    assert item["file_prefix"] == f"AL-{export['code']}-B01"
    assert item["planned_duration_us"] == approved.fields.planned_duration_us
    assert [p["sha256"] for p in item["pinned_frames"]] == [frame["sha256"]]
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
        f"/api/flow-results/{loose['id']}/decision",
        json={"expected_revision": 1, "decision": "provisional", "note": "teste: uso provisório"},
    )
    assert cannot.json()["detail"]["code"] == "unassigned"
    loose = client.post(
        f"/api/flow-results/{loose['id']}/assign",
        json={"expected_revision": 1, "export_id": export["id"], "item_code": "B01"},
    ).json()
    assert loose["association"] == "chosen" and loose["competing"] == 1

    ok = client.post(
        f"/api/flow-results/{one['id']}/decision",
        json={"expected_revision": 1, "decision": "provisional", "note": "teste: uso provisório",
              "identity": identidade_ok(client, one["id"])},
    ).json()
    assert ok["status"] == "approved" and ok["decided_by"] == "Revisor de teste"
    clash = client.post(
        f"/api/flow-results/{loose['id']}/decision",
        json={"expected_revision": 2, "decision": "provisional", "note": "teste: uso provisório",
              "identity": identidade_ok(client, loose["id"])},
    )
    assert clash.status_code == 422 and clash.json()["detail"]["code"] == "already_approved"
    swapped = client.post(
        f"/api/flow-results/{loose['id']}/decision",
        json={
            "expected_revision": 2,
            "decision": "provisional",
            "note": "teste: uso provisório",
            "replace": True,
            "identity": identidade_ok(client, loose["id"]),
        },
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
        f"/api/flow-results/{third['id']}/decision",
        json={"expected_revision": 2, "decision": "provisional", "note": "teste: uso provisório"},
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
    aprovar_quadro(client, project, approved.block_id)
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
    body = {"expected_revision": result["revision"], "decision": "provisional", "note": "teste: uso provisório"}
    if result["media_kind"] == "image":
        body["identity"] = identidade_ok(client, result["id"])
    return client.post(f"/api/flow-results/{result['id']}/decision", json=body)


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
    client, project, approved, *_ = cenario
    aprovar_quadro(client, project, approved.block_id)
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

    client, project, approved, *_ = cenario
    aprovar_quadro(client, project, approved.block_id)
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
    aprovar_quadro(client, piloto, changed.block_id)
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
    # O pacote leva o texto de imagem com a linha INPUTS do Estúdio logo depois do título (F2-25).
    title, _, rest = get_prompt(db, fixed.id).image_text.partition("\n")
    assert exported["items"][0]["text"] == "\n".join(
        [title, "INPUTS (imagens anexadas, nesta ordem): nenhuma; identidade e cenário só pelo texto.", rest]
    )


# ------------------------------------------------------------------ capacidade por operação, essenciais e adaptação


def _cartaz_com_imagem(db, store, piloto):  # noqa: F811
    """Bloco 01 do piloto com 6 verde, 7 dourado e o cartaz, cada um com imagem aprovada; prompt aprovado."""
    for name in ("6 verde", "7 dourado", "Cartaz WANTED"):
        entity = _entidade(db, store, piloto, name)
        asset = upload_reference_image(db, store, piloto, png(16, 16, (len(name) * 9 % 255, 40, 90))).asset
        ref = attach_reference(
            db, store, entity.id, ReferenceAttach(asset_id=asset.id, caption=f"{name} frente")
        )
        record_library_decision(
            db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
        )
    return _criar_aprovado(db, store, piloto, 1)


def test_objeto_essencial_aparece_no_texto_exportado_e_na_frente_das_imagens(settings, db, store, piloto):  # noqa: F811
    """Regressão da geração real de 02/10: a figura do cartaz não pode sumir do texto enviado ao Flow."""
    from alterlife.prompts.service import record_prompt_decision

    prompt = _cartaz_com_imagem(db, store, piloto)
    cartaz = _entidade(db, store, piloto, "Cartaz WANTED")
    client = TestClient(create_app(settings), base_url=BASE)
    marked = client.put(
        f"/api/prompts/{prompt.id}/essentials",
        json={"expected_revision": prompt.revision, "entity_ids": [cartaz.id]},
    )
    assert marked.status_code == 200, marked.text
    view = marked.json()
    assert view["essential_entity_ids"] == [cartaz.id] and view["flow_references"][0]["essential"] is True
    assert view["flow_references"][0]["role_label"] == "Objeto essencial: Cartaz WANTED"
    record_prompt_decision(db, view["id"], view["revision"], Decision.APPROVED, "Coletex")
    aprovar_quadro(client, piloto, view["block_id"])
    for kind in ("video", "image"):
        export = _export(client, piloto, media_kind=kind, block_ids=[view["block_id"]])
        text = export["items"][0]["text"]
        # O requisito do objeto (a figura da 6 verde esguia no cartaz) está no texto efetivamente exportado,
        # logo no começo, sob "Essencial nesta cena".
        head = text.split("Identidade:")[0]
        assert "Essencial nesta cena (não pode faltar nem mudar):" in head
        assert "Cartaz WANTED" in head and "6 verde esguia" in head, head
        if (
            kind == "image"
        ):  # vídeo (Elementos): o quadro inicial aprovado é a 1ª imagem; o elenco vai por escolha
            assert (
                export["items"][0]["reference_versions"][0]["role_label"] == "Objeto essencial: Cartaz WANTED"
            )


def test_limite_por_operacao_e_modelo_sem_corte_silencioso(settings, db, store, piloto):  # noqa: F811
    from alterlife.prompts.service import record_prompt_decision

    prompt = _cartaz_com_imagem(db, store, piloto)
    six = _entidade(db, store, piloto, "6 verde")
    for color in ((1, 200, 3), (2, 100, 50)):
        extra = upload_reference_image(db, store, piloto, png(16, 16, color)).asset
        ref = attach_reference(
            db, store, six.id, ReferenceAttach(asset_id=extra.id, caption=f"outra {color}")
        )
        record_library_decision(
            db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
        )
    client = TestClient(create_app(settings), base_url=BASE)
    current = client.get(f"/api/prompts/{prompt.id}").json()
    refreshed = client.post(
        f"/api/prompts/{prompt.id}/refresh",
        json={"expected_revision": current["revision"], "expected_block_revision": current["dependencies"]["block_revision"],
              "entity_versions": [{"entity_id": c["entity_id"], "entity_revision": c["entity_revision"],
                                   "variant_id": c["variant_id"], "variant_revision": c["variant_revision"]}
                                  for c in current["dependencies"]["cast"]], "mode": "keep_fields"},
    )  # fmt: skip
    assert refreshed.status_code == 200, refreshed.text
    view = refreshed.json()
    ids = [r["reference_id"] for c in view["dependencies"]["cast"] for r in c["references"]]
    assert len(ids) >= 5
    chosen = client.put(
        f"/api/prompts/{prompt.id}/flow-references",
        json={"expected_revision": view["revision"], "reference_ids": ids[:5]},
    ).json()
    assert len(chosen["flow_references"]) == 5  # a escolha não é cortada em 3
    record_prompt_decision(db, chosen["id"], chosen["revision"], Decision.APPROVED, "Coletex")
    image = _export(client, piloto, media_kind="image", block_ids=[chosen["block_id"]])["items"][0]
    # Imagem: 6 confirmadas (03/10/2026), sem máximo conhecido; 5 vão todas, sem aviso.
    assert len(image["reference_versions"]) == 5 and image["excluded_references"] == []
    assert not any("no máximo" in w or "mais do que o confirmado" in w for w in image["reference_warnings"])
    # Vídeo em Elementos (04/10/2026): o quadro inicial aprovado + as imagens escolhidas PARA O VÍDEO. Omni tem 4
    # confirmadas: quadro + 3 vão inteiras; quadro + 4 bloqueia e pede a escolha — nada sai sozinho.
    aprovar_quadro(client, piloto, chosen["block_id"])
    picked = client.put(f"/api/prompts/{prompt.id}/video-references",
                        json={"expected_revision": chosen["revision"], "reference_ids": ids[:3]}).json()  # fmt: skip
    record_prompt_decision(db, picked["id"], picked["revision"], Decision.APPROVED, "Coletex")
    omni = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[chosen["block_id"]])
    item = omni["items"][0]
    assert len(item["reference_versions"]) == 3 and item["excluded_references"] == []
    assert len(item["pinned_frames"]) == 1
    four = client.put(f"/api/prompts/{prompt.id}/video-references",
                      json={"expected_revision": picked["revision"], "reference_ids": ids[:4]}).json()  # fmt: skip
    record_prompt_decision(db, four["id"], four["revision"], Decision.APPROVED, "Coletex")
    refused = client.post(f"/api/projects/{piloto}/flow/exports",
                          json={"media_kind": "video", "model": "video-omni", "block_ids": [chosen["block_id"]]})  # fmt: skip
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "reference_choice_required"
    assert "Omni 1.1 Flash tem 4 confirmadas" in refused.json()["detail"]["message"]
    manifest_model = client.get(f"/api/flow-exports/{omni['id']}/package.zip")
    import io as _io
    import zipfile as _zip

    with _zip.ZipFile(_io.BytesIO(manifest_model.content)) as archive:
        manifest = json.loads(archive.read("manifesto.json"))
        listing = archive.read("prompts.txt").decode("utf-8")
    assert (
        manifest["flow_model"]["key"] == "video-omni" and manifest["flow_model"]["confirmed_references"] == 4
    )
    assert "Vídeo — Omni" in listing and "Quadro inicial aprovado (referência principal)" in listing


def test_modo_adaptacao_nao_leva_o_video_original(settings, db, store, piloto):  # noqa: F811
    prompt = _cartaz_com_imagem(db, store, piloto)
    client = TestClient(create_app(settings), base_url=BASE)
    aprovar_quadro(client, piloto, prompt.block_id)
    rec = _export(client, piloto, media_kind="video", block_ids=[prompt.block_id])
    assert rec["items"][0]["composition_frame"] is not None  # reconstrução: guia de enquadramento do original
    adapt = _export(client, piloto, media_kind="video", mode="adaptation", block_ids=[prompt.block_id])
    assert adapt["items"][0]["composition_frame"] is None
    # Recorte do vídeo original (nome dado pelo MCP) não passa como identidade no modo adaptação.
    six = _entidade(db, store, piloto, "6 verde")
    crop = upload_reference_image(
        db, store, piloto, png(20, 20, (9, 9, 9)), "recorte-do-video-original-x.png"
    ).asset
    ref = attach_reference(db, store, six.id, ReferenceAttach(asset_id=crop.id, caption="recorte"))
    record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
    )
    current = client.get(f"/api/prompts/{prompt.id}").json()
    client.post(
        f"/api/prompts/{prompt.id}/refresh",
        json={"expected_revision": current["revision"], "expected_block_revision": current["dependencies"]["block_revision"],
              "entity_versions": [{"entity_id": c["entity_id"], "entity_revision": c["entity_revision"],
                                   "variant_id": c["variant_id"], "variant_revision": c["variant_revision"]}
                                  for c in current["dependencies"]["cast"]], "mode": "keep_fields"},
    )  # fmt: skip
    view = client.get(f"/api/prompts/{prompt.id}").json()
    # Vídeo em Elementos: o recorte escolhido para ir junto do quadro inicial (mesma regra: não passa na adaptação).
    client.put(
        f"/api/prompts/{prompt.id}/video-references",
        json={"expected_revision": view["revision"], "reference_ids": [ref.id]},
    )
    from alterlife.prompts.service import get_prompt, record_prompt_decision

    latest = get_prompt(db, prompt.id)
    record_prompt_decision(db, latest.id, latest.revision, Decision.APPROVED, "Coletex")
    refused = client.post(
        f"/api/projects/{piloto}/flow/exports",
        json={"media_kind": "video", "mode": "adaptation", "block_ids": [prompt.block_id]},
    )
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "adaptation_original_crop"


@needs_ffmpeg
def test_fim_da_fala_medido_e_aviso_de_corte_na_montagem(settings, db, store, piloto, tmp_path: Path):  # noqa: F811
    """O clip tem 8 s e fala até ~7 s; o bloco tem menos: a montagem avisa em vez de cortar a frase calada."""
    prompt = _cartaz_com_imagem(db, store, piloto)
    client = TestClient(create_app(settings), base_url=BASE)
    aprovar_quadro(client, piloto, prompt.block_id)
    export = _export(client, piloto, media_kind="video", block_ids=[prompt.block_id])
    clip = make_video(tmp_path / "gerado.mp4", [("grade", 8.0)], audio=[(0.2, 7.0)]).read_bytes()
    uploaded = _upload(client, piloto, clip, f"{export['items'][0]['file_prefix']}_t1.mp4")
    assert uploaded.status_code == 201, uploaded.text
    result = uploaded.json()["result"]
    assert result["speech_end_us"] is not None and abs(result["speech_end_us"] - 7_000_000) < 400_000, result
    decided = client.post(
        f"/api/flow-results/{result['id']}/decision",
        json={"expected_revision": 1, "decision": "provisional", "note": "teste: uso provisório"},
    )
    assert decided.status_code == 200, decided.text
    timeline = client.get(f"/api/projects/{piloto}/timeline").json()
    cut = [i for i in timeline["issues"] if i["kind"] == "speech_cut"]
    assert cut and "a última fala seria cortada" in cut[0]["message"], timeline["issues"]
    clip_view = next(c for c in timeline["clips"] if c["block_id"] == prompt.block_id)
    assert clip_view["speech_end_us"] == result["speech_end_us"]


def test_fim_da_fala_pela_energia_com_chao_de_ruido_real():
    """Regressão: envelopes (dB RMS, 100 ms) medidos nos vídeos reais de 02/10. O silencedetect por amostra não achava
    silêncio em 3 de 4; pela energia o fim bate com a transcrição. Estalo isolado de 50 ms no fim não conta como fala."""
    from alterlife.production.flow import last_sound_us

    veo_lite_fim = [-16.6, -28.4, -19.2, -16.1, -23.8, -15.4, -15.9, -23.1, -24.1, -24.8, -19.3, -20.6, -33.2,
                    -53.9, -52.3, -52.1, -52.6, -54.0]  # fmt: skip
    # 100 ms por valor; os 13 primeiros (fala) cobrem 6,2–7,5 s nesta janela do vídeo
    assert last_sound_us(veo_lite_fim, 100_000) == 1_300_000
    omni_4_refs = [-20.5, -27.9, -54.3, -54.3, -54.3, -54.3, -53.9, -54.3, -54.2, -53.9]
    assert last_sound_us(omni_4_refs, 100_000) == 200_000
    com_estalo = [-18.0, -20.0, -52.0, -52.0, -30.0, -52.0, -52.0]  # um estalo de uma janela só
    assert last_sound_us(com_estalo, 100_000) == 200_000
    assert last_sound_us([-54.0] * 10, 100_000) is None
    # Áudio gravado baixo: o limiar acompanha o p90 (fala a −45 dB, ruído a −75 dB).
    baixo = [-45.0] * 9 + [-75.0] * 3
    assert last_sound_us(baixo, 50_000) == 450_000
