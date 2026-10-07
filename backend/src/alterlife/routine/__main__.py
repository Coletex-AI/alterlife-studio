"""CLI da rotina por cena (fala com a instância do estúdio por HTTP; padrão: a de agente, 8799).

Exemplos:
  python -m alterlife.routine cena --projeto P --cena 7 --modo ate_fila
  python -m alterlife.routine cena --projeto P --cena 7 --modo completo --teto 180 --gasto 130 --flow-project F \\
      --linha "Plano médio fixo" --linha "Sem legendas"
  python -m alterlife.routine lote --projeto P --cenas 1-12 --modo ate_fila

Imprime o desfecho em JSON (pronto_para_fila, revisao_pendente ou excecao com motivo e dados). Código de saída: 0 sem
exceção, 3 com exceção (decisão do agente), 2 erro de uso. Nada é aprovado pela rotina."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..config import load_settings
from .client import HttpClient, StudioApi
from .engine import RoutineConfig, SceneTask, run_batch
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
        p.add_argument("--pasta", type=Path, help="pasta da rotina (padrão: projects/<projeto>/rotina)")
    args = parser.parse_args(argv)
    if args.modo == "completo" and (args.teto is None or args.gasto is None or not args.flow_project):
        parser.error(
            "o modo completo exige --teto, --gasto e --flow-project (nada é presumido sobre créditos)"
        )
    api = StudioApi(HttpClient(args.url))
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
    outcomes = run_batch(api, tasks, RoutineFiles(root), config=RoutineConfig())
    print(json.dumps([o.as_dict() for o in outcomes], ensure_ascii=False, indent=1))
    return 3 if any(o.status == "excecao" for o in outcomes) else 0


if __name__ == "__main__":
    sys.exit(main())
