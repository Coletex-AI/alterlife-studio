"""M02: conjunto Fenaky (pasta sintética) e busca Pexels (HTTP SIMULADO, sem rede) no banco de movimentos."""

from __future__ import annotations

import io
import json
from dataclasses import replace
from pathlib import Path
from urllib.error import URLError

import pytest

from alterlife.domain.errors import ImportRejected
from alterlife.domain.influencer import MotionChecks, MotionPatch, PexelsImport
from alterlife.influencer import motions, referencias
from alterlife.storage.media import sha256_file
from influencer_apoio import ACTOR, FFMPEG, character, make_clip

pytestmark = pytest.mark.skipif(not FFMPEG, reason="FFmpeg necessário")


def _recipe(key: str, categoria: str, formato: str = "9:16", maximo: int = 1) -> dict:
    return {
        "id": key, "versao": 3, "titulo": f"Receita {key}", "categoria": categoria, "formato": formato, "duracao": 5,
        "elenco": {"minimo": 1, "maximo": maximo, "papeis": [{"papel": "Personagem principal", "acao": "gira"}]},
        "promptVisivel": f"@Imagem1 faz {key}", "melhorNoTrocarPersonagem": True,
    }  # fmt: skip


@pytest.fixture
def fenaky(tmp_path: Path) -> Path:
    root = tmp_path / "referencias-fenaky"
    playback = root / "videos" / "playback"
    make_clip(playback / "001-0.mp4", 4, audio=False)
    make_clip(playback / "002-0.mp4", 12, size="256x144", audio=False)
    # O conjunto real tem vídeos idênticos com receitas diferentes (ex.: 001-1 = 012-0).
    (playback / "004-0.mp4").write_bytes((playback / "002-0.mp4").read_bytes())
    recipes = [
        _recipe("001-0", "danca"),
        _recipe("002-0", "acao-cinematica", "16:9", 2),
        _recipe("003-0", "lifestyle"),
        _recipe("004-0", "esporte", "16:9", 3),
    ]
    (root / "recipes.json").write_text(json.dumps(recipes, ensure_ascii=False), encoding="utf-8")
    return root


def test_fenaky_importa_com_receita_e_licenca_e_nao_duplica(db, store, settings, fenaky):
    project, _ = character(db, store)
    # Um dos vídeos já estava no banco (subido à mão): não entra de novo, só ganha a receita.
    manual = motions.import_motion(
        db, store, settings, project, fenaky / "videos" / "playback" / "001-0.mp4", original_name="x.mp4",
        title="Subido à mão", kind="gesto", rights="own", origin="", performer="Ana", rights_note="", actor=ACTOR,
    )  # fmt: skip
    conf = replace(settings, fenaky_dir=fenaky)

    first = referencias.import_fenaky(db, store, conf, project, ACTOR)
    assert (first.total, first.imported, first.linked, first.already) == (4, 1, 2, 0)
    assert first.failed == ["003-0: vídeo não encontrado em videos/originais nem em videos/playback"]
    assert first.playback == ["001-0", "002-0", "004-0"]  # sem manifesto de originais

    again = referencias.import_fenaky(db, store, conf, project, ACTOR)
    assert (again.imported, again.linked, again.already) == (0, 0, 3)
    bank = motions.list_motions(db, project)
    assert len(bank) == 2

    refs = {r.motion_id: r for r in referencias.list_references(db, store, project)}
    assert refs[manual.id].keys == ["fenaky:001-0"] and refs[manual.id].recipes[0].categoria == "danca"
    [wide] = [m for m in bank if m.id != manual.id]
    assert refs[wide.id].keys == ["fenaky:002-0", "fenaky:004-0"]
    recipe, twin = refs[wide.id].recipes
    assert (recipe.titulo, recipe.pessoas_max, recipe.prompt_visivel) == (
        "Receita 002-0",
        2,
        "@Imagem1 faz 002-0",
    )
    assert recipe.papeis[0].acao == "gira" and (twin.categoria, twin.pessoas_max) == ("esporte", 3)
    assert (wide.title, wide.kind, wide.rights, wide.origin) == (
        "Receita 002-0", "gesto", "licensed", "Fenaky · 002-0",
    )  # fmt: skip
    assert wide.rights_note == referencias.FENAKY_LICENSE
    # A conferência de sempre continua valendo: deitado é impedido; trecho inicial de até 10 s.
    assert not wide.compat.aspect_ok and any("9:16" in b for b in wide.compat.blockers)
    assert wide.trim_end_us - wide.trim_start_us == 10_000_000
    assert not any("licen" in b.lower() for b in wide.compat.blockers)


def test_fenaky_prefere_original_conferido_e_cai_para_playback(db, store, settings, fenaky):
    project, _ = character(db, store)
    originais = fenaky / "videos" / "originais"
    alta = make_clip(originais / "001-0.mp4", 4, size="288x512", audio=False)
    make_clip(
        originais / "002-0.mp4", 3, audio=False
    )  # SHA-256 diferente do manifesto: não vale como original
    leve = make_clip(originais / "003-0-copia-leve.mp4", 3, audio=False)
    sha = {p: sha256_file(p)[0] for p in (alta, leve)}
    manifesto = {
        "itens": [
            {"id": "001-0", "arquivo": "videos/originais/001-0.mp4", "sha256": sha[alta]},
            {"id": "002-0", "arquivo": "videos/originais/002-0.mp4", "sha256": "0" * 64},
            {"id": "004-0", "arquivo": "../fora.mp4", "sha256": "0" * 64},  # fora da pasta: ignorado
        ],
        "faltando": ["003-0"],
        "substituicoes": [
            {"id": "003-0", "arquivo": "videos/originais/003-0-copia-leve.mp4", "sha256": sha[leve]}
        ],
    }
    (originais / "manifesto-originais.json").write_text(json.dumps(manifesto), encoding="utf-8")

    result = referencias.import_fenaky(db, store, replace(settings, fenaky_dir=fenaky), project, ACTOR)
    assert (result.imported, result.linked, result.failed) == (3, 1, [])
    assert result.playback == ["002-0", "004-0"]
    by_origin = {m.origin: m for m in motions.list_motions(db, project)}
    assert by_origin["Fenaky · 001-0"].original_sha256 == sha[alta]
    assert (by_origin["Fenaky · 001-0"].width, by_origin["Fenaky · 001-0"].height) == (288, 512)
    assert by_origin["Fenaky · 003-0"].original_sha256 == sha[leve]
    assert by_origin["Fenaky · 002-0"].original_sha256 == sha256_file(fenaky / "videos/playback/002-0.mp4")[0]


def _manifest(folder: Path, files: dict[str, Path]) -> None:
    itens = [
        {"id": k, "arquivo": p.relative_to(folder).as_posix(), "sha256": sha256_file(p)[0]}
        for k, p in files.items()
    ]
    (folder / referencias.ORIGINALS_MANIFEST).write_text(json.dumps({"itens": itens}), encoding="utf-8")


def test_fenaky_original_que_chega_depois_vira_revisao_do_mesmo_movimento(db, store, settings, fenaky):
    """T62: o movimento que entrou pela cópia leve ganha o original numa revisão nova; nunca um segundo movimento."""
    project, _ = character(db, store)
    conf = replace(settings, fenaky_dir=fenaky)
    referencias.import_fenaky(db, store, conf, project, ACTOR)  # sem originais: tudo pela cópia leve
    by_origin = {m.origin: m for m in motions.list_motions(db, project)}
    light, twin = (
        by_origin["Fenaky · 001-0"],
        by_origin["Fenaky · 002-0"],
    )  # 002-0 e 004-0: a mesma cópia leve
    checked = motions.update_motion(db, store, settings, light.id, MotionPatch(
        expected_revision=1, trim_start_us=1_000_000, trim_end_us=3_000_000,
        checks=MotionChecks(full_body=True, single_person=True),
    ), ACTOR)  # fmt: skip
    originais = fenaky / "videos" / "originais"
    files = {
        "001-0": make_clip(originais / "001-0.mp4", 4, size="288x512", audio=False),
        "002-0": make_clip(
            originais / "002-0.mp4", 9, size="512x288", audio=False
        ),  # outro vídeo: 9 s ≠ 12 s
        "004-0": make_clip(originais / "004-0.mp4", 12, size="384x216", audio=False),
    }
    _manifest(fenaky, files)

    result = referencias.import_fenaky(db, store, conf, project, ACTOR)
    assert (result.imported, result.upgraded, result.playback) == (0, ["001-0", "004-0"], [])
    assert (
        result.failed[0].startswith("002-0: original não substituiu a cópia leve")
        and "não é o mesmo" in result.failed[0]
    )
    bank = {m.id: m for m in motions.list_motions(db, project)}
    assert set(bank) == {light.id, twin.id}
    upgraded = bank[light.id]
    assert upgraded.original_sha256 == sha256_file(files["001-0"])[0] and (
        upgraded.width,
        upgraded.height,
    ) == (288, 512)
    assert upgraded.revision == checked.revision + 1 and upgraded.derived.revision == upgraded.revision
    assert (upgraded.trim_start_us, upgraded.trim_end_us) == (1_000_000, 3_000_000)
    assert (upgraded.checks.full_body, upgraded.checks.single_person, upgraded.checks.no_cuts) == (
        True,
        True,
        None,
    )
    assert motions.motion_revisions(db, light.id)[0].change_kind == "original"
    served, _ = motions.motion_file(db, store, light.id, "original")
    assert sha256_file(served)[0] == upgraded.original_sha256
    assert (
        sha256_file(served.with_name("original.mp4"))[0] == light.original_sha256
    )  # a cópia leve fica no histórico
    # O gêmeo recusado no 002-0 recebe o original do 004-0, que é o mesmo vídeo.
    assert bank[twin.id].original_sha256 == sha256_file(files["004-0"])[0] and bank[twin.id].revision == 2
    refs = {r.motion_id: r.keys for r in referencias.list_references(db, store, project)}
    assert refs[twin.id] == ["fenaky:002-0", "fenaky:004-0"]

    again = referencias.import_fenaky(db, store, conf, project, ACTOR)
    assert (again.imported, again.upgraded) == (0, [])
    # Sem o manifesto, a cópia leve volta a ser o arquivo achado: a receita continua no movimento que já tem o original.
    (fenaky / referencias.ORIGINALS_MANIFEST).unlink()
    fallback = referencias.import_fenaky(db, store, conf, project, ACTOR)
    assert (fallback.imported, fallback.upgraded) == (0, [])
    assert {m.id: m.revision for m in motions.list_motions(db, project)} == {
        light.id: upgraded.revision,
        twin.id: 2,
    }


def test_fenaky_sem_pasta_diz_onde_configurar(db, store, settings, tmp_path):
    project, _ = character(db, store)
    with pytest.raises(Exception, match="ALTERLIFE_FENAKY_DIR"):
        referencias.import_fenaky(db, store, replace(settings, fenaky_dir=tmp_path / "nada"), project, ACTOR)


def test_galeria_padrao_ao_lado_do_repositorio_senao_dentro_do_clone(tmp_path, monkeypatch):
    from alterlife import config

    beside, inside = tmp_path / "producao" / "referencias-fenaky", tmp_path / "clone" / "referencias" / "fenaky"
    monkeypatch.setattr(config, "BESIDE_REPO_FENAKY_DIR", beside)
    monkeypatch.setattr(config, "IN_REPO_FENAKY_DIR", inside)
    assert config.default_fenaky_dir() == inside  # clone novo: o instalar-tudo.bat baixa a galeria para cá
    beside.mkdir(parents=True)
    (beside / "recipes.json").write_text("[]", encoding="utf-8")
    assert config.default_fenaky_dir() == beside  # quem já tinha a pasta ao lado continua com ela


class _Response(io.BytesIO):
    def __enter__(self):  # noqa: ANN204
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def _pexels_video(video_id: int) -> dict:
    return {
        "id": video_id, "url": f"https://www.pexels.com/video/mulher-dancando-na-rua-{video_id}/", "duration": 8,
        "width": 1080, "height": 1920, "image": "https://images.pexels.com/videos/1/capa.jpg",
        "user": {"name": "Fulana Foto"},
        "video_files": [
            {"file_type": "video/mp4", "width": 360, "height": 640, "link": "https://videos.pexels.com/p/360.mp4"},
            {"file_type": "video/mp4", "width": 720, "height": 1280, "link": "https://videos.pexels.com/p/720.mp4"},
            {"file_type": "video/mp4", "width": 2160, "height": 3840, "link": "https://videos.pexels.com/p/4k.mp4"},
        ],
    }  # fmt: skip


def test_pexels_sem_chave_nao_busca_e_com_chave_importa_licenciado(
    db, store, settings, tmp_path, monkeypatch
):
    project, _ = character(db, store)
    clip = make_clip(tmp_path / "pexels.mp4", 5, audio=False).read_bytes()
    calls: list[tuple[str, str | None]] = []

    def fake_urlopen(request, timeout):  # noqa: ANN001, ANN202
        calls.append((request.full_url, request.get_header("Authorization")))
        url = request.full_url
        if "/search?" in url:
            return _Response(json.dumps({"total_results": 1, "videos": [_pexels_video(77)]}).encode())
        if url.endswith("/videos/77"):
            return _Response(json.dumps(_pexels_video(77)).encode())
        if url == "https://videos.pexels.com/p/720.mp4":
            return _Response(clip)
        raise URLError("inesperado")

    monkeypatch.setattr(referencias, "urlopen", fake_urlopen)
    empty = referencias.search_pexels(settings, "dança")
    assert not empty.configured and empty.videos == [] and calls == []
    assert empty.key_path.endswith(str(Path("segredos") / "pexels.key"))

    key = referencias.pexels_key_path(settings)
    key.parent.mkdir(parents=True)
    key.write_text("chave-secreta\n", encoding="utf-8")
    found = referencias.search_pexels(settings, "dança")
    assert "chave-secreta" not in found.model_dump_json()
    assert found.configured and found.total == 1 and calls[-1][1] == "chave-secreta"
    assert "orientation=portrait" in calls[-1][0]
    video = found.videos[0]
    assert (video.title, video.author, video.preview_url) == (
        "Mulher dancando na rua", "Fulana Foto", "https://videos.pexels.com/p/360.mp4",
    )  # fmt: skip

    made = referencias.import_pexels(db, store, settings, project, PexelsImport(video_id=77), ACTOR)
    assert calls[-1][0] == "https://videos.pexels.com/p/720.mp4"  # vertical até 1080 px, o maior
    assert (made.rights, made.rights_note, made.title) == (
        "licensed",
        referencias.PEXELS_LICENSE,
        "Mulher dancando na rua",
    )
    assert "Fulana Foto" in made.origin and made.compat.aspect_ok
    again = referencias.import_pexels(db, store, settings, project, PexelsImport(video_id=77), ACTOR)
    assert again.id == made.id and len(motions.list_motions(db, project)) == 1
    [ref] = referencias.list_references(db, store, project)
    assert (ref.keys, ref.author, ref.recipes) == (["pexels:77"], "Fulana Foto", [])


def test_pexels_so_baixa_de_endereco_do_pexels(tmp_path):
    with pytest.raises(ImportRejected):
        referencias._download("https://exemplo.com/video.mp4", tmp_path / "x.mp4")
    with pytest.raises(ImportRejected):
        referencias._download("http://videos.pexels.com/video.mp4", tmp_path / "x.mp4")
    assert not (tmp_path / "x.mp4").exists()
