"""F2-34 — “continuar deste vídeo”: o último quadro nítido do vídeo de A vira o quadro inicial aprovado de B.

Obra autoral de ensaio com clipes sintéticos (FFmpeg lavfi), importados pelo retorno externo e aprovados para uso
provisório. Nada é gerado por modelo; nenhum vídeo do projeto real."""

from __future__ import annotations

import asyncio
import hashlib
import io
import subprocess
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.exports.ffmpeg import montage_args
from alterlife.mcp.server import build_server
from alterlife.production import continuation_media as media
from alterlife.production.flow import CONTINUATION_FROM_START
from alterlife.prompts import service as prompts
from midia_sintetica import FFMPEG, FFPROBE, needs_ffmpeg
from montagem_autoral_apoio import S, blocos, clip_de, importar, linha, obra
from obra_autoral_apoio import aprovar_roteiros, cena, roteiros

BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _clip(tmp_path: Path, name: str, seconds: float, *, source: str = "testsrc2", blur_from: float | None = None) -> Path:
    """144×256 a 30 fps com tom; ``blur_from``: o fim borrado (como o movimento que termina o clipe)."""
    path = tmp_path / f"{name}.mp4"
    video = f"{source}=size=144x256:rate=30"
    vf = ["-vf", f"boxblur=8:4:enable='gte(t,{blur_from})'"] if blur_from is not None else []
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-t", str(seconds), "-i", video,
         "-f", "lavfi", "-t", str(seconds), "-i", "aevalsrc='0.1*sin(2*PI*440*t)|0.1*sin(2*PI*440*t)':s=48000",
         "-map", "0:v", "-map", "1:a", *vf, "-c:v", "libx264", "-preset", "ultrafast", "-g", "30", "-pix_fmt",
         "yuv420p", "-c:a", "aac", "-t", str(seconds), str(path)],
        check=True, timeout=120,
    )  # fmt: skip
    return path


def _clip_from_png(tmp_path: Path, name: str, png: bytes, seconds: float) -> Path:
    """Clipe que começa exatamente no quadro dado (a pose de onde B continua)."""
    still = tmp_path / f"{name}.png"
    still.write_bytes(png)
    path = tmp_path / f"{name}.mp4"
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-framerate", "30", "-t", str(seconds),
         "-i", str(still), "-f", "lavfi", "-t", str(seconds), "-i",
         "aevalsrc='0.1*sin(2*PI*440*t)|0.1*sin(2*PI*440*t)':s=48000", "-map", "0:v", "-map", "1:a", "-c:v",
         "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-t", str(seconds), str(path)],
        check=True, timeout=120,
    )  # fmt: skip
    return path


def _continuar(client, result: dict, **body) -> dict:
    r = client.post(
        f"/api/flow-results/{result['id']}/continuation", json={"expected_revision": result["revision"], **body}
    )
    assert r.status_code == 201, r.text
    return r.json()


def _result(client, project_id: str, result_id: str) -> dict:
    return next(r for r in client.get(f"/api/projects/{project_id}/flow/results").json() if r["id"] == result_id)


def _acao(db, project_id: str, key: str, texto: str) -> None:
    """O roteiro diz o que acontece a seguir (Ação) e o roteiro de produção é aprovado."""
    prompt = roteiros(db, project_id)[key]
    prompts.update_prompt(db, prompt.id, prompt.revision, PromptFieldsPatch(action=texto), "Coletex")
    aprovar_roteiros(db, project_id, [key])


def _gray_sharpness(png: bytes) -> float:
    run = subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-vf", "scale=320:568:flags=area,format=gray",
         "-f", "rawvideo", "pipe:1"],
        input=png, capture_output=True, check=True, timeout=60,
    )  # fmt: skip
    from alterlife.analysis.visual import _measure

    return _measure(run.stdout, 320)[2]


# ------------------------------------------------------------------ quadro


def test_escolhe_o_quadro_mais_nitido_dos_ultimos_meio_segundo_e_registra_qual(tmp_path: Path) -> None:
    path = _clip(tmp_path, "borrado", 3.0, blur_from=2.8)  # os 6 últimos quadros borrados
    selection = media.pick_last_sharp_frame(FFMPEG, path, 3_000_000, 144, 256)
    times = [c.time_us for c in selection.candidates]
    assert len(times) == 15 and times[-1] == pytest.approx(2_966_667, abs=1_000)  # todos os quadros, sem reamostrar
    assert selection.chosen.time_us == pytest.approx(2_766_667, abs=1_000)  # o último antes do borrão
    assert selection.chosen.frames_from_end == 6
    blurred = [c.sharpness for c in selection.candidates if c.time_us >= 2_800_000]
    assert max(blurred) < 0.5 * selection.chosen.sharpness
    png = media.extract_png(FFMPEG, path, selection.chosen.time_us)
    assert _gray_sharpness(png) == pytest.approx(selection.chosen.sharpness, rel=0.05)  # o PNG é o quadro escolhido

    parado = _clip(tmp_path, "parado", 2.0, source="smptehdbars")  # quadros iguais: empate em todos
    nitido = media.pick_last_sharp_frame(FFMPEG, parado, 2_000_000, 144, 256)
    assert nitido.chosen.frames_from_end == 0  # empate fica com o mais perto do fim: o último quadro


# ------------------------------------------------------------------ cena nova, quadro e proveniência


def _duas(db, store):
    return obra(db, store, lambda e: [cena(e, "Lia começa a dançar", 3), cena(e, "Plateia aplaude", 3)])


def test_continuar_cria_a_cena_seguinte_com_o_quadro_inicial_aprovado_e_a_proveniencia(
    client, db, store, tmp_path: Path
) -> None:
    e = _duas(db, store)
    c01 = blocos(db, e.project_id)["c01"]
    video = importar(client, e.project_id, c01["id"], _clip(tmp_path, "a", 3.0, blur_from=2.8))
    out = _continuar(client, video)
    cont = out["continuation"]
    keys = {k: b for k, b in blocos(db, e.project_id).items() if not b["deleted"]}
    new_key = next(k for k in keys if k not in ("c01", "c02"))
    new_block = keys[new_key]
    assert cont["block_id"] == new_block["id"] and cont["created_scene"] is True
    # Logo depois da C01; a cena que vinha depois anda no tempo.
    order = sorted(keys.values(), key=lambda b: b["source_start_us"])
    assert [b["scene_key"] for b in order] == ["c01", new_key, "c02"]
    assert cont["block_position"] == 2 and cont["source_position"] == 1
    # Herda elenco, cenário, objetos e aparências; Ação vazia; mesma duração planejada.
    with db.read() as conn:
        links = lambda bid: sorted(  # noqa: E731
            (r["entity_id"], r["variant_id"])
            for r in conn.execute("SELECT entity_id, variant_id FROM block_library_links WHERE block_id = ?", (bid,))
        )
        assert links(new_block["id"]) == links(c01["id"])
        script = conn.execute(
            "SELECT status, author, decided_by FROM authored_scripts WHERE project_id = ? ORDER BY revision DESC",
            (e.project_id,),
        ).fetchone()
    assert script["status"] == "approved" and script["author"] == script["decided_by"]
    prompt = roteiros(db, e.project_id)[new_key]
    assert prompt.fields.action == "" and prompt.fields.planned_duration_us == 3 * S
    # Quadro inicial aprovado, com a proveniência: vídeo de origem, instante e sha256.
    sel = cont["selection"]
    assert cont["frame_time_us"] == sel["chosen_time_us"] == pytest.approx(2_766_667, abs=1_000)
    assert sel["chosen_frames_from_end"] == 6 and len(sel["candidates"]) == 15
    assert cont["source_result_id"] == video["id"] and cont["source_sha256"] == video["sha256"]
    frame = _result(client, e.project_id, cont["frame_result_id"])
    assert frame["frame"] == "inicio" and frame["status"] == "approved" and frame["block_id"] == new_block["id"]
    assert frame["stale"] is False and frame["stages"]["review"]["status"] == "provisorio"
    data = client.get(cont["frame_url"]).content
    assert hashlib.sha256(data).hexdigest() == cont["frame_sha256"] == frame["sha256"]
    assert cont["active"] is True and cont["join"]["mode"] == "cut"
    # O pacote do quadro de continuação fica registrado, mas não vai ao Flow.
    exports = client.get(f"/api/projects/{e.project_id}/flow/exports").json()
    pack = next(x for x in exports if x["continuation"])
    assert pack["continuation"]["source_result_id"] == video["id"] and pack["frame"] == "inicio"
    from alterlife.production.queue_sources import load_source

    item = next(iter(load_source(db, store, e.project_id, "scene_image", pack["id"]).items.values()))
    assert item.problem and "Não vai ao Flow" in item.problem
    # Escrever a Ação depois não desatualiza o quadro (ele vem do vídeo, não do texto).
    _acao(db, e.project_id, new_key, "Lia gira e termina de frente para a câmera.")
    assert _result(client, e.project_id, cont["frame_result_id"])["stale"] is False


def test_recusas_sem_gravar_nada(client, db, store, tmp_path: Path) -> None:
    e = _duas(db, store)
    b = blocos(db, e.project_id)
    video = importar(client, e.project_id, b["c01"]["id"], _clip(tmp_path, "a", 2.0))
    # Só vídeo escolhido pelo revisor (aprovado ou uso provisório).
    exported = client.post(f"/api/projects/{e.project_id}/flow/exports",
                           json={"media_kind": "video", "block_ids": [b["c01"]["id"]]}).json()  # fmt: skip
    pending = client.post(
        f"/api/projects/{e.project_id}/flow/results", content=_clip(tmp_path, "outro", 2.0).read_bytes(),
        headers={"x-nome-arquivo": f"{exported['items'][0]['file_prefix']}_t2.mp4"},
    ).json()["result"]  # fmt: skip
    r = client.post(f"/api/flow-results/{pending['id']}/continuation", json={"expected_revision": 1})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "result_not_chosen"
    # A cena indicada já tem quadro inicial aprovado: só com a troca confirmada.
    from quadro_aprovado import aprovar_quadro

    aprovar_quadro(client, e.project_id, b["c02"]["id"])
    r = client.post(f"/api/flow-results/{video['id']}/continuation",
                    json={"expected_revision": video["revision"], "target_block_id": b["c02"]["id"]})  # fmt: skip
    assert r.status_code == 422 and r.json()["detail"]["code"] == "start_frame_exists"
    r = client.post(f"/api/flow-results/{video['id']}/continuation",
                    json={"expected_revision": video["revision"], "target_block_id": b["c01"]["id"]})  # fmt: skip
    assert r.json()["detail"]["code"] == "same_block"
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM scene_continuations").fetchone()[0] == 0
    # Com a troca: a C02 continua da C01 e o quadro antigo vira substituído.
    out = _continuar(client, video, target_block_id=b["c02"]["id"], replace=True)
    assert out["continuation"]["created_scene"] is False and out["continuation"]["block_position"] == 2
    assert not out["warnings"][0].startswith("C02 não vem")  # vizinhas: só o aviso da identidade


# ------------------------------------------------------------------ pacote


def test_pacote_elementos_e_frames_anexam_o_quadro_e_dizem_continua_sem_corte(
    client, db, store, tmp_path: Path
) -> None:
    e = _duas(db, store)
    video = importar(client, e.project_id, blocos(db, e.project_id)["c01"]["id"], _clip(tmp_path, "a", 2.0))
    cont = _continuar(client, video)["continuation"]
    key = next(k for k, b in blocos(db, e.project_id).items() if b["id"] == cont["block_id"])
    _acao(db, e.project_id, key, "Lia gira e termina de frente para a câmera.")
    label = "último quadro do vídeo da cena anterior (continua exatamente desta pose, sem corte)"
    for mode in ("Elementos", "Frames"):
        r = client.post(f"/api/projects/{e.project_id}/flow/exports",
                        json={"media_kind": "video", "video_mode": mode, "block_ids": [cont["block_id"]]})  # fmt: skip
        assert r.status_code == 201, r.text
        export = r.json()
        item = export["items"][0]
        assert [p["role"] for p in item["pinned_frames"]] == ["inicio"]  # em Frames, o Fim é opcional
        pin = item["pinned_frames"][0]
        assert pin["result_id"] == cont["frame_result_id"] and pin["continuation"]["frame_time_us"] == cont["frame_time_us"]
        lines = item["text"].split("\n")
        assert lines[1] == CONTINUATION_FROM_START and "continua exatamente desta pose, sem corte" in lines[1]
        assert lines[2] == f"INPUTS (imagens anexadas, nesta ordem): Imagem 1: {label}."
        archive = zipfile.ZipFile(io.BytesIO(client.get(f"/api/flow-exports/{export['id']}/package.zip").content))
        name = next(n for n in archive.namelist() if n.startswith(f"referencias/{item['code']}/00-"))
        assert hashlib.sha256(archive.read(name)).hexdigest() == cont["frame_sha256"]  # imagem 1 = o quadro
        check = client.get(f"/api/flow-exports/{export['id']}/check").json()
        entries = {x["key"]: x for x in check["items"][0]["entries"]}
        assert entries["modo"]["status"] == "ok" and entries["inputs:ordem"]["status"] == "ok"
        assert entries["imagem:quadro-inicio"]["status"] == "ok" and "imagem:quadro-fim" not in entries


# ------------------------------------------------------------------ montagem e corrente


def _render(tmp_path: Path, timeline: dict, files: dict[str, Path], name: str) -> Path:
    from alterlife.domain.assembly import TimelineView

    out = tmp_path / f"{name}.mp4"
    args = montage_args(FFMPEG, TimelineView(**timeline), None, False, files, (144, 256), out,
                        audio_mode="adaptation", profile="preview")  # fmt: skip
    subprocess.run(args, check=True, timeout=300, capture_output=True)
    return out


def _frames(path: Path) -> int:
    run = subprocess.run(
        [FFPROBE, "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
         "stream=nb_read_frames", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True, timeout=120,
    )  # fmt: skip
    return int(run.stdout.strip())


def _gray(path: Path, at_s: float) -> bytes:
    return subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-ss", f"{at_s:.3f}", "-i", str(path), "-frames:v", "1",
         "-vf", "format=gray,scale=16:16", "-f", "rawvideo", "pipe:1"],
        capture_output=True, check=True, timeout=60,
    ).stdout  # fmt: skip


def _luma(path: Path, at_s: float) -> float:
    gray = _gray(path, at_s)
    return sum(gray) / len(gray)


def test_montagem_emenda_sem_clarao_corte_ou_fusao_e_salto_medido(client, db, store, tmp_path: Path) -> None:
    e = _duas(db, store)
    a_path = _clip(tmp_path, "a", 2.5)  # mais curto que a cena (3 s): sem continuação, o fim seria preto
    a = importar(client, e.project_id, blocos(db, e.project_id)["c01"]["id"], a_path)
    cont = _continuar(client, a)["continuation"]
    key = next(k for k, b in blocos(db, e.project_id).items() if b["id"] == cont["block_id"])
    _acao(db, e.project_id, key, "Lia gira e termina de frente para a câmera.")
    png = client.get(cont["frame_url"]).content
    b_path = _clip_from_png(tmp_path, "b", png, 3.0)  # B começa na pose do quadro
    importar(client, e.project_id, cont["block_id"], b_path, quadro=False)

    t = linha(client, e.project_id)
    clip_a, clip_b = clip_de(t, a["block_id"]), clip_de(t, cont["block_id"])
    assert clip_b["continues_from"]["from_block_id"] == a["block_id"] and clip_b["continues_from"]["mode"] == "cut"
    assert clip_b["continues_from"]["exact"] is True
    # Sem clarão: o fim que falta de A congela o último quadro (nada de preto), sem pedir decisão.
    assert clip_a["fill_mode"] == "freeze"
    assert not any(i["kind"] == "short" and i["block_id"] == a["block_id"] for i in t["issues"])
    assert any(i["kind"] == "filled" and "continua dela" in i["message"] for i in t["issues"])

    report = client.get(f"/api/projects/{e.project_id}/continuations").json()
    junction = report["junctions"][0]
    assert junction["adjacent"] and junction["exact"] and junction["measure"]["level"] in ("suave", "visivel")
    assert junction["measure"]["jump"] < 0.10 and junction["warning"] is None

    files = {clip_a["result_id"]: a_path, clip_b["result_id"]: b_path}
    seco = _render(tmp_path, t, files, "seco")
    junction_s = clip_b["timeline_start_us"] / S
    assert _luma(seco, junction_s - 0.15) > 40  # o fim congelado de A, não preto

    # Fusão de 3 quadros: o hash muda e a duração não (as falas ficam no mesmo tempo).
    r = client.put(f"/api/continuations/{cont['id']}/join",
                   json={"mode": "dissolve", "frames": 3, "expected_timeline_sha256": t["timeline_sha256"]})  # fmt: skip
    assert r.status_code == 200, r.text and r.json()["join"]["label"] == "fusão de 3 quadros"
    t2 = linha(client, e.project_id)
    assert t2["timeline_sha256"] != t["timeline_sha256"] and t2["duration_us"] == t["duration_us"]
    assert clip_de(t2, cont["block_id"])["continues_from"]["frames"] == 3
    fusao = _render(tmp_path, t2, files, "fusao")
    assert _frames(fusao) == _frames(seco) == round(t["duration_us"] / S * 30)
    stale = client.put(f"/api/continuations/{cont['id']}/join",
                       json={"mode": "cut", "expected_timeline_sha256": t["timeline_sha256"]})  # fmt: skip
    assert stale.status_code == 409
    bad = client.put(f"/api/continuations/{cont['id']}/join",
                     json={"mode": "dissolve", "frames": 6, "expected_timeline_sha256": t2["timeline_sha256"]})  # fmt: skip
    assert bad.status_code == 422


def test_salto_grande_avisa(client, db, store, tmp_path: Path) -> None:
    e = _duas(db, store)
    a = importar(client, e.project_id, blocos(db, e.project_id)["c01"]["id"], _clip(tmp_path, "a", 3.0))
    cont = _continuar(client, a)["continuation"]
    key = next(k for k, b in blocos(db, e.project_id).items() if b["id"] == cont["block_id"])
    _acao(db, e.project_id, key, "Corte para outra coisa.")
    importar(client, e.project_id, cont["block_id"], _clip(tmp_path, "b", 3.0, source="rgbtestsrc"), quadro=False)
    junction = client.get(f"/api/projects/{e.project_id}/continuations").json()["junctions"][0]
    assert junction["measure"]["level"] == "grande" and "Salto grande" in junction["warning"]


def test_corrente_de_tres_cada_uma_continua_da_anterior(client, settings, db, store, tmp_path: Path) -> None:
    e = obra(db, store, lambda e: [cena(e, "Lia começa a dançar", 3)])
    c01 = blocos(db, e.project_id)["c01"]["id"]
    a = importar(client, e.project_id, c01, _clip(tmp_path, "a", 3.0))
    first = _continuar(client, a)["continuation"]
    key_b = next(k for k, b in blocos(db, e.project_id).items() if b["id"] == first["block_id"])
    _acao(db, e.project_id, key_b, "Lia gira.")
    b = importar(client, e.project_id, first["block_id"], _clip_from_png(tmp_path, "b", client.get(
        first["frame_url"]).content, 3.0), quadro=False)  # fmt: skip
    second = _continuar(client, b)
    assert second["chain"]["label"] == "continua de C01 → C02 → C03"
    third = second["continuation"]
    assert third["source_block_id"] == first["block_id"] and third["block_position"] == 3
    assert third["block_title"] == first["block_title"] == "Lia começa a dançar — continuação"  # sem repetir o sufixo

    middle = client.get(f"/api/projects/{e.project_id}/continuations/{first['block_id']}").json()
    assert middle["continues_from"]["source_block_id"] == c01
    assert [c["block_id"] for c in middle["continued_by"]] == [third["block_id"]]
    assert middle["chain"]["label"] == "continua de C01 → C02 → C03"
    report = client.get(f"/api/projects/{e.project_id}/continuations").json()
    assert [c["label"] for c in report["chains"]] == ["continua de C01 → C02 → C03"]
    assert [b["code"] for b in report["chains"][0]["links"]] == ["C01", "C02", "C03"]
    # MCP (só leitura): a mesma corrente e de onde a cena do meio continua.
    server = build_server(settings, db=db, store=store)

    async def call():
        async with Client(server) as mcp:
            return (await mcp.call_tool("get_continuations", {"project_id": e.project_id}),
                    await mcp.call_tool("get_continuations", {"project_id": e.project_id,
                                                              "block_id": first["block_id"]}))  # fmt: skip

    whole, scene = asyncio.run(call())
    assert not whole.is_error and not scene.is_error
    assert whole.structured_content["chains"][0]["label"] == "continua de C01 → C02 → C03"
    assert scene.structured_content["scene"]["continues_from"]["frame_result_id"] == first["frame_result_id"]

    key_c = next(k for k, blk in blocos(db, e.project_id).items() if blk["id"] == third["block_id"])
    _acao(db, e.project_id, key_c, "Lia termina a dança.")
    c_path = _clip(tmp_path, "c", 3.0, source="rgbtestsrc")  # C não começa na pose de B: a fusão aparece
    importar(client, e.project_id, third["block_id"], c_path, quadro=False)
    t = linha(client, e.project_id)
    assert clip_de(t, first["block_id"])["continues_from"]["from_block_id"] == c01
    assert clip_de(t, third["block_id"])["continues_from"]["from_block_id"] == first["block_id"]
    assert clip_de(t, c01).get("continues_from") is None
    with db.read() as conn:
        paths = {
            r["id"]: store.resolve(project_id=e.project_id, storage="project", relative_path=r["relative_path"],
                                   linked_root=None)
            for r in conn.execute("SELECT id, relative_path FROM generation_results WHERE media_kind = 'video'")
        }  # fmt: skip
    files = {c["result_id"]: paths[c["result_id"]] for c in t["clips"]}
    seco = _render(tmp_path, t, files, "corrente-seco")
    # Fusão nas duas emendas: o filtro encadeia as fusões e a duração continua a da linha do tempo.
    for j in client.get(f"/api/projects/{e.project_id}/continuations").json()["junctions"]:
        sha = linha(client, e.project_id)["timeline_sha256"]
        r = client.put(f"/api/continuations/{j['continuation_id']}/join",
                       json={"mode": "dissolve", "frames": 2, "expected_timeline_sha256": sha})  # fmt: skip
        assert r.status_code == 200, r.text
    t = linha(client, e.project_id)
    out = _render(tmp_path, t, files, "corrente")
    assert _frames(out) == round(t["duration_us"] / S * 30) == 270
    # No 1º quadro de C a fusão mistura o fim de B com C; meio segundo depois, igual ao corte seco.
    junction = clip_de(t, third["block_id"])["timeline_start_us"] / S
    assert media.difference(_gray(seco, junction + 0.01), _gray(out, junction + 0.01)) > 0.05
    assert media.difference(_gray(seco, junction + 0.5), _gray(out, junction + 0.5)) < 0.01
