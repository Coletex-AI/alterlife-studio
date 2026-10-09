"""F2-27: edição profissional dentro do Estúdio. Plano → ASS (blocos, destaque, ``alto``, nomes), deslocamento de
``tempo: master``, limites da skill, volume em −14 LUFS (±1 LU) e o rascunho automático a partir de um projeto de
teste (obra autoral sintética), até o MP4 editado e a revisão dos 7 itens. Mídia sintética curta (FFmpeg lavfi)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from alterlife.api.app import create_app
from alterlife.authored import script as authored
from alterlife.domain.authored import AuthoredScriptPropose
from alterlife.domain.editing import EditPlan
from alterlife.editing.jobs import EditingHandlers
from alterlife.editing.render import ass_text, blocos, render_edit, to_edit_time
from alterlife.jobs import service as jobs
from alterlife.jobs.worker import Worker
from alterlife.timeline.jobs import AssemblyHandlers
from midia_sintetica import FFMPEG, FFPROBE, needs_ffmpeg
from montagem_autoral_apoio import blocos as blocos_da_obra
from montagem_autoral_apoio import clipe, importar, linha
from obra_autoral_apoio import aprovar_roteiros, cena, decidir, elenco, fontes, projeto_vazio

BASE = "http://127.0.0.1:8742"


def _dialogos(ass: str, estilo: str | None = None) -> list[str]:
    lines = [x for x in ass.splitlines() if x.startswith("Dialogue:")]
    return [x for x in lines if estilo is None or x.split(",")[3] == estilo]


# ---------------------------------------------------------------- plano → ASS


def test_blocos_de_ate_4_palavras_juntam_a_palavra_solta_do_fim_e_cobrem_a_fala() -> None:
    out = blocos("Eu sei o que você fez ontem mesmo aqui", 1.0, 5.0)
    assert [x for _, _, x in out] == ["Eu sei o que", "você fez ontem mesmo aqui"]
    assert out[0][0] == 1.0 and out[-1][1] == pytest.approx(5.0)
    assert out[0][1] == pytest.approx(1.0 + 4.0 * len("Eu sei o que") / (12 + 25))
    # fim de frase no bloco anterior: a palavra solta fica sozinha (é outra frase)
    assert [x for _, _, x in blocos("Eu sei o que você fez! Ontem", 0, 3)] == ["Eu sei o que", "você fez!", "Ontem"]


def test_ass_destaque_alto_nomes_gancho_e_chamada() -> None:
    plan = {
        "duracao_s": 10.0,
        "destaques": ["Limão"],
        "falas": [
            {"inicio": 2.5, "fim": 4.0, "texto": "Cadê o Limão, mãe?"},
            {"inicio": 5.0, "fim": 6.0, "texto": "Tem uma folha aqui.", "alto": True},
        ],
        "gancho": {"texto": "O pai armou\\Npara o filho!", "fim": 2.0},
        "cta_final": {"texto": "Amanhã: o valor\\Ndo Limão!", "inicio": 8.5},
        "nomes": [
            {"t": 0.5, "nome": "MORANGO", "papel": "a filha ambiciosa"},
            {"t": 6.0, "nome": "LIMÃO", "lado": "direita"},
        ],
    }
    ass = ass_text(plan, 10.0)
    destaque, fala = _dialogos(ass, "Destaque"), _dialogos(ass, "Fala")
    assert len(destaque) == 1 and destaque[0].endswith("Cadê o Limão, mãe?")  # “Limão,” sem a vírgula conta
    assert len(fala) == 1 and "{\\an8\\pos(360,230)}" in fala[0] and fala[0].endswith("Tem uma folha aqui.")
    morango, limao = _dialogos(ass, "Nome")
    # a etiqueta nunca entra antes do fim do gancho; do lado de quem é; papel na 2ª linha
    assert morango.startswith("Dialogue: 1,0:00:02.00,0:00:04.60,") and "\\an7\\pos(36,250)" in morango
    assert morango.endswith("MORANGO\\N{\\fs30\\c&H00FFFFFF&}a filha ambiciosa")
    assert limao.startswith("Dialogue: 1,0:00:06.00,0:00:08.60,") and "\\an9\\pos(684,250)" in limao
    (gancho,) = _dialogos(ass, "Gancho")
    assert gancho.startswith("Dialogue: 2,0:00:00.00,0:00:02.00,") and gancho.endswith("O pai armou\\Npara o filho!")
    (cta,) = _dialogos(ass, "CTA")
    assert cta.startswith("Dialogue: 2,0:00:08.50,0:00:10.00,")


def test_texto_do_plano_nao_abre_comando_do_ass_nem_quebra_a_linha() -> None:
    plan = EditPlan.model_validate({
        "duracao_s": 5, "falas": [{"inicio": 0, "fim": 2, "texto": "Olha {\\b1}isso\naqui"}],
        "gancho": {"texto": "Linha um\nLinha {dois}"},
    })  # fmt: skip
    assert plan.falas[0].texto == "Olha \\b1isso aqui"
    assert plan.gancho is not None and plan.gancho.texto == "Linha um\\NLinha dois"
    assert len(_dialogos(ass_text(plan.model_dump(mode="json", exclude_none=True), 5))) == 2


# ---------------------------------------------------------------- tempo: master e campos do PLANO


def test_tempo_master_desloca_falas_batidas_cortes_nomes_musica_e_chamada_pelo_corte() -> None:
    plano_editor_pro = {  # PLANO do editor_pro.py como está: fonte, nome e musica.arquivo são ignorados
        "nome": "EP02-edicao-pro", "fonte": "C:/qualquer/master.mp4", "tempo": "master", "corte_inicio_s": 0.5,
        "duracao_s": 9.5, "falas": [{"inicio": 0.2, "fim": 1.5, "texto": "Oi."}, {"inicio": 3.0, "fim": 4.0,
        "texto": "Tchau.", "alto": True}], "gancho": {"texto": "Gancho", "fim": 2.0},
        "cta_final": {"texto": "Amanhã!", "inicio": 8.5}, "nomes": [{"t": 2.5, "nome": "LIMÃO"}],
        "cortes": [{"t": 6.0, "tipo": "flash"}], "batidas": [{"t": 1.0, "tipo": "zoom", "dur": 0.9, "forca": 0.12,
        "sfx": "impacto", "sfx_db": -12}],
        "musica": {"arquivo": "C:/x.wav", "ganho_db": -4, "silencios": [[5.0, 0.5]], "riser_ate": [5.4]},
    }  # fmt: skip
    plan = EditPlan.model_validate(plano_editor_pro)
    dumped = plan.model_dump(mode="json", exclude_none=True)
    assert "fonte" not in dumped and "nome" not in dumped and "arquivo" not in dumped["musica"]
    p = to_edit_time(dumped)
    assert p["tempo"] == "edicao"
    assert [(f["inicio"], f["fim"]) for f in p["falas"]] == [(0, 1.0), (2.5, 3.5)]  # início nunca negativo
    assert p["falas"][1]["alto"] is True
    assert p["batidas"][0]["t"] == 0.5 and p["cortes"][0]["t"] == 5.5 and p["nomes"][0]["t"] == 2.0
    assert p["musica"]["silencios"] == [[4.5, 0.5]] and p["musica"]["riser_ate"] == [4.9]
    assert p["cta_final"]["inicio"] == 8.0 and p["gancho"]["fim"] == 2.0  # o gancho é sempre 0 → fim
    assert to_edit_time(p) == p  # deslocar de novo não muda nada


@pytest.mark.parametrize(
    ("batida", "trecho"),
    [
        ({"t": 1, "tipo": "zoom", "forca": 0.2}, "limite é 0.16"),
        ({"t": 1, "tipo": "tremor", "dur": 0.8, "forca": 10}, "limite é 0.6 s"),
        ({"t": 1, "tipo": "tremor", "forca": 15}, "less than or equal to 14"),
        ({"t": 1, "tipo": "zoom_lento", "forca": 0.05}, "precisa da duração"),
    ],
    ids=["zoom-forte", "tremor-longo", "tremor-forte", "zoom-lento-sem-duracao"],
)
def test_limites_da_skill_recusam_a_batida(batida, trecho) -> None:
    with pytest.raises(ValidationError) as exc:
        EditPlan.model_validate({"duracao_s": 5, "batidas": [batida]})
    assert trecho in str(exc.value)


# ---------------------------------------------------------------- volume (FFmpeg)


def _fonte(tmp_path: Path, amplitude: float, segundos: float = 4.0) -> Path:
    path = tmp_path / f"fonte-{amplitude}.mp4"
    tone = f"{amplitude}*sin(2*PI*440*t)*(0.6+0.4*sin(2*PI*3*t))"
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-t", str(segundos), "-i",
         "testsrc2=size=144x256:rate=30", "-f", "lavfi", "-t", str(segundos), "-i",
         f"aevalsrc='{tone}|{tone}':s=48000:d={segundos}", "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
         "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(path)],
        check=True, timeout=120,
    )  # fmt: skip
    return path


def _trilha(tmp_path: Path, segundos: float = 5.0) -> Path:
    path = tmp_path / "trilha.wav"
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
         f"aevalsrc='0.4*sin(2*PI*220*t)|0.4*sin(2*PI*330*t)':s=44100:d={segundos}", str(path)],
        check=True, timeout=60,
    )  # fmt: skip
    return path


@needs_ffmpeg
@pytest.mark.parametrize("amplitude", [0.01, 0.9], ids=["fonte-baixa", "fonte-alta"])
def test_mp4_editado_fica_em_menos_14_lufs_dentro_de_1_lu(tmp_path, amplitude) -> None:
    plan = EditPlan.model_validate({
        "duracao_s": 3.5, "tempo": "master", "corte_inicio_s": 0.5,
        "falas": [{"inicio": 0.6, "fim": 2.0, "texto": "A herança é minha, Limão!"}], "destaques": ["herança"],
        "gancho": {"texto": "Teste\\Nde volume", "fim": 1.0}, "cortes": [{"t": 2.0, "tipo": "flash"}],
        "batidas": [{"t": 1.0, "tipo": "zoom", "dur": 0.6, "forca": 0.12, "sfx": "impacto", "sfx_db": -6},
                    {"t": 2.6, "tipo": "tremor", "dur": 0.3, "forca": 8, "sfx": "pop"}],
        "musica": {"ganho_db": -4, "silencios": [[2.5, 0.5]], "riser_ate": [3.0]},
    }).model_dump(mode="json", exclude_none=True)  # fmt: skip
    out = render_edit(
        FFMPEG, plan, _fonte(tmp_path, amplitude), _trilha(tmp_path), tmp_path / "saida", "teste", tmp_path / "sfx"
    )
    m = out["medidas"]
    assert m["I_LUFS"] == pytest.approx(-14, abs=1.0), m
    assert m["pico_dBTP"] <= -1.0, m
    pasta = tmp_path / "saida"
    for name in (out["file"], out["sheet"], out["sheet_start"], out["ass"]):
        assert (pasta / name).is_file()
    assert sorted(p.name for p in (tmp_path / "sfx").iterdir()) == sorted(
        f"{n}.wav" for n in ("whoosh", "impacto", "pop", "brilho", "boing", "riser")
    )
    probe = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
         "-of", "json", str(pasta / out["file"])], capture_output=True, text=True, check=True,
    )  # fmt: skip
    assert '"width": 720' in probe.stdout and '"height": 1280' in probe.stdout
    assert float(probe.stdout.split('"duration": "')[1].split('"')[0]) == pytest.approx(3.5, abs=0.1)


# ---------------------------------------------------------------- rascunho automático do projeto → MP4 editado


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


@pytest.fixture
def worker(db, store, settings):
    handlers = {**AssemblyHandlers(db, store, settings).as_dict(), **EditingHandlers(db, store, settings).as_dict()}
    return Worker(db, handlers, lease_s=60, poll_s=0.1)


def _obra_com_promessa(db, store):
    """Três cenas de 2 s: entrada de manhã (Framboesa e a mãe) → entrada à tarde (troca de cenário) → a revelação,
    no mesmo cenário, com a Ameixa entrando. A promessa na tela está na sinopse, como nos roteiros da série."""
    e = elenco(db, store, projeto_vazio(db))
    tarde = {"entity_id": e.ids["entrada"], "variant_id": e.variants["tarde"]}
    aluna = {"entity_id": e.ids["framboesa"], "variant_id": e.variants["aluna"]}
    cenas = [
        cena(e, "Na entrada", 2, [("Mãe, segura a caixa.", 0.2, 1.4)]),
        cena(e, "A troca", 2, [("Ninguém vai saber.", 0.3, 1.5)], setting=tarde, cast=[aluna]),
        cena(e, "Revelação: a caixa abre", 2, [("A caixa é da mãe!", 0.2, 1.5)], setting=tarde,
             cast=[aluna, {"entity_id": e.ids["ameixa"], "variant_id": None}]),
    ]  # fmt: skip
    story = {
        "title": "O bolo da mãe (ensaio)", "logline": "Uma aluna troca o bolo da mãe.",
        "synopsis": "Ensaio técnico.\n**Promessa na tela (0–2 s):** “Ela trocou o bolo da mãe! 😱”",
        "cast": [{"entity_id": e.ids["framboesa"], "variant_id": None}],
    }  # fmt: skip
    data = AuthoredScriptPropose(expected_revision=0, story=story, scenes=cenas, sources_read=fontes(db, e.project_id))
    authored.propose_script(db, e.project_id, data, "Claude Code (teste)", "agent")
    decidir(db, e.project_id)
    aprovar_roteiros(db, e.project_id)
    return e


def _mp4_final(client, db, store, worker, tmp_path) -> str:
    e = _obra_com_promessa(db, store)
    b = blocos_da_obra(db, e.project_id)
    for key in ("c01", "c02", "c03"):
        # som até 1,6 s (as falas cabem) e 0,4 s de silêncio: a medição por energia separa fala de fundo
        importar(client, e.project_id, b[key]["id"], clipe(tmp_path, key, 2.0, [(0.1, 1.6)]))
    t = linha(client, e.project_id)
    r = client.post(f"/api/projects/{e.project_id}/assembly/final",
                    json={"expected_timeline_sha256": t["timeline_sha256"], "acknowledged_junctions": []})  # fmt: skip
    assert r.status_code == 201, r.text
    t = linha(client, e.project_id)
    r = client.post(f"/api/projects/{e.project_id}/assembly/final-mp4",
                    json={"expected_snapshot_sha256": t["snapshots"]["adaptation"]})  # fmt: skip
    assert r.status_code == 202, r.text
    worker.run_once()
    assert jobs.get_job(db, r.json()["job_id"]).status == "succeeded"
    return e.project_id


@needs_ffmpeg
def test_rascunho_automatico_do_projeto_e_mp4_editado_com_revisao(client, db, store, worker, tmp_path) -> None:
    project_id = _mp4_final(client, db, store, worker, tmp_path)
    view = client.get(f"/api/projects/{project_id}/editing").json()
    assert view["plan"] is None and len(view["sources"]) == 1
    source = view["sources"][0]

    r = client.get(f"/api/projects/{project_id}/editing/draft")
    assert r.status_code == 200, r.text
    plan = r.json()["plan"]
    assert plan["fonte_id"] == source["output_id"] and plan["duracao_s"] == pytest.approx(6.0, abs=0.05)
    assert [(f["inicio"], f["fim"], f["texto"]) for f in plan["falas"]] == [
        (0.2, 1.4, "Mãe, segura a caixa."), (2.3, 3.5, "Ninguém vai saber."), (4.2, 5.5, "A caixa é da mãe!"),
    ]  # fmt: skip
    assert plan["cortes"] == [{"t": 2.0, "tipo": "flash", "sfx_db": -8}]  # só a troca manhã → tarde
    assert [(n["t"], n["nome"], n.get("lado")) for n in plan["nomes"]] == [
        (0.0, "FRAMBOESA", None), (0.0, "DONA MELANCIA", "direita"), (4.0, "AMEIXA", None),
    ]  # fmt: skip
    assert plan["gancho"] == {"texto": "Ela trocou o\\Nbolo da mãe!", "fim": 2.0}  # sem emoji, em duas linhas
    beats = [(b["t"], b["tipo"], b.get("forca"), b.get("sfx")) for b in plan["batidas"]]
    assert beats == [
        (0.2, "zoom", 0.1, None), (2.3, "zoom", 0.1, None),  # começo das falas (a da revelação fica com o pacote)
        (4.0, "flash", None, None), (4.0, "zoom", 0.16, "brilho"),
    ]  # fmt: skip
    assert plan["musica"]["silencios"] == [[3.5, 0.5]] and plan["musica"]["riser_ate"] == [3.9]
    assert plan["musica"]["trilha_id"] is None  # sem trilha no projeto, sem música
    assert plan["destaques"] == ["Ameixa", "Melancia", "Framboesa"]

    track = client.post(
        f"/api/projects/{project_id}/editing/tracks",
        params={"nome": "Pomar (original)", "origem": "composta para a série (teste)", "serie": "true"},
        content=_trilha(tmp_path, 7.0).read_bytes(),
    )
    assert track.status_code == 201, track.text
    assert client.get(f"/api/projects/{project_id}/editing/draft").json()["plan"]["musica"]["trilha_id"] == (
        track.json()["id"]
    )

    plan["musica"]["trilha_id"] = track.json()["id"]
    plan["cta_final"] = {"texto": "Amanhã: o troco!", "inicio": 4.6}
    saved = client.put(f"/api/projects/{project_id}/editing/plan", json={"expected_revision": 0, "plan": plan})
    assert saved.status_code == 200, saved.text
    assert saved.json()["plan"]["revision"] == 1 and saved.json()["problems"] == []
    stale = client.put(f"/api/projects/{project_id}/editing/plan", json={"expected_revision": 0, "plan": plan})
    assert stale.status_code == 409

    started = client.post(f"/api/projects/{project_id}/editing/renders", json={"expected_revision": 1})
    assert started.status_code == 202, started.text
    assert worker.run_once() == started.json()["job_id"]
    job = jobs.get_job(db, started.json()["job_id"])
    assert job.status == "succeeded", job
    (render,) = client.get(f"/api/projects/{project_id}/editing").json()["renders"]
    assert render["status"] == "gerado" and render["file_ok"] and render["track_id"] == track.json()["id"]
    assert render["measures"]["I_LUFS"] == pytest.approx(-14, abs=1.0) and render["on_target"]
    for which in ("video", "folha", "folha-inicio", "legendas"):
        assert client.get(f"/api/edit-renders/{render['id']}/files/{which}").status_code == 200
    # o mesmo pedido reaproveita a tarefa
    again = client.post(f"/api/projects/{project_id}/editing/renders", json={"expected_revision": 1})
    assert again.json() == {"job_id": started.json()["job_id"], "reused": True}

    url = f"/api/edit-renders/{render['id']}/review"
    early = client.post(url, json={"items": [{"key": 1, "ok": True}], "ready": True})
    assert early.status_code == 422 and early.json()["detail"]["code"] == "review_incomplete"
    items = [{"key": k, "ok": True, "note": "conferido na folha" if k == 2 else None} for k in range(1, 8)]
    done = client.post(url, json={"items": items, "ready": True, "note": "ensaio"})
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["status"] == "pronto_para_postar" and body["ready_blockers"] == []
    assert body["review"][4]["auto"] is True and body["review"][6]["auto"] is True
    back = client.post(url, json={"items": [{"key": 3, "ok": False, "note": "zoom corta a coroa"}]})
    assert back.json()["status"] == "gerado" and back.json()["review"][2]["ok"] is False
