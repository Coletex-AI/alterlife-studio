"""Regressões L20: evidências temporais e preservação de propostas humanas/agentes."""
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from alterlife.laboratory import jobs as link_jobs
from alterlife.laboratory.download_runner import baixar_link
from alterlife.laboratory.link_analysis import (
    LeituraVisual,
    SelecaoFicha,
    conferir_observacoes,
    montar_proposta,
)
from alterlife.laboratory.media_runner import alinhar_segmento, extrair
from alterlife.laboratory.models import FichaPropostaIn
from alterlife.laboratory.service import (
    get_connection,
    init_laboratory_db,
    obter_ficha_referencia,
    salvar_ficha_proposta,
)


@pytest.mark.parametrize("revisada", [False, True])
def test_proposta_existente_nunca_e_substituida(tmp_path: Path, revisada: bool):
    path = tmp_path / "lab.sqlite3"
    init_laboratory_db(path)
    with get_connection(path) as conn:
        first = salvar_ficha_proposta(conn, FichaPropostaIn(
            codigo_referencia="ref_rico_mendigo", titulo_ficha="Proposta original", origem_sessao="revisor",
        ))
        if revisada:
            conn.execute("UPDATE fichas_dramaticas SET estado_revisao='revisada', revisado_por='pessoa', revisado_em='2026-10-10' WHERE id=?", (first.id,))
            conn.commit()
        before = obter_ficha_referencia(conn, "ref_rico_mendigo").model_dump()
        with pytest.raises(ValueError):
            salvar_ficha_proposta(conn, FichaPropostaIn(
                codigo_referencia="ref_rico_mendigo", titulo_ficha="Substituição indevida",
            ))
        assert obter_ficha_referencia(conn, "ref_rico_mendigo").model_dump() == before


def test_dois_proponentes_concorrentes_preservam_o_primeiro(tmp_path):
    path = tmp_path / "lab.sqlite3"
    init_laboratory_db(path)
    def propor(titulo):
        with get_connection(path) as conn:
            try:
                return salvar_ficha_proposta(conn, FichaPropostaIn(
                    codigo_referencia="ref_rico_mendigo", titulo_ficha=titulo,
                )).titulo_ficha
            except ValueError:
                return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(propor, ["Primeira", "Segunda"]))
    winners = [r for r in results if r is not None]
    assert len(winners) == 1
    with get_connection(path) as conn:
        assert obter_ficha_referencia(conn, "ref_rico_mendigo").titulo_ficha == winners[0]
        assert conn.execute("SELECT COUNT(*) FROM fichas_dramaticas WHERE codigo_referencia='ref_rico_mendigo'").fetchone()[0] == 1


@pytest.mark.parametrize("mensagem", ["private video 403", "video deleted 429", "Video not available; 403", "This video is not available; 403"])
def test_post_definitivo_nao_troca_proxy_nem_reenvia(tmp_path, mensagem):
    class Falha(Exception):
        pass
    calls = []
    def download(url, destino, **kwargs):
        calls.append(url)
        raise Falha(mensagem)
    driver = SimpleNamespace(
        proxies=lambda: ["http://u:s@p1", "http://u:s@p2", "http://u:s@p3"],
        random=SimpleNamespace(randrange=lambda _: 0), _factory=lambda _: lambda opts: None,
        baixar=download, FalhaDownload=Falha, BLOQUEIO=re.compile("403|429"),
    )
    path = tmp_path / "video.mp4"
    first = baixar_link(driver, "https://www.tiktok.com/@x/video/1", path)
    assert first["definitivo"] and first["tentativas"] == 1
    again = baixar_link(driver, first["url"], path)
    assert again == first and calls == [first["url"]]


def _selecao(**changes):
    values = dict(genero=None, tipo_gancho=None, gancho=["v0"], conflito=[], escalada=[], virada=[],
                  desfecho=[], observado_resumo=["v0"], papeis=[], mecanismos=[], cenas=[["v0"]], lacunas=[])
    return SelecaoFicha(**{**values, **changes})


def test_citacoes_usam_tempo_de_origem_e_recusam_fontes_inexistentes():
    fontes = {"q9": {"id": "q9", "natureza": "quadro", "inicio_s": 1.857143, "fim_s": 1.857143}}
    ev = {"v0": {"texto": "Duas pessoas diante da porta.", "fontes": ["q9"], "tipo": "observado"}}
    ficha = montar_proposta("x", _selecao(), ev, fontes, [])
    assert "[q9 @ 1.857 s (quadro)]" in ficha.gancho_desc
    assert ficha.cenas_json[0]["inicio_s"] == 1.857143
    with pytest.raises(ValueError):
        montar_proposta("x", _selecao(virada=["v999"]), ev, fontes, [])
    leitura = LeituraVisual(observacoes=[{"texto": "Cena inventada", "fontes": ["q999"], "tipo": "observado"}])
    with pytest.raises(ValueError):
        conferir_observacoes(leitura, {"q9"})


def test_asr_nao_identifica_aparencia_nem_vira_observacao_visual():
    fontes = {"a0": {"id": "a0", "natureza": "ASR", "inicio_s": 0.2, "fim_s": 1.0}}
    ev = {"a0": {"texto": "Eu sou seu pai.", "fontes": ["a0"], "tipo": "dito"}}
    with pytest.raises(ValueError):
        montar_proposta("x", _selecao(gancho=["a0"], observado_resumo=[], cenas=[],
            papeis=[{"identificacao": ["a0"], "funcao": None}]), ev, fontes, [])
    with pytest.raises(ValueError):
        montar_proposta("x", _selecao(gancho=["a0"], observado_resumo=["a0"], cenas=[]), ev, fontes, [])


def test_quadros_02s_usam_pts_reais_em_taxa_nao_divisivel(tmp_path):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("FFmpeg não instalado")
    ffprobe = str(Path(ffmpeg).with_name("ffprobe.exe" if Path(ffmpeg).suffix == ".exe" else "ffprobe"))
    video = tmp_path / "sete-fps.mp4"
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=64x64:r=7:d=1",
                    "-c:v", "mpeg4", str(video)], check=True)
    info = extrair(video, tmp_path / "material", ffmpeg, ffprobe)
    actual = [q["tempo_s"] for q in info["frames"]]
    assert actual == pytest.approx([0, 2/7, 3/7, 5/7, 6/7], abs=1e-6)
    assert info["duracao_s"] == pytest.approx(1)
    assert actual[1] != 0.2  # Não usa índice*0,2 como se fosse medição de quadro.


@pytest.mark.parametrize("offset, esperado", [(0.5, (0.7, 1.5, 0.8, 0.9)), (-0.5, (0.0, 0.5, 0.0, 0.0))])
def test_tempos_asr_seguem_inicio_da_faixa_relativo_ao_video(offset, esperado):
    segment = SimpleNamespace(start=0.2, end=1.0, text=" fala ", avg_logprob=-0.1, no_speech_prob=0.01,
        words=[SimpleNamespace(start=0.3, end=0.4, word="fala", probability=0.9)])
    got = alinhar_segmento(segment, offset, 0)
    assert (got["start"], got["end"]) == pytest.approx(esperado[:2])
    if offset > 0:
        assert (got["words"][0]["start"], got["words"][0]["end"]) == pytest.approx(esperado[2:])
    else:
        assert got["words"] == []  # Palavra inteiramente anterior ao primeiro quadro, não fonte do vídeo.


def test_job_de_outro_catalogo_nao_aparece_com_id_colidente(tmp_path, settings, db):
    other = replace(settings, laboratory_db_override=tmp_path / "outro-laboratorio.sqlite3")
    url = "https://www.tiktok.com/@fixture/video/123"
    for config in (settings, other):
        init_laboratory_db(config.laboratory_db_path, seed=False)
        with get_connection(config.laboratory_db_path) as conn:
            conn.execute("INSERT INTO referencias(id,codigo,titulo,origem_notion,url_publica,estado,criado_em,atualizado_em) "
                         "VALUES(1,'x','Referência','fixture',?,'so_link','','')", (url + "#trecho",))
    job = link_jobs.jobs.enqueue_job(db, kind=link_jobs.KIND, project_id=None, input_revision=None,
        idempotency_key=link_jobs._key(settings, 1, url), params={"referencia_id": 1, "codigo": "x", "url": url})[0]
    assert link_jobs.latest_job(db, settings, "x").id == job.id
    assert link_jobs.latest_job(db, other, "x") is None
