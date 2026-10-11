"""CLI da rotina por cena (fala com a instância do estúdio por HTTP; padrão: a de agente, 8799).

Exemplos:
  python -m alterlife.routine cena --projeto P --cena 7 --modo ate_fila
  python -m alterlife.routine cena --projeto P --cena 7 --modo completo --teto 180 --gasto 130 --flow-project F \\
      --linha "Plano médio fixo" --linha "Sem legendas"
  python -m alterlife.routine lote --projeto P --cenas 1-12 --modo ate_fila

Imprime o desfecho em JSON (pronto_para_fila, revisao_pendente ou excecao com motivo e dados). Código de saída: 0 sem
exceção, 3 com exceção (decisão do agente), 2 erro de uso. A rotina só aprova a revisão da escolha padrão que ela mesma
aplica (cena sem escolha das imagens do vídeo); o resto continua com o agente ou Coletex."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from ..analysis.visual import _ffprobe_for
from ..config import load_settings
from .client import ApiError, HttpClient, StudioApi
from .engine import RoutineConfig, SceneTask, run_batch
from .episode import EpisodeRoutine
from .episode_state import STAGES
from .frames import dense_review_material
from .records import RoutineFiles


def _positions(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-", 1)
            out += list(range(int(a), int(b) + 1))
        elif part.strip():
            out.append(int(part))
    return out


def _blocks(api: StudioApi, project_id: str, positions: list[int]) -> list[str]:
    scenes = {s["position"]: s["block_id"] for s in api.pipeline(project_id)["scenes"]}
    missing = [p for p in positions if p not in scenes]
    if missing:
        raise SystemExit(f"cenas inexistentes no projeto: {missing}")
    return [scenes[p] for p in positions]


def _sheet_cmd(args: argparse.Namespace) -> int:
    ffmpeg = args.ffmpeg or load_settings().ffmpeg_path or shutil.which("ffmpeg")
    ffprobe = _ffprobe_for(ffmpeg) if ffmpeg else None
    if not ffmpeg or not ffprobe:
        raise SystemExit("FFmpeg/ffprobe não encontrado")
    res = dense_review_material(args.video, args.saida, scene=args.cena, ffmpeg=ffmpeg, ffprobe=ffprobe)
    print(json.dumps({"folha": str(res.dense_path), "visao_geral": str(res.overview_path), "lista": str(res.checklist_path),
                      "quadros": res.frames, "tempo_nos_quadros": res.timestamps}, ensure_ascii=False, indent=1))  # fmt: skip
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m alterlife.routine", description="Rotina por cena v1")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("cena", "lote"):
        p = sub.add_parser(name)
        p.add_argument("--projeto", required=True)
        if name == "cena":
            p.add_argument("--cena", type=int, help="posição da cena")
            p.add_argument("--bloco", help="id do bloco (em vez da posição)")
        else:
            p.add_argument("--cenas", required=True, help="ex.: 1-12 ou 3,5,7")
        p.add_argument("--modo", choices=["ate_fila", "completo"], default="ate_fila")
        p.add_argument("--teto", type=int, help="teto de créditos (obrigatório no completo)")
        p.add_argument(
            "--gasto",
            type=int,
            help="créditos já gastos (possíveis) antes desta chamada; obrigatório no completo",
        )
        p.add_argument("--flow-project", help="projeto do Flow esperado na leitura (completo)")
        p.add_argument(
            "--linha", action="append", default=[], help="linha obrigatória no texto exato (repetível)"
        )
        p.add_argument(
            "--permitir-copia", action="store_true", help="autoriza cópia de imagem não localizada"
        )
        p.add_argument("--modelo", default="video-omni")
        p.add_argument("--modo-video", choices=["Elementos", "Frames"], default="Elementos")
        p.add_argument("--url", default="http://127.0.0.1:8799", help="instância do estúdio (padrão: agente)")
        p.add_argument(
            "--agente",
            default=os.environ.get("ALTERLIFE_AGENTE"),
            help="agente que roda a rotina (ex.: Claude, GeminiOMP), enviado em X-Alterlife-Agente; padrão: a "
            "variável ALTERLIFE_AGENTE. Sem ele, os pedidos são de agente não identificado",
        )
        p.add_argument("--pasta", type=Path, help="pasta da rotina (padrão: projects/<projeto>/rotina)")
    f = sub.add_parser("folha", help="folha densa (0,2 s, com tempo) e lista de 6 itens de um vídeo")
    f.add_argument("video", type=Path)
    f.add_argument("--cena", required=True, help="código da cena, ex.: C09")
    f.add_argument("--saida", type=Path, required=True, help="pasta onde ficam a folha e a lista")
    f.add_argument("--ffmpeg", help="caminho do FFmpeg (padrão: o configurado no estúdio ou o do PATH)")
    e = sub.add_parser("episodio", help="Esteira retomável do episódio; nunca aprova")
    e.add_argument("projeto")
    e.add_argument("acao", nargs="?", choices=["refazer"])
    e.add_argument("cena", nargs="?")
    e.add_argument("--ate", choices=STAGES, default="edicao")
    e.add_argument("--motivo")
    e.add_argument("--prompt-patch")
    e.add_argument("--url", default=os.environ.get("ALTERLIFE_URL", "http://127.0.0.1:8799"))
    e.add_argument("--agente", default=os.environ.get("ALTERLIFE_AGENTE"))
    e.add_argument("--pasta", type=Path)
    e.add_argument("--serie")
    e.add_argument("--ep", type=int)
    e.add_argument("--de", dest="anterior")
    e.add_argument("--roteiro", type=Path)
    args = parser.parse_args(argv)
    if args.cmd == "folha":
        return _sheet_cmd(args)
    if args.cmd == "episodio":
        api = StudioApi(HttpClient(args.url), agent=args.agente)
        if args.projeto == "novo":
            if not args.serie or args.ep is None or not args.anterior or not args.roteiro:
                parser.error("episodio novo exige --serie, --ep, --de e --roteiro")
            try:
                script = json.loads(args.roteiro.read_text(encoding="utf-8-sig"))
                out = api.new_episode(args.serie, args.ep, args.anterior, script)
            except (OSError, ValueError, ApiError) as exc:
                print(f"Não foi possível preparar o episódio: {exc}", file=sys.stderr)
                return 2
            print(json.dumps(out, ensure_ascii=False, indent=1))
            return 0
        root = args.pasta or load_settings().projects_dir / args.projeto / "esteira"
        if args.acao == "refazer":
            if not args.cena or not args.motivo or not args.prompt_patch:
                parser.error("refazer exige C09, --motivo e --prompt-patch")
            state = api.get(f"/api/projects/{args.projeto}/episode")
            out = api.post(f"/api/projects/{args.projeto}/episode/redo", {
                "expected_revision": state["revision"], "scene": args.cena,
                "reason": args.motivo, "prompt_patch": args.prompt_patch,
            })
        else:
            out = EpisodeRoutine(api, args.projeto, root, RoutineConfig(ffmpeg=load_settings().ffmpeg_path)).run(args.ate)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 3 if out.get("waiting") else 0
    if args.modo == "completo" and (args.teto is None or args.gasto is None or not args.flow_project):
        parser.error(
            "o modo completo exige --teto, --gasto e --flow-project (nada é presumido sobre créditos)"
        )
    api = StudioApi(HttpClient(args.url), agent=args.agente)
    if args.cmd == "cena":
        if not args.bloco and args.cena is None:
            parser.error("informe --cena ou --bloco")
        blocks = [args.bloco] if args.bloco else _blocks(api, args.projeto, [args.cena])
    else:
        blocks = _blocks(api, args.projeto, _positions(args.cenas))
    root = args.pasta or (load_settings().projects_dir / args.projeto / "rotina")
    tasks = [
        SceneTask(project_id=args.projeto, block_id=b, mode=args.modo, export_model=args.modelo,
                  video_mode=args.modo_video, required_lines=args.linha, max_credits=args.teto,
                  spent_credits=args.gasto or 0, flow_project=args.flow_project, allow_copy=args.permitir_copia)
        for b in blocks
    ]  # fmt: skip
    outcomes = run_batch(
        api, tasks, RoutineFiles(root), config=RoutineConfig(ffmpeg=load_settings().ffmpeg_path)
    )
    print(json.dumps([o.as_dict() for o in outcomes], ensure_ascii=False, indent=1))
    return 3 if any(o.status == "excecao" for o in outcomes) else 0


if __name__ == "__main__":
    sys.exit(main())
