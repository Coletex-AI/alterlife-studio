"""Editor profissional: executa o PLANO de edição sobre um MP4 (lógica do ``producao/edicao/editor_pro.py``).

O plano diz o que fazer; o editor só executa. As funções recebem o plano como dicionário no formato do PLANO
(``EditPlan.model_dump(mode="json", exclude_none=True)`` ou um PLANO do ``editor_pro.py``): mesmas legendas em
blocos (≤ 4 palavras, destaque em amarelo, ``alto``, junção da palavra solta no fim), etiquetas de nome, gancho e
chamada; zoom, zoom lento, tremor e clarão; barra de progresso; trilha com silêncios, subida e sidechain; efeitos
sonoros; volume em duas passadas (``loudnorm``) com limitador; folhas de revisão e medidas (``ebur128``).

Diferenças do script, todas sem mudar o resultado de um PLANO válido do ``editor_pro.py``:
- Efeitos sonoros sintetizados pelo próprio FFmpeg (``aevalsrc``; o ruído gaussiano por Box–Muller com semente fixa),
  não pela numpy, que não é dependência do backend. As fórmulas são as mesmas; o Python só normaliza o pico a 0,9,
  como o ``_save`` do script. O ruído não é a mesma sequência da numpy (``default_rng(7)``): o timbre é igual, as
  amostras não.
- Sem trilha (``musica`` sem arquivo), sem música: voz + efeitos, sem sidechain; silêncios não se aplicam.
- Fonte fora de 9:16 é preenchida e recortada no centro (em 9:16, o mesmo ``scale`` do script).
- Folha de 1 quadro/s com as linhas que a duração pede (o script fixava 10×8 = 80 s).
- Processos com cancelamento, tempo limite e progresso (como o MP4 final do Estúdio).
"""

from __future__ import annotations

import array
import copy
import json
import math
import sys
import wave
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..domain.errors import ToolFailed
from ..exports.ffmpeg import measure_loudness
from ..jobs.process import ProcessTimeout, run_process

SR = 48000
FPS = 30
SFX_VERSION = 1
OUT_W, OUT_H = 720, 1280

Progress = Callable[[float, str], None]
Cancel = Callable[[], bool]


# ── tempo do plano ────────────────────────────────────────────────────────────────────────────────────────────────
def to_edit_time(plan: dict[str, Any]) -> dict[str, Any]:
    """``"tempo": "master"``: falas e batidas vieram no tempo do MP4 final; desloca tudo pelo ``corte_inicio_s``
    (como o ``main`` do ``editor_pro.py``). O gancho não desloca (é sempre 0 → fim). Devolve uma cópia em
    ``"tempo": "edicao"`` (deslocar de novo não muda nada)."""
    plan = copy.deepcopy(plan)
    if plan.get("tempo") != "master":
        return plan
    d = plan.get("corte_inicio_s", 0)
    for f in plan.get("falas", []):
        f["inicio"], f["fim"] = max(0, f["inicio"] - d), f["fim"] - d
    for lista in ("batidas", "cortes", "nomes"):
        for b in plan.get(lista, []):
            b["t"] = round(b["t"] - d, 3)
    mus = plan.get("musica")
    if mus:
        mus["silencios"] = [[a - d, x] for a, x in mus.get("silencios", [])]
        mus["riser_ate"] = [t - d for t in mus.get("riser_ate", [])]
    if plan.get("cta_final"):
        plan["cta_final"]["inicio"] -= d
    plan["tempo"] = "edicao"
    return plan


# ── efeitos sonoros sintetizados (FFmpeg) ─────────────────────────────────────────────────────────────────────────
# Ruído gaussiano (a numpy usava standard_normal): Box–Muller com duas sementes fixas guardadas nas variáveis 1 e 2.
_GAUSS = "sqrt(-2*log(max(random(1),1e-12)))*cos(2*PI*random(2))"


def _env(a: float, r: float) -> str:
    return f"min(1,t/{max(a, 1e-4)})*exp(-t/{max(r, 1e-4)})"


_BRILHO = "+".join(f"{g}*sin(2*PI*{f}*t)" for f, g in ((1568, 1), (2093, 0.7), (2637, 0.5), (3136, 0.35)))
SFX_EXPRS: dict[str, tuple[float, str]] = {
    # whoosh: ruído filtrado com varredura (0,45 s)
    "whoosh": (0.45, f"{_GAUSS}*sin(2*PI*(300+2500*(t/0.45)^2)*t)*sin(PI*t/0.45)^2"),
    # impacto: grave (70 Hz caindo) + estalo de ruído
    "impacto": (0.9, f"sin(2*PI*(70-25*t)*t)*{_env(0.002, 0.35)}+0.4*{_GAUSS}*{_env(0.001, 0.03)}"),
    # pop: senoide curta subindo
    "pop": (0.14, f"sin(2*PI*(500+1800*t/0.14)*t)*{_env(0.002, 0.05)}"),
    # brilho: sininhos (harmônicos agudos com decaimento)
    "brilho": (1.1, f"({_BRILHO})*{_env(0.003, 0.35)}"),
    # boing: senoide com vibrato (cômico)
    "boing": (0.6, f"sin(2*PI*(220+120*sin(2*PI*9*t)*exp(-3*t))*t)*{_env(0.005, 0.25)}"),
    # riser: ruído + tom subindo em 2 s (tensão antes da revelação)
    "riser": (2.0, f"(0.6*{_GAUSS}+sin(2*PI*(200+600*t/2)*t))*(t/2)^2"),
}
_RAW_SCALE = 0.1  # o FFmpeg grava em 32 bits inteiros: escala para nunca saturar antes de normalizar


def _ffmpeg(
    ffmpeg: str, args: list[str], *, cwd: Path, timeout_s: float, cancel: Cancel | None, what: str
) -> str:
    try:
        run = run_process(
            [ffmpeg, "-hide_banner", "-nostdin", *args], cwd=cwd, timeout_s=timeout_s, cancel=cancel
        )
    except ProcessTimeout as exc:
        raise ToolFailed(f"O FFmpeg passou do tempo limite em {what}.", code="ffmpeg_timeout") from exc
    if run.returncode != 0:
        raise ToolFailed(
            f"O FFmpeg falhou em {what}.", code="ffmpeg_failed", detail=run.stderr_tail.strip()[-800:]
        )
    return run.stderr_tail


def sintetizar_sfx(ffmpeg: str, pasta: Path, cancel: Cancel | None = None) -> dict[str, Path]:
    """Os seis efeitos (WAV mono 16 bits, 48 kHz, pico 0,9), feitos uma vez por pasta (determinísticos)."""
    pasta.mkdir(parents=True, exist_ok=True)
    out: dict[str, Path] = {}
    for i, (nome, (dur, expr)) in enumerate(SFX_EXPRS.items()):
        target = pasta / f"{nome}.wav"
        out[nome] = target
        if target.is_file():
            continue
        seeds = f"if(eq(n,0),st(1,{7 + 101 * i})+st(2,{1013 + 977 * i}));"
        raw = pasta / f".{nome}.s32"
        _ffmpeg(ffmpeg, [
            "-loglevel", "error", "-y", "-f", "lavfi", "-i",
            f"aevalsrc=exprs='{seeds}{_RAW_SCALE}*({expr})':s={SR}:d={dur}:c=mono",
            "-f", "s32le", "-acodec", "pcm_s32le", raw.name,
        ], cwd=pasta, timeout_s=120, cancel=cancel, what=f"o efeito “{nome}”")  # fmt: skip
        samples = array.array("i")
        samples.frombytes(raw.read_bytes())
        if sys.byteorder != "little":
            samples.byteswap()
        raw.unlink(missing_ok=True)
        peak = max((abs(x) for x in samples), default=0) or 1
        scale = 0.9 * 32767 / peak
        pcm = array.array("h", (int(x * scale) for x in samples))
        if sys.byteorder != "little":
            pcm.byteswap()
        partial = pasta / f".{nome}.wav"
        with wave.open(str(partial), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        partial.replace(target)
    return out


# ── legendas (ASS) ────────────────────────────────────────────────────────────────────────────────────────────────
def _ass_t(s: float) -> str:
    cs = int(round(s * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    sec, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{sec:02}.{cs:02}"


def blocos(texto: str, ini: float, fim: float, max_palavras: int = 4) -> list[tuple[float, float, str]]:
    """Divide a fala em blocos curtos (≤ 4 palavras), com o tempo proporcional ao número de letras."""
    palavras = texto.split()
    grupos, g = [], []
    for w in palavras:
        g.append(w)
        if len(g) >= max_palavras or w[-1] in ",.!?…":
            grupos.append(" ".join(g))
            g = []
    if g:
        grupos.append(" ".join(g))
    # palavra solta no fim (“tudo!”) piscaria por meio segundo: junta ao bloco anterior, se a frase não acabou nele
    if len(grupos) > 1 and len(grupos[-1].split()) == 1 and grupos[-2][-1] not in ".!?…":
        grupos[-2:] = [grupos[-2] + " " + grupos[-1]]
    total = sum(len(x) for x in grupos)
    out, t = [], ini
    for x in grupos:
        d = (fim - ini) * len(x) / total
        out.append((t, t + d, x))
        t += d
    return out


ASS_HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Fala,Segoe UI Black,64,&H00FFFFFF,&H000000FF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,5,2,2,60,60,300,1
Style: Destaque,Segoe UI Black,64,&H0000E1FF,&H000000FF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,5,2,2,60,60,300,1
Style: Gancho,Segoe UI Black,62,&H00FFFFFF,&H000000FF,&H00000000,&HC8101010,-1,0,0,0,100,100,0,0,3,14,0,8,50,50,120,1
Style: Nome,Segoe UI Black,40,&H0000E1FF,&H000000FF,&H00000000,&HB4101010,-1,0,0,0,100,100,0,0,3,10,0,7,36,36,250,1
Style: CTA,Segoe UI Black,50,&H0000E1FF,&H000000FF,&H00000000,&HC8101010,-1,0,0,0,100,100,0,0,3,12,0,8,50,50,140,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""  # noqa: E501
POP = r"{\fscx70\fscy70\t(0,90,\fscx108\fscy108)\t(90,160,\fscx100\fscy100)}"


def ass_text(plan: dict[str, Any], dur: float) -> str:
    """Legendas, etiquetas de nome, gancho e chamada (o plano já no tempo da edição)."""
    ev = []
    destaques = {w.lower() for w in plan.get("destaques", [])}
    for f in plan.get("falas", []):
        for a, b, x in blocos(f["texto"], f["inicio"], f["fim"]):
            estilo = "Destaque" if any(w.strip(",.!?…").lower() in destaques for w in x.split()) else "Fala"
            # "alto": a legenda sobe para o terço superior (quando a prova/objeto está embaixo e não pode ser coberto)
            pos = r"{\an8\pos(360,230)}" if f.get("alto") else ""
            ev.append(f"Dialogue: 0,{_ass_t(a)},{_ass_t(b)},{estilo},,0,0,0,,{pos}{POP}{x}")
    # Etiqueta de nome na 1ª aparição (“quem é quem”): no alto, do lado de quem é, longe da legenda
    fim_gancho = (plan.get("gancho") or {}).get("fim", 0)
    for n in plan.get("nomes", []):
        a = max(n["t"], fim_gancho)  # não disputa espaço com o gancho dos 2 primeiros segundos
        b = a + n.get("dur", 2.6)
        papel = f"\\N{{\\fs30\\c&H00FFFFFF&}}{n['papel']}" if n.get("papel") else ""
        lugar = "\\an9\\pos(684,250)" if n.get("lado") == "direita" else "\\an7\\pos(36,250)"
        ev.append(
            f"Dialogue: 1,{_ass_t(a)},{_ass_t(b)},Nome,,0,0,0,,{{{lugar}\\fad(120,200)}}{n['nome']}{papel}"
        )
    g = plan.get("gancho")
    if g:
        ev.append(f"Dialogue: 2,{_ass_t(0)},{_ass_t(g['fim'])},Gancho,,0,0,0,,{{\\fad(0,150)}}{g['texto']}")
    c = plan.get("cta_final")
    if c:
        ev.append(
            f"Dialogue: 2,{_ass_t(c['inicio'])},{_ass_t(dur)},CTA,,0,0,0,,{{\\fad(200,0)}}{POP}{c['texto']}"
        )
    return ASS_HEAD + "\n".join(ev) + "\n"


# ── vídeo ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def zoom_expr(batidas: list[dict[str, Any]]) -> str:
    termos = []
    for b in batidas:
        a, d, k = b["t"], b.get("dur", 0.6), b.get("forca", 0.12)
        tt = "(on/30)"
        if b["tipo"] == "zoom":
            termos.append(f"{k}*between({tt},{a},{a + d})*min(1,({tt}-{a})/0.12)")
        elif b["tipo"] == "zoom_lento":
            termos.append(f"{k}*between({tt},{a},{a + d})*({tt}-{a})/{d}")
    return "1+" + "+".join(termos) if termos else "1"


def shake_expr(batidas: list[dict[str, Any]], eixo: str) -> str:
    termos = []
    for b in batidas:
        if b["tipo"] == "tremor":
            a, d, k = b["t"], b.get("dur", 0.35), b.get("forca", 12)
            f = 23 if eixo == "x" else 17
            termos.append(f"{k}*between(t,{a},{a + d})*sin({2 * math.pi * f}*t)*(1-(t-{a})/{d})")
    return "+".join(termos) if termos else "0"


def flash_enable(plan: dict[str, Any]) -> str:
    ts = [c["t"] for c in plan.get("cortes", []) if c.get("tipo") == "flash"] + [
        b["t"] for b in plan.get("batidas", []) if b["tipo"] == "flash"
    ]
    return "+".join(f"between(t,{t - 0.03:.3f},{t + 0.07:.3f})" for t in ts) or "0"


def video_filter(plan: dict[str, Any], dur: float, ass_name: str) -> str:
    batidas = plan.get("batidas", [])
    cor = plan.get("cor", {})
    z = zoom_expr(batidas)
    sx, sy = shake_expr(batidas, "x"), shake_expr(batidas, "y")
    vf = (
        f"[0:v]trim=start={plan.get('corte_inicio_s', 0)}:duration={dur},setpts=PTS-STARTPTS,fps={FPS},"
        "scale=1440:2560:force_original_aspect_ratio=increase:flags=lanczos,crop=1440:2560,"
        f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=792x1408:fps={FPS},"
        f"crop={OUT_W}:{OUT_H}:x='36+({sx})':y='64+({sy})',"
        f"eq=contrast={cor.get('contraste', 1.06)}:saturation={cor.get('saturacao', 1.12)},"
        + ("vignette=angle=PI/5," if cor.get("vinheta", True) else "")
        + f"eq=brightness=0.45:enable='{flash_enable(plan)}'[v0]"
    )
    if plan.get("barra_progresso", True):
        vf += f";color=c=0xFFC83D:s=720x7:r={FPS}:d={dur}[bar];[v0][bar]overlay=x='-w+w*t/{dur}':y=0:eval=frame:shortest=1[v1]"
        last = "v1"
    else:
        last = "v0"
    return vf + f";[{last}]ass={ass_name}[v]"


# ── áudio ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def sound_events(plan: dict[str, Any], sfx: dict[str, Path]) -> list[tuple[Path, float, float]]:
    """(arquivo, início, dB) de cada efeito: whoosh nos clarões de corte, o efeito de cada batida e as subidas."""
    eventos = []
    for c in plan.get("cortes", []):
        if c.get("tipo") == "flash":
            eventos.append((sfx["whoosh"], max(0, c["t"] - 0.2), c.get("sfx_db", -8)))
    for b in plan.get("batidas", []):
        if b.get("sfx"):
            eventos.append((sfx[b["sfx"]], b["t"], b.get("sfx_db", -6)))
    for t in (plan.get("musica") or {}).get("riser_ate", []):
        eventos.append((sfx["riser"], max(0, t - 2.0), -12))
    return eventos


def audio_graph(
    plan: dict[str, Any], dur: float, has_music: bool, eventos: list[tuple[Path, float, float]]
) -> str:
    t0 = plan.get("corte_inicio_s", 0)
    mus = plan.get("musica") or {}
    first = 2 if has_music else 1
    if has_music:
        silencio = "+".join(f"between(t,{a},{a + d})" for a, d in mus.get("silencios", [])) or "0"
        g = [
            f"[0:a]atrim=start={t0}:duration={dur},asetpts=PTS-STARTPTS,aresample={SR},asplit=2[voz][sc]",
            f"[1:a]atrim=duration={dur},asetpts=PTS-STARTPTS,aresample={SR},loudnorm=I=-26:TP=-6:LRA=9,"
            f"volume={mus.get('ganho_db', -4)}dB,"
            f"volume='if({silencio},0.03,1)':eval=frame,afade=t=in:d=0.3,afade=t=out:st={dur - 1.5}:d=1.5[m0]",
            "[m0][sc]sidechaincompress=threshold=0.015:ratio=8:attack=8:release=280[mus]",
        ]
        labels = ["[voz]", "[mus]"]
    else:
        g = [f"[0:a]atrim=start={t0}:duration={dur},asetpts=PTS-STARTPTS,aresample={SR}[voz]"]
        labels = ["[voz]"]
    for i, (_, t, db) in enumerate(eventos):
        ms = int(t * 1000)
        g.append(f"[{i + first}:a]aresample={SR},volume={db}dB,adelay={ms}|{ms}[e{i}]")
        labels.append(f"[e{i}]")
    if len(labels) == 1:
        g.append(f"[voz]atrim=duration={dur}[mix]")
    else:
        g.append(
            "".join(labels)
            + f"amix=inputs={len(labels)}:duration=first:normalize=0,atrim=duration={dur}[mix]"
        )
    return ";".join(g)


def _loudnorm_json(stderr: str) -> dict[str, Any]:
    start = stderr.rfind("{")
    if start < 0:
        raise ToolFailed("O loudnorm não devolveu a medição da 1ª passada.", code="ffmpeg_failed")
    return json.JSONDecoder().raw_decode(stderr[start:])[0]


def loudness_filter(m: dict[str, Any], alvo: float, pico: float) -> str:
    """2ª passada (a do ``editor_pro.py``): loudnorm linear com a medição da 1ª, limitador 0,5 dB abaixo do pico."""
    return (
        f"loudnorm=I={alvo}:TP={pico}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
        f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
        f"aresample=192000,alimiter=limit={10 ** ((pico - 0.5) / 20):.3f}:level=false,aresample={SR}"
    )


# ── tudo ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _progress_watch(path: Path, total_s: float, base: float, span: float, label: str, progress: Progress | None,
                    cancel: Cancel | None) -> Cancel:  # fmt: skip
    """Cancelamento que também lê o ``-progress`` do FFmpeg e informa a fração."""
    seen = {"v": -1.0}

    def poll() -> bool:
        if progress is not None and path.is_file():
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                text = ""
            at = text.rfind("out_time_us=")
            if at >= 0:
                value = text[at + 12 : text.find("\n", at)].strip()
                if value.isdigit():
                    fraction = min(1.0, int(value) / 1_000_000 / max(total_s, 0.01))
                    if fraction - seen["v"] >= 0.01:
                        seen["v"] = fraction
                        progress(base + span * fraction, f"{label}… {round(fraction * 100)}%")
        return bool(cancel and cancel())

    return poll


def render_edit(
    ffmpeg: str,
    plan: dict[str, Any],
    source: Path,
    music: Path | None,
    pasta: Path,
    nome: str,
    sfx_dir: Path,
    *,
    progress: Progress | None = None,
    cancel: Cancel | None = None,
) -> dict[str, Any]:
    """Executa o plano: ``<nome>.mp4`` + ``REVISAO-<nome>.jpg`` (1 quadro/s) + ``REVISAO-<nome>-inicio.jpg`` (0–3 s a
    4 quadros/s) + ``<nome>.ass`` na ``pasta``. Devolve as medidas (``I_LUFS``, ``LRA``, ``pico_dBTP``)."""
    plan = to_edit_time(plan)
    dur = float(plan["duracao_s"])
    pasta.mkdir(parents=True, exist_ok=True)
    timeout = max(600.0, dur * 40)

    def step(fraction: float, message: str) -> None:
        if progress is not None:
            progress(fraction, message)

    step(0.0, "Preparando os efeitos sonoros")
    sfx = sintetizar_sfx(ffmpeg, sfx_dir, cancel)
    ass = pasta / f"{nome}.ass"
    ass.write_text(ass_text(plan, dur), encoding="utf-8")

    video = pasta / f"{nome}-video.mp4"
    prog = pasta / f"{nome}.progresso"
    _ffmpeg(ffmpeg, [
        "-v", "error", "-y", "-progress", prog.name, "-nostats", "-i", str(source),
        "-filter_complex", video_filter(plan, dur, ass.name), "-map", "[v]", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-t", str(dur), video.name,
    ], cwd=pasta, timeout_s=timeout, cancel=_progress_watch(pasta / prog.name, dur, 0.02, 0.73, "Vídeo (zoom, tremor, "
       "clarão, legendas)", progress, cancel), what="o vídeo")  # fmt: skip
    prog.unlink(missing_ok=True)

    step(0.76, "Mixando voz, trilha e efeitos")
    eventos = sound_events(plan, sfx)
    inputs = ["-i", str(source)] + (["-i", str(music)] if music is not None else [])
    for f, _, _ in eventos:
        inputs += ["-i", str(f)]
    bruto = pasta / f"{nome}-mix-bruto.wav"
    _ffmpeg(ffmpeg, [
        "-v", "error", "-y", *inputs, "-filter_complex", audio_graph(plan, dur, music is not None, eventos),
        "-map", "[mix]", "-c:a", "pcm_f32le", "-ar", str(SR), bruto.name,
    ], cwd=pasta, timeout_s=timeout, cancel=cancel, what="a mixagem do som")  # fmt: skip

    step(0.84, "Volume em duas passadas (loudnorm)")
    lou = plan.get("loudness") or {"alvo": -14, "pico": -1.5}
    alvo, pico = lou.get("alvo", -14), lou.get("pico", -1.5)
    first = _ffmpeg(ffmpeg, [
        "-nostats", "-i", bruto.name, "-af", f"loudnorm=I={alvo}:TP={pico}:LRA=11:print_format=json", "-f", "null", "-",
    ], cwd=pasta, timeout_s=timeout, cancel=cancel, what="a medição do volume")  # fmt: skip
    measured = _loudnorm_json(first)
    mix = pasta / f"{nome}-mix.wav"
    _ffmpeg(ffmpeg, [
        "-v", "error", "-y", "-i", bruto.name, "-af", loudness_filter(measured, alvo, pico), "-c:a", "pcm_f32le",
        mix.name,
    ], cwd=pasta, timeout_s=timeout, cancel=cancel, what="o volume")  # fmt: skip

    step(0.9, "Juntando imagem e som")
    final = pasta / f"{nome}.mp4"
    _ffmpeg(ffmpeg, [
        "-v", "error", "-y", "-i", video.name, "-i", mix.name, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final.name,
    ], cwd=pasta, timeout_s=timeout, cancel=cancel, what="o MP4 editado")  # fmt: skip

    step(0.93, "Folhas de revisão")
    rows = max(1, math.ceil(dur / 10))
    _ffmpeg(ffmpeg, [
        "-v", "error", "-y", "-i", final.name, "-vf", f"fps=1,scale=180:-2,tile=10x{rows}", "-frames:v", "1",
        f"REVISAO-{nome}.jpg",
    ], cwd=pasta, timeout_s=timeout, cancel=cancel, what="a folha de 1 quadro por segundo")  # fmt: skip
    _ffmpeg(ffmpeg, [
        "-v", "error", "-y", "-i", final.name, "-vf", "select='lt(t\\,3)',fps=4,scale=240:-2,tile=6x2",
        "-frames:v", "1", f"REVISAO-{nome}-inicio.jpg",
    ], cwd=pasta, timeout_s=timeout, cancel=cancel, what="a folha de 0–3 s")  # fmt: skip

    step(0.97, "Medindo o volume do MP4 editado")
    loud = measure_loudness(ffmpeg, final, timeout)
    for temp in (video, bruto, mix):
        temp.unlink(missing_ok=True)
    medidas = {
        "I_LUFS": loud["integrated_lufs"] if loud else None,
        "LRA": loud["lra_lu"] if loud else None,
        "pico_dBTP": loud["true_peak_dbtp"] if loud else None,
        "loudnorm_1a_passada": {
            k: measured.get(k) for k in ("input_i", "input_tp", "input_lra", "target_offset")
        },
    }
    step(1.0, "Pronto")
    return {
        "file": final.name,
        "ass": ass.name,
        "sheet": f"REVISAO-{nome}.jpg",
        "sheet_start": f"REVISAO-{nome}-inicio.jpg",
        "duracao_s": dur,
        "medidas": medidas,
        "sfx": len(eventos),
    }
