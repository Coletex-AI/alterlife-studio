"""Importação de pacote no formato do piloto. Escritos antes da implementação (etapa 1 do plano)."""

from __future__ import annotations

import json
import os
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from alterlife.domain.errors import ImportRejected, NotFound
from alterlife.domain.models import Availability, BoundaryKind, ReviewState
from alterlife.imports.pilot import discover_packages, import_pilot, resolve_package
from alterlife.projects.service import get_workspace, list_projects
from conftest import PILOT


def _codes(diagnostics) -> set[str]:
    return {d.code for d in diagnostics}


def _project_count(db) -> int:
    return len(list_projects(db))


# ------------------------------------------------------------- caminhos


def test_caminho_relativo_valido_e_aceito(db, store, mini_package):
    result = import_pilot(db, store, mini_package.root, mode="copy")
    assert result.created
    ws = get_workspace(db, store, result.project_id)
    assert [f.time_us for f in ws.frames] == [0, 6_000_000]
    assert all(f.availability == Availability.AVAILABLE for f in ws.frames)
    # Separador "\" de pacote gerado no Windows é aceito e normalizado.
    assert ws.blocks[1].frame_asset_ids == [ws.frames[1].id]


@pytest.mark.parametrize(
    "bad_path",
    [
        "../fora.jpg",
        "frames/../../fora.jpg",
        "/etc/passwd",
        "C:\\Windows\\win.ini",
        "C:fora.jpg",
        "\\\\servidor\\x.jpg",
    ],
)
def test_caminho_fora_da_raiz_e_recusado_sem_gravar(db, store, mini_package, bad_path, tmp_path):
    (mini_package.root.parent / "fora.jpg").write_bytes(b"segredo")
    mini_package.frames.append({"time": Decimal("8.0"), "path": bad_path})
    mini_package.write()
    with pytest.raises(ImportRejected) as info:
        import_pilot(db, store, mini_package.root, mode="copy")
    assert bad_path in info.value.message or bad_path.replace("\\", "/") in info.value.message
    assert _project_count(db) == 0
    assert not store.projects_dir.exists() or not any(store.projects_dir.iterdir())


def test_frame_candidato_com_caminho_externo_e_recusado(db, store, mini_package):
    mini_package.scenes[0]["frame_candidate"]["path"] = "../../segredo.jpg"
    mini_package.write()
    with pytest.raises(ImportRejected):
        import_pilot(db, store, mini_package.root, mode="link")
    assert _project_count(db) == 0


@pytest.mark.skipif(sys.platform == "win32", reason="links simbólicos exigem privilégio no Windows")
def test_link_simbolico_para_fora_da_raiz_e_recusado(db, store, mini_package, tmp_path):
    outside = tmp_path / "segredo.jpg"
    outside.write_bytes(b"segredo")
    os.symlink(outside, mini_package.root / "frames" / "atalho.jpg")
    mini_package.frames.append({"time": Decimal("8.0"), "path": "frames/atalho.jpg"})
    mini_package.write()
    with pytest.raises(ImportRejected):
        import_pilot(db, store, mini_package.root, mode="copy")
    assert _project_count(db) == 0


# ------------------------------------------------------------- mídia e diagnóstico


def test_midia_faltante_e_diagnosticada(db, store, mini_package):
    (mini_package.root / "referencia.mp4").unlink()
    result = import_pilot(db, store, mini_package.root, mode="copy")
    assert result.created
    assert "media_missing" in _codes(result.diagnostics)
    assert any(d.level == "error" for d in result.diagnostics if d.code == "media_missing")
    ws = get_workspace(db, store, result.project_id)
    assert ws.media[0].availability == Availability.MISSING
    # O projeto continua utilizável para revisar texto, blocos e frames.
    assert len(ws.blocks) == 2 and len(ws.segments) == 3


def test_frame_faltante_e_diagnosticado(db, store, mini_package):
    (mini_package.root / "frames" / "f_006.jpg").unlink()
    result = import_pilot(db, store, mini_package.root, mode="copy")
    assert "frame_missing" in _codes(result.diagnostics)
    ws = get_workspace(db, store, result.project_id)
    assert [f.availability for f in ws.frames] == [Availability.AVAILABLE, Availability.MISSING]


def test_hash_divergente_gera_aviso(db, store, mini_package):
    (mini_package.root / "referencia.mp4").write_bytes(b"outro conteudo")
    result = import_pilot(db, store, mini_package.root, mode="copy")
    assert "media_hash_mismatch" in _codes(result.diagnostics)


def test_intervalo_fora_da_duracao_e_recusado(db, store, mini_package):
    mini_package.scenes[1]["end"] = Decimal("12.5")
    mini_package.write()
    with pytest.raises(ImportRejected) as info:
        import_pilot(db, store, mini_package.root, mode="copy")
    assert "12.5" in info.value.message
    assert _project_count(db) == 0


def test_fala_fora_da_duracao_e_recusada(db, store, mini_package):
    mini_package.segments[2]["end"] = Decimal("10.4")
    mini_package.write()
    with pytest.raises(ImportRejected):
        import_pilot(db, store, mini_package.root, mode="copy")


def test_blocos_sobrepostos_sao_recusados(db, store, mini_package):
    mini_package.scenes[1]["start"] = Decimal("4.5")
    mini_package.write()
    with pytest.raises(ImportRejected):
        import_pilot(db, store, mini_package.root, mode="copy")


def test_arquivo_acima_do_limite_e_recusado_com_mensagem_clara(db, store, mini_package):
    with pytest.raises(ImportRejected) as info:
        import_pilot(db, store, mini_package.root, mode="copy", max_file_bytes=100)
    assert "MB" in info.value.message
    assert _project_count(db) == 0


def test_json_invalido_e_recusado(db, store, mini_package):
    (mini_package.root / "storyboard.json").write_text("{ isto não é json", encoding="utf-8")
    with pytest.raises(ImportRejected) as info:
        import_pilot(db, store, mini_package.root, mode="copy")
    assert "storyboard.json" in info.value.message


def test_pasta_sem_storyboard_e_recusada(db, store, tmp_path):
    (tmp_path / "vazia").mkdir()
    with pytest.raises(ImportRejected):
        import_pilot(db, store, tmp_path / "vazia", mode="copy")


# ------------------------------------------------------------- repetição


def test_importacao_repetida_nao_duplica_projeto(db, store, mini_package):
    first = import_pilot(db, store, mini_package.root, mode="copy")
    second = import_pilot(db, store, mini_package.root, mode="copy")
    assert first.created and not second.created
    assert second.project_id == first.project_id
    assert "already_imported" in _codes(second.diagnostics)
    assert _project_count(db) == 1


def test_duplicar_exige_escolha_explicita(db, store, mini_package):
    first = import_pilot(db, store, mini_package.root, mode="copy")
    second = import_pilot(db, store, mini_package.root, mode="copy", allow_duplicate=True)
    assert second.created and second.project_id != first.project_id
    assert _project_count(db) == 2


# ------------------------------------------------------------- piloto real


@pytest.fixture
def pilot_ws(db, store):
    result = import_pilot(db, store, PILOT, mode="link")
    return result, get_workspace(db, store, result.project_id)


def test_piloto_tem_duracao_blocos_falas_e_frames(pilot_ws):
    result, ws = pilot_ws
    assert result.created
    assert ws.project.duration_us == 69_400_000
    assert len(ws.blocks) == 12
    assert len(ws.segments) == 31
    assert len(ws.frames) == 35
    original = ws.media[0]
    assert original.role == "original"
    assert original.video_codec == "hevc" and original.audio_codec == "aac"
    assert original.codecs.startswith("hvc1.") and "mp4a.40" in original.codecs
    assert original.sha256 == "bd04c89f9641665e8bf98b05f571cec785e66324c3b0ca9fd2030d1b4f454696"
    assert ws.project.language == "en" and ws.project.aspect_ratio == "9:16"


def test_piloto_nao_tem_aprovacao_inventada(pilot_ws):
    _, ws = pilot_ws
    assert {b.review.state for b in ws.blocks} == {ReviewState.NEEDS_REVIEW}
    assert {s.review.state for s in ws.segments} == {ReviewState.NEEDS_REVIEW}
    assert ws.storyboard_review.state == ReviewState.NEEDS_REVIEW
    assert ws.transcript_review.state == ReviewState.NEEDS_REVIEW


def test_piloto_falas_sao_unicas_e_ligadas_por_id(pilot_ws):
    _, ws = pilot_ws
    segment_ids = [s.id for s in ws.segments]
    assert len(set(segment_ids)) == 31
    linked = [sid for block in ws.blocks for sid in block.transcript_segment_ids]
    assert set(linked) == set(segment_ids)
    crossing = [s for s in ws.segments if s.crosses_boundary]
    assert len(crossing) == 10
    skinnier = next(s for s in ws.segments if s.text == "Skinnier than me.")
    assert skinnier.crosses_boundary
    assert skinnier.block_ids == [ws.blocks[0].id, ws.blocks[1].id]
    assert skinnier.start_us == 4_200_000 and skinnier.end_us == 5_760_000


def test_piloto_preserva_metodo_e_incertezas(pilot_ws):
    _, ws = pilot_ws
    storyboard = json.loads((PILOT / "storyboard.json").read_text(encoding="utf-8"))
    for block, scene in zip(ws.blocks, storyboard["scenes"], strict=True):
        assert block.uncertainty_notes == scene["uncertainties"]
        assert block.observed_visual == scene["visual_observed"]
        assert block.narrative_inference == scene["narrative_inference"]
        assert block.boundary_kind == BoundaryKind.APPROXIMATE_EDITORIAL_GROUP
        assert block.original_label == str(scene["id"])
    imported = ws.imports[0]
    assert imported.flags["original_anchor_images_recovered"] is False
    assert imported.flags["scene_count_is_original_shot_count"] is False
    assert imported.method == storyboard["method"]
    notes = " ".join(imported.notes)
    assert "aproximados" in notes and "automáticas" in notes and "não são imagens-âncora" in notes
    assert {s.source_method for s in ws.segments} == {"whisper"}
    assert all(f.provenance.get("observed_in_final_video") is True for f in ws.frames)


def test_piloto_em_modo_copia_nao_altera_o_pacote(db, store, settings):
    before = {p: p.stat().st_mtime_ns for p in PILOT.rglob("*") if p.is_file()}
    result = import_pilot(db, store, PILOT, mode="copy")
    ws = get_workspace(db, store, result.project_id)
    assert ws.media[0].storage == "project"
    copied = store.project_dir(result.project_id)
    assert (copied / "source" / "referencia.mp4").is_file()
    assert len(list((copied / "source" / "frames").glob("*.jpg"))) == 35
    after = {p: p.stat().st_mtime_ns for p in PILOT.rglob("*") if p.is_file()}
    assert before == after


# ------------------------------------------------------------- descoberta segura


def test_descoberta_lista_pacotes_somente_das_raizes_configuradas(settings, tmp_path):
    packages = discover_packages(settings.import_roots)
    assert len(packages) == 1
    assert packages[0].root == PILOT.resolve()
    assert resolve_package(settings.import_roots, packages[0].package_id) == PILOT.resolve()
    with pytest.raises(NotFound):
        resolve_package(settings.import_roots, "pacote-que-nao-existe")


def test_descoberta_encontra_subpastas_de_uma_raiz(mini_package, tmp_path):
    root = mini_package.root.parent
    (root / "nao-e-pacote").mkdir()
    packages = discover_packages((root, tmp_path / "raiz-inexistente"))
    assert [p.root for p in packages] == [mini_package.root.resolve()]
    assert isinstance(packages[0].display_path, str)


def test_destino_em_projeto_vazio(db, store, mini_package):
    from alterlife.domain.models import ProjectCreate
    from alterlife.projects.service import create_project

    project = create_project(db, ProjectCreate(name="Meu projeto", language="pt-BR", aspect_ratio="9:16"))
    result = import_pilot(db, store, mini_package.root, mode="copy", target_project_id=project.id)
    assert result.project_id == project.id and result.created
    ws = get_workspace(db, store, project.id)
    assert ws.project.name == "Meu projeto"
    assert "project_language_differs" in _codes(result.diagnostics)
    # Projeto que já tem conteúdo não recebe outra importação.
    with pytest.raises(ImportRejected):
        import_pilot(
            db, store, mini_package.root, mode="copy", target_project_id=project.id, allow_duplicate=True
        )


def test_raiz_inexistente_e_tolerada(tmp_path):
    assert discover_packages((Path(tmp_path / "nao-existe"),)) == []


def test_nome_sugerido_vem_do_id_do_video(db, store):
    from alterlife.imports.pilot import suggested_name

    assert suggested_name(PILOT, "https://www.tiktok.com/@watch_dashcam/video/7647297738756967710") == (
        "Piloto 7647297738756967710"
    )
    assert suggested_name(PILOT, None) == "Piloto piloto"
    result = import_pilot(db, store, PILOT, mode="link")
    assert get_workspace(db, store, result.project_id).project.name == "Piloto 7647297738756967710"


def test_pacote_sem_falas_fica_com_transcricao_pendente(db, store, mini_package):
    (mini_package.root / "transcricao_whisper.json").unlink()
    for scene in mini_package.scenes:
        scene["_seg_idx"] = []
    mini_package.write()
    (mini_package.root / "transcricao_whisper.json").unlink()
    result = import_pilot(db, store, mini_package.root, mode="copy")
    assert "transcript_pending" in _codes(result.diagnostics)
    ws = get_workspace(db, store, result.project_id)
    assert ws.segments == [] and len(ws.blocks) == 2
    assert ws.project.transcript_revision == 0


def test_transcricao_ausente_e_reconstruida_sem_duplicar(db, store, mini_package):
    (mini_package.root / "transcricao_whisper.json").unlink()
    result = import_pilot(db, store, mini_package.root, mode="copy")
    assert "transcript_from_storyboard" in _codes(result.diagnostics)
    ws = get_workspace(db, store, result.project_id)
    # A fala que aparece nos dois blocos do storyboard vira um único registro.
    assert [s.text for s in ws.segments] == ["Primeira fala.", "Fala que cruza o limite.", "Última fala."]
    assert ws.segments[1].crosses_boundary
