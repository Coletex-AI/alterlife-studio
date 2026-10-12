"""Protótipo P59: boca cartoon por cavidade escura, rastreada por uma região estável do rosto.

ROI e âncora são escolhidas no primeiro quadro. Sem banco, Flow, modelos ou alteração da fonte.
Lag positivo = boca depois do áudio; correção proposta = atrasar áudio pelo mesmo valor.
O envelope não identifica fonemas: a proposta exige revisão, mesmo com correlação alta.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


def estimate(mouth: np.ndarray, audio: np.ndarray, fps: float, max_lag_s: float) -> dict:
    """Pearson em sobreposição, sem wrap/padding; resolução de um quadro."""
    size = len(mouth)
    if size != len(audio) or size < 24 or not np.isfinite(mouth).all() or not np.isfinite(audio).all():
        raise ValueError("Sinais finitos, do mesmo tamanho e com pelo menos 24 quadros são necessários.")
    limit = min(round(max_lag_s * fps), size // 3)
    scores = []
    for lag in range(-limit, limit + 1):
        left = mouth[max(lag, 0) : size + min(lag, 0)]
        right = audio[max(-lag, 0) : size - max(lag, 0)]
        score = float(np.corrcoef(left, right)[0, 1]) if left.std() > 1e-8 and right.std() > 1e-8 else 0.0
        scores.append((lag, score))
    best, correlation = max(scores, key=lambda pair: pair[1])
    competitors = [s for lag, s in scores if abs(lag - best) >= max(2, round(fps * 0.125))]
    margin = correlation - max(competitors, default=correlation)
    reliable = correlation >= 0.5 and margin >= 0.05 and abs(best) < limit
    return {
        "mouth_minus_audio_ms": round(best * 1000 / fps, 3),
        "correlation": round(correlation, 4),
        "peak_margin": round(margin, 4),
        "at_search_boundary": abs(best) == limit,
        "reliable_peak": reliable,
        "audio_shift_proposal_ms": round(best * 1000 / fps, 3) if reliable else None,
        "scores": [{"lag_frames": lag, "correlation": round(score, 4)} for lag, score in scores],
    }


def aperture(gray: np.ndarray, threshold: int) -> tuple[float, np.ndarray]:
    """Maior cavidade escura central; altura/ROI, não movimento da cabeça."""
    mask = (gray < threshold).astype(np.uint8)
    count, labels, stats, centers = cv2.connectedComponentsWithStats(mask, 8)
    h, w = gray.shape
    candidates = [
        i
        for i in range(1, count)
        if stats[i, cv2.CC_STAT_AREA] >= 3
        and 0.2 * w < centers[i, 0] < 0.8 * w
        and 0.1 * h < centers[i, 1] < 0.9 * h
        and stats[i, cv2.CC_STAT_WIDTH] < 0.95 * w
        and stats[i, cv2.CC_STAT_HEIGHT] < 0.95 * h
    ]
    selected = max(candidates, key=lambda i: stats[i, cv2.CC_STAT_AREA], default=0)
    return (
        float(stats[selected, cv2.CC_STAT_HEIGHT] / h) if selected else 0.0,
        ((labels == selected) * 255).astype(np.uint8) if selected else np.zeros_like(mask),
    )


def diagnose(args) -> dict:
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    probe = subprocess.run(  # noqa: S603 - CLI local, executável explícito e sem shell
        [args.ffprobe, "-v", "error", "-show_streams", "-of", "json", str(args.video)],
        capture_output=True,
        text=True,
        check=True,
    )
    streams = json.loads(probe.stdout)["streams"]
    video_start = float(next(s for s in streams if s["codec_type"] == "video").get("start_time", 0))
    source = args.audio or args.video
    audio_start = (
        0.0
        if args.audio
        else float(next(s for s in streams if s["codec_type"] == "audio").get("start_time", 0)) - video_start
    )
    pcm = subprocess.run(  # noqa: S603 - CLI local, executável explícito e sem shell
        [
            args.ffmpeg,
            "-v",
            "error",
            "-i",
            str(source),
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "f32le",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    ).stdout
    samples = np.frombuffer(pcm, dtype="<f4")
    cap = cv2.VideoCapture(str(args.video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    ok, first = cap.read()
    if not ok or fps <= 0:
        raise ValueError("Vídeo não decodificável.")
    x, y, w, h = args.anchor
    mx, my, mw, mh = args.mouth
    fh, fw = first.shape[:2]
    for rx, ry, rw, rh in (args.anchor, args.mouth):
        if min(rx, ry) < 0 or min(rw, rh) <= 0 or rx + rw > fw or ry + rh > fh:
            raise ValueError("ROI fora do primeiro quadro.")
    template = cv2.cvtColor(first[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY)
    rows, tiles = [], []
    px, py = x, y
    frame = first
    while ok:
        index = len(rows)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        sx, sy = max(0, px - 60), max(0, py - 60)
        search = gray[sy : min(fh, py + h + 60), sx : min(fw, px + w + 60)]
        score, pos = cv2.minMaxLoc(cv2.matchTemplate(search, template, cv2.TM_CCOEFF_NORMED))[1::2]
        px, py = sx + pos[0], sy + pos[1]
        bx, by = mx + px - x, my + py - y
        valid = score >= args.min_tracking and bx >= 0 and by >= 0 and bx + mw <= fw and by + mh <= fh
        opening, mask = (
            aperture(gray[by : by + mh, bx : bx + mw], args.dark_threshold)
            if valid
            else (float("nan"), np.zeros((mh, mw), np.uint8))
        )
        begin = round((index / fps - audio_start - args.audio_offset_ms / 1000) * 16000)
        end = round(((index + 1) / fps - audio_start - args.audio_offset_ms / 1000) * 16000)
        window = samples[max(0, begin) : max(0, min(len(samples), end))]
        energy = float(np.sqrt(np.mean(window**2))) if len(window) else 0.0
        rows.append((index / fps, opening, energy, score, bx, by))
        if index % max(1, round(fps / 2)) == 0:
            tile = frame.copy()
            cv2.rectangle(tile, (bx, by), (bx + mw, by + mh), (0, 255, 0), 2)
            tile = cv2.resize(tile, (180, 320))
            cv2.putText(
                tile,
                f"{index / fps:.2f}s {opening:.2f}",
                (5, 18),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                (0, 255, 0),
                1,
            )
            tile[270:320, 0:95] = cv2.cvtColor(cv2.resize(mask, (95, 50)), cv2.COLOR_GRAY2BGR)
            tiles.append(tile)
        ok, frame = cap.read()
    cap.release()
    with (out / "sinais.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["time_s", "mouth_aperture", "audio_rms", "tracking_score", "mouth_x", "mouth_y"])
        writer.writerows(rows)
    if tiles:
        tiles.extend([np.zeros_like(tiles[0])] * ((-len(tiles)) % 4))
        cv2.imwrite(
            str(out / "boca-detectada.jpg"),
            np.vstack([np.hstack(tiles[i : i + 4]) for i in range(0, len(tiles), 4)]),
        )
    values = np.asarray(rows)
    result = {
        "video": str(args.video.resolve()),
        "video_sha256": hashlib.sha256(args.video.read_bytes()).hexdigest(),
        "audio": str(source.resolve()),
        "frames": len(rows),
        "fps": fps,
        "resolution_ms": round(1000 / fps, 3),
        "anchor": args.anchor,
        "mouth": args.mouth,
        "dark_threshold": args.dark_threshold,
        "tracking_min": round(float(values[:, 3].min()), 4),
        "invalid_frames": int(np.isnan(values[:, 1]).sum()),
        "audio_offset_ms": args.audio_offset_ms,
        "audio_start_relative_s": audio_start,
        "method": "cavidade escura rastreada × RMS mono por quadro, suavização centrada de 3 quadros",
        "automatic_application": False,
    }
    if result["invalid_frames"] == 0 and len(rows) >= 48:

        def smooth(a):
            return np.convolve(np.pad(a, (1, 1), mode="edge"), np.ones(3) / 3, mode="valid")

        mouth, audio = smooth(values[:, 1]), smooth(values[:, 2])
        result.update(estimate(mouth, audio, fps, args.max_lag_s))
        midpoint = len(rows) // 2
        halves = [
            estimate(mouth[:midpoint], audio[:midpoint], fps, args.max_lag_s),
            estimate(mouth[midpoint:], audio[midpoint:], fps, args.max_lag_s),
        ]
        result["half_lags_ms"] = [r["mouth_minus_audio_ms"] for r in halves]
        result["stable_halves"] = (
            abs(halves[0]["mouth_minus_audio_ms"] - halves[1]["mouth_minus_audio_ms"]) <= 2000 / fps
        )
        if not result["stable_halves"]:
            result["audio_shift_proposal_ms"] = None
    else:
        result["audio_shift_proposal_ms"] = None
    (out / "diagnostico.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--audio", type=Path, help="Áudio separado, início em t=0 do vídeo")
    parser.add_argument("--mouth", nargs=4, type=int, required=True, metavar=("X", "Y", "W", "H"))
    parser.add_argument("--anchor", nargs=4, type=int, required=True, metavar=("X", "Y", "W", "H"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dark-threshold", type=int, default=35)
    parser.add_argument("--min-tracking", type=float, default=0.6)
    parser.add_argument("--max-lag-s", type=float, default=0.75)
    parser.add_argument(
        "--audio-offset-ms", type=float, default=0, help="Controle: atrasar envelope virtualmente"
    )
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()
    if args.max_lag_s <= 0:
        parser.error("--max-lag-s deve ser positivo")
    print(json.dumps(diagnose(args), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
