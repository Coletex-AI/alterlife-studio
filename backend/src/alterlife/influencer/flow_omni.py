"""F2-37. Arquivos locais, extensão vinculada e submissão única por trecho; nunca fala com o Flow."""
from __future__ import annotations

import json
import math
import shutil
import tempfile
import threading
import uuid
from pathlib import Path

import cv2

from ..domain.errors import DomainError, InvalidOperation, NotFound
from ..media.probe import probe_media
from ..production import bridge
from ..production.asset_queue import _holder, media_identity
from ..production.flow import MAX_RESULT_BYTES
from ..storage.database import dumps, utc_now
from ..storage.media import sha256_file
from .motions import _ffmpeg

# Trecho máximo por envio: a ajuda do Flow manda escolher “up to a 10-second segment” para editar (Omni Flash).
MAX_SEGMENT_US = 10_000_000
# T60: emendas de 7 a 10 s depois da anterior quando a duração permite; cortes entre 10 e 11 s precisam do piso de 4 s.
# A continuidade (``continuity_frame``) procura o rosto nos 2 s antes da emenda: é essa janela que decide o aviso.
SEAM_EARLIEST_US = 7_000_000
# Piso conservador do Estúdio, não mínimo certificado de edição: a ajuda oficial documenta só “até 10 s”
# (support.google.com/flow/answer/16935718). O registro local de 03/10 confirma geração Omni de 4 s, não o mínimo de
# edição. Medir este exigiria gasto, vedado na T60. Antes, o corte fixo podia deixar um resto de 1,24 s.
MIN_SEGMENT_US = 4_000_000
SEAM_STEP_US = 200_000
FACE_MIN_SHARPNESS = 25.0
CONTINUITY_US = 2_000_000
# T63: 6 quadros a 25 qps, com 3 clones de cada lado; suaviza sem encurtar os trechos nem deslocar o áudio.
XFADE_FRAMES = 6
# O que a tela recebe de cada emenda (orçamento e pedido): o mesmo recorte do plano.
SEAM_FIELDS = ("time_us", "face_visible", "sharpness", "face_at_seam", "sem_rosto")
# Modelo fixo derivado de 3-prompt.txt; campos aprovados são inseridos, nunca parafraseados por modelo.
PROMPT_END = (
    "Preserve the original performance exactly: same dance, same body movement, same poses, same floor move, "
    "same gestures, same timing, same head movement and same position as the original person.\n\n"
    "The source video controls all motion, timing, camera movement, framing, perspective, lighting and background.\n\n"
    "Keep everything else the same."
)


def segment_count(start_us: int, end_us: int) -> int:
    """Trechos do pedido: o menor número que cabe em 10 s cada (o preço depende só disto, não de onde caem as emendas)."""
    if not 0 <= start_us < end_us:
        raise InvalidOperation("Intervalo de corte inválido.", code="swap_duration")
    if end_us - start_us < MIN_SEGMENT_US:
        raise InvalidOperation("No Estúdio, a troca pelo Flow Omni exige trecho de ao menos 4 s.", code="swap_duration")
    return math.ceil((end_us - start_us) / MAX_SEGMENT_US)


def seam_windows(total_us: int) -> tuple[int, list[tuple[int, int]]]:
    """(menor trecho antes do último, janela [de, até] de cada emenda em µs desde o início do corte).

    Com o número mínimo de trechos, cada trecho antes do último tem de 7 a 10 s e o último de 4 a 10 s. Só quando isso
    não cabe (corte de 10 a 11 s: 7 + 4 > total) os trechos antes do último descem ao mínimo de 4 s."""
    count = math.ceil(total_us / MAX_SEGMENT_US)
    for low in (SEAM_EARLIEST_US, MIN_SEGMENT_US):
        windows = [
            (max(j * low, total_us - (count - j) * MAX_SEGMENT_US),
             min(j * MAX_SEGMENT_US, total_us - MIN_SEGMENT_US - (count - 1 - j) * low))
            for j in range(1, count)
        ]  # fmt: skip
        if all(lo <= hi for lo, hi in windows):
            return low, windows
    raise InvalidOperation("O corte não cabe em trechos de 4 a 10 s.", code="swap_duration")


def window_times(lo: int, hi: int) -> list[int]:
    """Pontos medidos numa janela: a cada 0,2 s desde o início e sempre o fim (garante um plano possível)."""
    times = list(range(lo, hi + 1, SEAM_STEP_US))
    return times if times[-1] == hi else [*times, hi]


def usable_face(measure: dict) -> bool:
    return bool(measure["face_visible"]) and measure["sharpness"] >= FACE_MIN_SHARPNESS


def choose_seams(total_us: int, measured: list[list[dict]], low: int) -> list[dict]:
    """Uma emenda por janela, com os trechos de ``low`` a 10 s (o último de 4 a 10 s). Prefere, nesta ordem: mais
    emendas com rosto de frente nítido nos 2 s antes (a continuidade acha rosto), mais emendas com o rosto no próprio
    quadro da emenda, rosto mais nítido ali, emendas mais tardias (trechos iniciais mais longos). Escolhe todas juntas:
    a melhor 1ª emenda não pode tirar o rosto da 2ª."""
    best = [((0, 0, 0.0, 0), None, {"time_us": 0})]  # (chave, índice anterior, ponto)
    layers = []
    for points in measured:
        layer = []
        for point in points:
            options = [
                (key, i) for i, (key, _, prev) in enumerate(best)
                if low <= point["time_us"] - prev["time_us"] <= MAX_SEGMENT_US
            ]  # fmt: skip
            if not options:
                continue
            (window, exact, sharp, late), i = max(options, key=lambda o: o[0])
            good = usable_face(point)
            layer.append(((window + bool(point["continuity_face"]), exact + good,
                           round(sharp + (point["sharpness"] if good else 0.0), 6), late + point["time_us"]), i, point))  # fmt: skip
        layers.append(layer)
        best = layer
    final = [e for e in best if MIN_SEGMENT_US <= total_us - e[2]["time_us"] <= MAX_SEGMENT_US]
    if not final:
        raise InvalidOperation("Nenhum plano de emendas cabe em trechos de 4 a 10 s.", code="swap_duration")
    entry = max(final, key=lambda e: e[0])
    chosen = [entry[2]]
    for layer in reversed(layers[:-1]):
        entry = layer[entry[1]]
        chosen.append(entry[2])
    return chosen[::-1]


def _face_measure(path: Path, detector) -> dict | None:
    """Rosto de frente (Haar) e nitidez (variância do Laplaciano) do rosto e do quadro inteiro."""
    frame = cv2.imread(str(path))
    if frame is None:
        return None
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(32, 32))
    sharpness = max((float(cv2.Laplacian(gray[y:y+h, x:x+w], cv2.CV_64F).var()) for x, y, w, h in faces), default=0.0)
    return {"face_visible": len(faces) > 0, "sharpness": sharpness,
            "frame_sharpness": float(cv2.Laplacian(gray, cv2.CV_64F).var())}


def _detector():
    return cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")


def measure_windows(settings, source: Path, start_us: int, windows: list[tuple[int, int]], work: Path) -> list[list[dict]]:
    """Mede o vídeo-fonte em cada janela de emenda: um FFmpeg por janela, 5 quadros/s em 720 px de largura (o tamanho
    do resultado do Omni em pé, onde a continuidade também é medida). Para a emenda em ``t``: o quadro 0,2 s antes (o
    último que a continuidade procura no fim do trecho anterior; o quadro em ``t`` já é do seguinte) e se algum dos 10
    quadros de ``t`` − 2 s a ``t`` − 0,2 s tem rosto de frente nítido (a mesma janela de ``continuity_frame``)."""
    detector, measured = _detector(), []
    span = CONTINUITY_US // SEAM_STEP_US
    for number, (lo, hi) in enumerate(windows, start=1):
        folder = work / f"emenda-{number}"
        folder.mkdir(parents=True, exist_ok=True)
        first = lo - CONTINUITY_US
        _ffmpeg(settings, ["-ss", f"{(start_us + first) / 1e6:.6f}", "-i", str(source), "-t", f"{(hi - first) / 1e6:.6f}",
                           "-an", "-vf", f"fps={1_000_000 // SEAM_STEP_US},scale=720:-2", str(folder / "%04d.png")])  # fmt: skip
        frames = [_face_measure(path, detector) for path in sorted(folder.glob("*.png"))]
        points = []
        for time_us in window_times(lo, hi):
            last = min(round((time_us - SEAM_STEP_US - first) / SEAM_STEP_US), len(frames) - 1)
            measure = frames[last] if last >= 0 else None
            before = [f for f in frames[max(0, last - span + 1):last + 1] if f is not None]
            points.append({"time_us": time_us, "frame_us": time_us - SEAM_STEP_US,
                           **(measure or {"face_visible": False, "sharpness": 0.0, "frame_sharpness": None}),
                           "continuity_face": any(usable_face(f) for f in before)})  # fmt: skip
        measured.append(points)
    return measured


_plans: dict[tuple, dict] = {}
_plans_lock = threading.Lock()


def plan_seams(settings, source: Path, start_us: int, end_us: int) -> dict:
    """Onde cortar o pedido. Mesmo vídeo e mesmo corte dão o mesmo plano: o orçamento (antes de existir o pedido) e o
    pacote mostram e usam as mesmas emendas. Guardado em memória pelo arquivo (caminho, tamanho, data) e corte."""
    count = segment_count(start_us, end_us)
    total = end_us - start_us
    if count == 1:
        return {"cuts": [(start_us, total)], "seams": [], "min_segment_us": MIN_SEGMENT_US}
    stat = source.stat()
    key = (str(source.resolve()), stat.st_size, stat.st_mtime_ns, start_us, end_us)
    with _plans_lock:
        if key in _plans:
            return _plans[key]
    low, windows = seam_windows(total)
    with tempfile.TemporaryDirectory(prefix="dramatika-emendas-") as work:
        measured = measure_windows(settings, source, start_us, windows, Path(work))
    seams = [{**point, "face_at_seam": usable_face(point), "sem_rosto": not point["continuity_face"]}
             for point in choose_seams(total, measured, low)]  # fmt: skip
    bounds = [0, *(s["time_us"] for s in seams), total]
    plan = {
        "cuts": [(start_us + a, b - a) for a, b in zip(bounds, bounds[1:], strict=False)],
        "seams": seams,
        "min_segment_us": low,
        "method": "OpenCV Haar frontal no vídeo-fonte a cada 0,2 s; sem_rosto: nenhum rosto de frente nítido nos 2 s antes "
                  "da emenda (a janela da continuidade); heurística, a conferência humana decide",
        "candidates": measured,
    }
    with _plans_lock:
        if len(_plans) >= 64:
            _plans.pop(next(iter(_plans)))
        _plans[key] = plan
    return plan


def prompt_for(people: list[dict]) -> str:
    lines, index = [], 0
    for person in people:
        fields = person["fields"]
        # Quem é (aparência: "Homem adulto…") e o corpo vêm PRIMEIRO (escadaria, 12/10: o Jonny saiu magrinho e com
        # rosto feminino quando isso vinha no fim). Descrição positiva do personagem; nada de "não da pessoa original" (T47).
        description = "; ".join(str(fields[k]) for k in ("body", "face", "hair", "beard", "skin", "signature_trait") if fields.get(k))
        description = "; ".join(part for part in (person["appearance"], description) if part)
        refs = ", ".join(f"<IMAGE_REF_{i}>" for i in range(index, index + len(person["images"])))
        lines.append(
            f"Replace only {person['replace']} in the source video with the character shown in <IMAGE_REF_{index}>.\n\n"
            # T47 (11/10): sem frases de "identidade" — o Flow recusou por política o comando com "The identity AND
            # the body come from the image reference, not from the original person"; o kit manual de 10/10, que passou,
            # não tinha esse trecho. Roupa e corpo continuam descritos pelos campos aprovados.
            f"Match {refs} exactly: {description}{'' if description.endswith('.') else '.'}"
        )
        index += len(person["images"])
    return "\n\n".join(lines) + "\n\n" + PROMPT_END


def _file(path: Path) -> dict:
    digest, size = sha256_file(path)
    suffix = path.suffix.lower()
    return {"name": path.name, "sha256": digest, "bytes": size,
            "mime": {".mp4": "video/mp4", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}[suffix]}


def flow_name(ref: dict) -> str:
    """Nome com que o arquivo sobe ao Flow: o início do sha256 vai no nome (T44). O Flow mostra o vídeo sem a extensão;
    a extensão procura este nome antes de subir e reaproveita a mídia já no projeto em vez de subir outra cópia."""
    path = Path(ref["name"])
    return f"{path.stem}-{ref['sha256'][:12]}{path.suffix}"


def spent_credits(conn, request_id) -> int:
    """Créditos de trechos que chegaram ao clique de envio (``cost_credits`` só é gravado em ``sending``)."""
    return conn.execute(
        "SELECT COALESCE(SUM(cost_credits),0) FROM influencer_swap_segments WHERE request_id=?", (request_id,)
    ).fetchone()[0]


def failed_before_send(conn, row) -> bool:
    """Pedido do Flow que falhou num trecho antes do clique de envio: nenhum crédito desse trecho foi gasto."""
    if row["engine"] != "flow_omni" or row["state"] != "failed":
        return False
    failed = conn.execute(
        "SELECT cost_credits FROM influencer_swap_segments WHERE request_id=? AND state='failed'", (row["id"],)
    ).fetchall()
    if failed:
        return len(failed) == 1 and failed[0]["cost_credits"] is None
    # Parou no Estúdio entre trechos (continuidade/costura), com o próximo trecho ainda esperando: nada dele foi enviado.
    states = [r["state"] for r in conn.execute("SELECT state FROM influencer_swap_segments WHERE request_id=?", (row["id"],))]
    return "waiting" in states and "sending" not in states



def prepare_package(settings, folder: Path, snapshot: dict) -> list[dict]:
    folder.mkdir(parents=True, exist_ok=True)
    source = Path(snapshot["source"])
    if sha256_file(source)[0] != snapshot["sha256"]:
        raise InvalidOperation("Fonte alterada.", code="swap_source")
    refs = []
    for person in snapshot["people"]:
        for image in person["images"]:
            original = Path(image["path"])
            if sha256_file(original)[0] != image["sha256"]:
                raise InvalidOperation("Imagem aprovada alterada.", code="swap_image")
            target = folder / f"image-{len(refs) + 1}{original.suffix.lower()}"
            shutil.copyfile(original, target)
            refs.append(_file(target))
    text = prompt_for(snapshot["people"])
    (folder / "prompt.txt").write_text(text, encoding="utf-8")
    plan = plan_seams(settings, source, snapshot["start_us"], snapshot["end_us"])
    (folder / "emendas.json").write_text(dumps(plan), encoding="utf-8")
    packages = []
    for position, (start, duration) in enumerate(plan["cuts"]):
        segment = folder / f"segment-{position + 1:03d}"
        segment.mkdir(exist_ok=True)
        _ffmpeg(settings, ["-ss", str(start / 1e6), "-i", str(source), "-t", str(duration / 1e6),
                           "-map", "0:v:0", "-an", "-vf", "scale=-2:720", "-r", "25", "-c:v", "libx264",
                           "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(segment / "source.mp4")])
        # A emenda que abre este trecho, medida no vídeo-fonte (T60): a ficha mostra e manda conferir a sem rosto.
        seam = {k: plan["seams"][position - 1][k] for k in SEAM_FIELDS} if position else None
        package = {"position": position, "start_us": start, "duration_us": duration, "duration_s": duration / 1e6,
                   "text": text, "source": _file(segment / "source.mp4"), "references": refs, "continuity": None, "seam": seam}
        (segment / "package.json").write_text(dumps(package), encoding="utf-8")
        packages.append(package)
    manifest = {"format": "dramatika.flow_video_edit/1", "model": "Omni 1.1 Flash", "resolution": "720p", "count": 1,
                "source_sha256": snapshot["sha256"], "segments": packages,
                "seams_us": [p["start_us"] - snapshot["start_us"] for p in packages[1:]],
                "min_segment_us": plan["min_segment_us"], "price": "não confirmado"}
    (folder / "package.json").write_text(dumps(manifest), encoding="utf-8")
    return packages


def insert_segments(conn, request_id, packages):
    for package in packages:
        conn.execute("INSERT INTO influencer_swap_segments (id,request_id,position,start_us,duration_us,state,package_json) VALUES (?,?,?,?,?,?,?)",
                     (str(uuid.uuid4()), request_id, package["position"], package["start_us"], package["duration_us"],
                      "waiting" if package["position"] else "ready", dumps(package)))


def choose_frame(candidates: list[dict]) -> dict:
    usable = [c for c in candidates if usable_face(c)]
    if usable:
        # Nitidez do ROSTO, depois tempo mais próximo da emenda; fundo detalhado não vence rosto borrado.
        return max(usable, key=lambda c: (c["sharpness"], c["time_us"]))
    # Sem rosto de frente nítido (Coletex, 12/10: Jonny de perfil e pequeno no fim do 1º trecho da escadaria): a
    # identidade já vai pelas imagens aprovadas anexadas em todo trecho; a continuidade usa o quadro mais nítido e a
    # emenda fica marcada para a conferência humana, em vez de parar a troca no meio.
    frames = [c for c in candidates if c.get("frame_sharpness") is not None]
    if not frames:
        raise InvalidOperation("Nenhum quadro legível no fim do trecho; não enviei o próximo.", code="swap_continuity")
    return {**max(frames, key=lambda c: (c["frame_sharpness"], c["time_us"])), "sem_rosto": True}


def continuity_frame(settings, video: Path, folder: Path) -> dict:
    measured = probe_media(video, settings)
    detector = _detector()
    candidates = []
    for time_us in range(max(0, measured.duration_us - 2_000_000), measured.duration_us - 40_000, 200_000):
        path = folder / f"frame-{time_us}.png"
        _ffmpeg(settings, ["-ss", str(time_us / 1e6), "-i", str(video), "-frames:v", "1", str(path)])
        measure = _face_measure(path, detector)
        if measure is not None:
            candidates.append({"time_us": time_us, **measure, "path": str(path)})
    selected = choose_frame(candidates)
    target = folder / "continuity.png"
    shutil.copyfile(selected["path"], target)
    record = {k: selected[k] for k in ("time_us", "face_visible", "sharpness")}
    if selected.get("sem_rosto"):
        record["sem_rosto"] = True
        record["aviso"] = "quadro de continuidade sem rosto de frente nítido; confira a emenda"
    record.update(_file(target))
    record["detector"] = "OpenCV Haar frontal; heuristic, human identity review required"
    (folder / "continuity.json").write_text(dumps({"selected": record, "candidates": candidates}), encoding="utf-8")
    return record


def _segment_folder(folder, position):
    return folder / f"segment-{position + 1:03d}"


def seam_filter(durations_s: list[float]) -> str:
    """Crossfade centrado em cada emenda. Os clones compensam a sobreposição: duração e quadros fora da janela
    permanecem nas mesmas posições. yuv420p antes do xfade evita negociação 4:4:4 e alteração do vídeo inteiro."""
    half, duration, last = XFADE_FRAMES // 2, XFADE_FRAMES / 25, len(durations_s) - 1
    parts = []
    for i in range(len(durations_s)):
        pad = ([f"start_mode=clone:start={half}"] if i else []) + (
            [f"stop_mode=clone:stop={half}"] if i < last else []
        )
        parts.append(f"[{i}:v]format=yuv420p" + (f",tpad={':'.join(pad)}" if pad else "") + f"[s{i}]")
    previous, seam = "s0", 0.0
    for i in range(1, len(durations_s)):
        seam += durations_s[i - 1]
        parts.append(
            f"[{previous}][s{i}]xfade=transition=fade:duration={duration}:offset={seam - duration / 2:.6f}[x{i}]"
        )
        previous = f"x{i}"
    parts.append(f"[{previous}]format=yuv420p[v]")
    return ";".join(parts)


def advance(db, store, settings, request_id):
    from . import swaps
    try:
        # Serialize local advance and delivery with the existing write transaction.
        with db.transaction() as conn:
            row = swaps.row_of(conn, request_id)
            if row["state"] != "sent":
                return swaps.public(conn, row)
            folder = swaps.folder_of(store, row)
            segments = conn.execute("SELECT * FROM influencer_swap_segments WHERE request_id=? ORDER BY position", (request_id,)).fetchall()
            pending = next((s for s in segments if s["state"] != "done"), None)
            if pending:
                if pending["state"] == "waiting":
                    previous = segments[pending["position"] - 1]
                    previous_folder = _segment_folder(folder, previous["position"])
                    record = continuity_frame(settings, previous_folder / "result.mp4", previous_folder)
                    package = json.loads(pending["package_json"])
                    package["continuity"] = record
                    segment_folder = _segment_folder(folder, pending["position"])
                    shutil.copyfile(previous_folder / "continuity.png", segment_folder / "continuity.png")
                    # Sem rosto de frente nítido, o quadro NÃO vai como referência (escadaria, 12/10: o 2º trecho puxou
                    # um rosto feminino); a identidade fica só com as imagens aprovadas da ficha.
                    if not record.get("sem_rosto"):
                        package["references"].append(record)
                        package["text"] = package["text"].removesuffix("Keep everything else the same.") + (
                            f"Use <IMAGE_REF_{len(package['references']) - 1}> as the previous edited segment's continuity reference; "
                            "retain its face, body, sleeves and silhouette while the source video controls motion.\n\nKeep everything else the same."
                        )
                    (segment_folder / "package.json").write_text(dumps(package), encoding="utf-8")
                    conn.execute("UPDATE influencer_swap_segments SET state='ready',package_json=? WHERE id=?", (dumps(package), pending["id"]))
                    swaps.log(conn, row, "continuity_selected", row["confirmed_by"], {"position": pending["position"], **record})
                return swaps.public(conn, swaps.row_of(conn, request_id))
            inputs = [arg for s in segments for arg in (
                "-i", str(_segment_folder(folder, s["position"]) / "result.mp4")
            )]
            _ffmpeg(settings, [*inputs, "-filter_complex", seam_filter([s["duration_us"] / 1e6 for s in segments]),
                               "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast",
                               "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(folder / "joined.mp4")])
            snapshot, intent = json.loads(row["snapshot_json"]), json.loads(row["intent_json"])
            duration = (snapshot["end_us"] - snapshot["start_us"]) / 1e6
            audio = (["-ss", str(snapshot["start_us"] / 1e6), "-i", snapshot["source"], "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac"]
                     if intent["keep_audio"] else ["-map", "0:v:0", "-an"])
            _ffmpeg(settings, ["-i", str(folder / "joined.mp4"), *audio, "-c:v", "copy", "-t", str(duration), "-movflags", "+faststart", str(folder / "video.mp4")])
            if abs(probe_media(folder / "video.mp4", settings).duration_us - round(duration * 1e6)) > 200_000:
                raise InvalidOperation("Costura alterou a duração.", code="swap_result")
            _ffmpeg(settings, ["-i", str(folder / "video.mp4"), "-vf", f"fps=1,scale=180:-2,tile=5x{math.ceil(duration / 5)}", "-frames:v", "1", str(folder / "sheet.jpg")])
            seams = [s["start_us"] - snapshot["start_us"] for s in segments[1:]]
            (folder / "seams.json").write_text(dumps({
                "seams_us": seams,
                "method": "FFmpeg xfade 6 quadros (0,24 s), com 3 congelados por lado",
            }), encoding="utf-8")
            conn.execute("UPDATE influencer_swaps SET state='ready',error=NULL,updated_at=? WHERE id=?", (utc_now(), request_id))
            swaps.log(conn, row, "ready_candidate", row["confirmed_by"], {"seams_us": seams, "cost_credits": sum(s["cost_credits"] or 0 for s in segments)})
    except Exception as exc:
        message = exc.message if isinstance(exc, DomainError) else "Falha local no corte, continuidade ou costura; nenhum reenvio."
        with db.transaction() as conn:
            row = swaps.row_of(conn, request_id)
            conn.execute("UPDATE influencer_swaps SET state='failed',error=?,updated_at=? WHERE id=?", (message, utc_now(), request_id))
            swaps.log(conn, row, "failed", row["confirmed_by"], {"message": message})
    from . import body
    body.record_result(db, store, settings, request_id)
    return swaps.get(db, request_id)


def advance_waiting(db, store, settings) -> None:
    """Pedidos enviados com o próximo trecho esperando e o anterior pronto: prepara a continuidade (ex.: depois de
    “Tentar de novo” ou de o Estúdio reiniciar no meio). Só o avanço local; nada vai ao Flow por aqui."""
    with db.read() as conn:
        ids = [r["id"] for r in conn.execute(
            "SELECT DISTINCT w.id FROM influencer_swaps w JOIN influencer_swap_segments s ON s.request_id=w.id "
            "WHERE w.engine='flow_omni' AND w.state='sent' AND s.state='waiting' AND s.position > 0 AND EXISTS ("
            "  SELECT 1 FROM influencer_swap_segments p WHERE p.request_id=w.id AND p.position=s.position-1 AND p.state='done')"
        )]  # fmt: skip
    for request_id in ids:
        advance(db, store, settings, request_id)


def next_action(db, store, link_id):
    with db.transaction() as conn:
        refusal = bridge.role_refusal(conn, link_id, "flow")
        if refusal is not None:
            return {"action": "wait", "reason": refusal}
        holder = conn.execute(
            "SELECT * FROM influencer_swaps WHERE engine='flow_omni' AND state='sent' AND flow_link_id IS NOT NULL ORDER BY created_at,id LIMIT 1"
        ).fetchone()
        if holder is None and _holder(conn) is not None:
            return {"action": "wait", "reason": "Fila de pacotes tem a vez."}
        row = holder or conn.execute("SELECT * FROM influencer_swaps WHERE engine='flow_omni' AND state='sent' ORDER BY created_at,id LIMIT 1").fetchone()
        if row is None:
            return {"action": "wait"}
        if row["flow_link_id"] not in (None, link_id):
            return {"action": "wait", "reason": "Outra extensão tem a vez desta troca."}
        conn.execute("UPDATE influencer_swaps SET flow_link_id=? WHERE id=?", (link_id, row["id"]))
        segment = conn.execute("SELECT * FROM influencer_swap_segments WHERE request_id=? AND state<>'done' ORDER BY position LIMIT 1", (row["id"],)).fetchone()
        if segment is None or segment["state"] == "waiting":
            return {"action": "wait", "reason": "Preparando continuidade ou costura local."}
        package = json.loads(segment["package_json"])
        def reference(ref, index):
            # O arquivo local continua com o nome do pacote; ao Flow vai o nome com o hash.
            return {**ref, "name": flow_name(ref), "url": f"/api/ponte/trocas/segmentos/{segment['id']}/files/{index}"}
        task = {"id": segment["id"], "request_id": row["id"], "position": segment["position"], "text": package["text"],
                "duration_s": package["duration_s"], "source": reference(package["source"], 0),
                "references": [reference(ref, i + 1) for i, ref in enumerate(package["references"])],
                "baseline": json.loads(segment["baseline_json"] or "[]"), "attached": json.loads(segment["attached_json"] or "[]"),
                "flow_project": segment["flow_project"]}
        return {"action": "verify" if segment["state"] == "sending" else "send", "task": task}


def linked_segment(conn, link_id, segment_id):
    segment = conn.execute("SELECT * FROM influencer_swap_segments WHERE id=?", (segment_id,)).fetchone()
    if segment is None:
        raise NotFound("Trecho não encontrado.")
    from . import swaps
    row = swaps.row_of(conn, segment["request_id"])
    if row["flow_link_id"] != link_id:
        raise InvalidOperation("Trecho vinculado a outra extensão.", code="swap_link")
    if row["state"] != "sent" and segment["state"] != "done":
        raise InvalidOperation("Pedido não está enviado.", code="swap_state")
    return row, segment


def reference_file(db, store, link_id, segment_id, index):
    from . import swaps
    with db.read() as conn:
        row, segment = linked_segment(conn, link_id, segment_id)
        package = json.loads(segment["package_json"])
        refs = [package["source"], *package["references"]]
        if not 0 <= index < len(refs):
            raise NotFound("Arquivo não encontrado.")
        ref = refs[index]
        folder = swaps.folder_of(store, row)
        path = (_segment_folder(folder, segment["position"]) if index == 0 or ref["name"] == "continuity.png" else folder) / ref["name"]
        if sha256_file(path)[0] != ref["sha256"]:
            raise InvalidOperation("Arquivo mudou depois do pacote.", code="swap_source")
        return path, ref["mime"]


def record_event(db, store, settings, link_id, segment_id, body):
    from . import swaps
    with db.transaction() as conn:
        row, segment = linked_segment(conn, link_id, segment_id)
        state = body.state
        if state == "sending":
            if segment["state"] != "ready":
                raise InvalidOperation("Submissão já autorizada: só procurar, nunca reenviar.", code="swap_idempotency")
            # Ficha/direitos/arquivos conferidos de novo imediatamente antes de gasto.
            from ..domain.swaps import SwapPropose
            swaps._snapshot(conn, store, row["project_id"], SwapPropose.model_validate_json(row["intent_json"]))
            package = json.loads(segment["package_json"])
            expected = {"model": "Omni 1.1 Flash", "resolution": "720p", "count": 1}
            # O Flow mostra a duração arredondada (“7s”) e o pacote traz a exata (7,041667 s): até 0,5 s é a mesma
            # (Coletex, 12/10: a troca do Jonny no estádio parou aqui com tudo certo).
            lida = body.settings.get("duration_s")
            duracao_ok = isinstance(lida, (int, float)) and not isinstance(lida, bool) and abs(lida - package["duration_s"]) <= 0.5
            if any(body.settings.get(k) != value for k, value in expected.items()) or not duracao_ok or not body.flow_project:
                raise InvalidOperation("Configurações do Flow não conferem.", code="swap_settings")
            refs = [package["source"], *package["references"]]
            if len(body.attached) != len(refs) or any(a.get("position") != i or a.get("sha256") != ref["sha256"] or
                a.get("kind") != ("video" if i == 0 else "image") or not a.get("file_id") or not a.get("loaded")
                for i, (a, ref) in enumerate(zip(body.attached, refs, strict=True))):
                raise InvalidOperation("Anexos não conferem com o pacote.", code="swap_images")
            cost = body.settings.get("cost_credits")
            allowance = row["estimate_credits"] // conn.execute("SELECT COUNT(*) FROM influencer_swap_segments WHERE request_id=?", (row["id"],)).fetchone()[0]
            if not isinstance(cost, int) or isinstance(cost, bool) or not 0 <= cost <= allowance:
                raise InvalidOperation("Créditos observados excedem a estimativa confirmada; nada enviado.", code="swap_ceiling")
            conn.execute("UPDATE influencer_swap_segments SET state='sending',baseline_json=?,attached_json=?,flow_project=?,cost_credits=? WHERE id=?",
                         (dumps(body.baseline), dumps(body.attached), body.flow_project, cost, segment_id))
            swaps.log(conn, row, "flow_sending", row["confirmed_by"], {"segment": segment_id, "cost_credits": cost, "source": "quoted in Flow UI, not audited balance"})
        elif state in ("refused", "failed") or state == "error" and segment["state"] == "ready":
            conn.execute("UPDATE influencer_swap_segments SET state=? WHERE id=?", ("refused" if state == "refused" else "failed", segment_id))
            detail = " ".join(body.message.split())[:600]
            if state == "error":
                # Nada foi enviado: a reserva volta a ser só o que trechos anteriores já gastaram (T44).
                message = "Falhou antes do envio ao Flow; nenhum crédito gasto e a reserva foi liberada. " + (detail or "A extensão não disse o passo.")
                conn.execute("UPDATE influencer_swaps SET reserved_credits=? WHERE id=?", (spent_credits(conn, row["id"]), row["id"]))
            elif state == "refused":
                message = "Recusa de política no Flow; sem retry automático." + (f" {detail}" if detail else "")
            else:
                # O texto da extensão é o mesmo do Monitor dela (T44 correção 1); sem texto, a frase genérica antiga.
                message = "Falha no Flow depois do envio; sem retry. " + (detail or "Confira a tela antes de uma nova intenção.")
            conn.execute("UPDATE influencer_swaps SET state='failed',error=?,updated_at=? WHERE id=?", (message, utc_now(), row["id"]))
            swaps.log(conn, row, "flow_" + state, row["confirmed_by"], {"segment": segment_id, "message": detail} if detail else None)
        # Error after sending remains ambiguous and holds the global turn; next returns verify only.
        return {"ok": True}


def deliver(db, store, settings, link_id, segment_id, body, raw):
    from . import swaps
    if len(raw) > MAX_RESULT_BYTES or len(raw) < 12 or raw[4:8] != b"ftyp":
        raise InvalidOperation("Resultado precisa ser MP4 dentro do limite.", code="swap_result")
    with db.transaction() as conn:
        row, segment = linked_segment(conn, link_id, segment_id)
        package = json.loads(segment["package_json"])
        attached = json.loads(segment["attached_json"] or "[]")
        if " ".join(body.history_text.split()) != " ".join(package["text"].split()) or body.history_ref_ids != [a["file_id"] for a in attached]:
            raise InvalidOperation("Histórico não pertence a este trecho.", code="swap_result")
        if media_identity(body.key) in {media_identity(k) for k in json.loads(segment["baseline_json"] or "[]")} or not body.key:
            raise InvalidOperation("Resultado já existia antes do envio.", code="swap_result")
        if segment["state"] == "done":
            import hashlib
            if segment["result_key"] != body.key or segment["result_sha256"] != hashlib.sha256(raw).hexdigest():
                raise InvalidOperation("Entrega repetida com outro resultado.", code="swap_idempotency")
            return {"ok": True, "created": False}
        if segment["state"] != "sending":
            raise InvalidOperation("Trecho não autorizado.", code="swap_state")
        previous = conn.execute("SELECT result_key FROM influencer_swap_segments WHERE flow_project=? AND result_key IS NOT NULL AND id<>?", (segment["flow_project"], segment_id)).fetchall()
        if any(media_identity(p["result_key"]) == media_identity(body.key) for p in previous):
            raise InvalidOperation("Resultado já recebido por outro trecho.", code="swap_result")
        target = _segment_folder(swaps.folder_of(store, row), segment["position"]) / "received.mp4"
        target.write_bytes(raw)
        measured = probe_media(target, settings)
        # T51: 720p é o LADO MENOR (o Omni em 9:16 devolve 720×1280; 11/10 22:24 foi recusado por height != 720).
        if min(measured.width, measured.height) != 720 or abs(measured.duration_us - segment["duration_us"]) > 200_000:
            raise InvalidOperation("Resolução/duração do MP4 não conferem.", code="swap_result")
        result = target.with_name("result.mp4")
        # Normalize streams for deterministic crossfade, preserve the exact segment length (no padded motion).
        _ffmpeg(settings, ["-i", str(target), "-an", "-r", "25", "-t", str(segment["duration_us"] / 1e6),
                           "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(result)])
        digest = sha256_file(target)[0]
        conn.execute("UPDATE influencer_swap_segments SET state='done',result_key=?,result_sha256=? WHERE id=?", (body.key, digest, segment_id))
        swaps.log(conn, row, "flow_delivered", row["confirmed_by"], {"segment": segment_id, "sha256": digest})
    advance(db, store, settings, row["id"])
    return {"ok": True, "created": True}
