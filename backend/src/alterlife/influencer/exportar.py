"""Baixa .persona.zip pela mesma rota do botão, sem acesso direto ao banco."""

import argparse
from pathlib import Path

from ..config import load_settings
from ..routine.client import ApiError
from .persona_client import export_via_http, local_client


def main() -> int:
    parser = argparse.ArgumentParser(description="Baixar pacote portátil do personagem.")
    parser.add_argument("tipo", choices=["pacote"])
    parser.add_argument("personagem", help="ID do personagem na Biblioteca.")
    parser.add_argument("--saida", type=Path, required=True, help="Destino .persona.zip.")
    parser.add_argument("--objeto", action="append", default=[], help="ID de objeto deste projeto; pode repetir.")
    parser.add_argument("--url", help="Endereço local do Estúdio aberto.")
    args = parser.parse_args()
    try:
        data = export_via_http(local_client(args.url or f"http://127.0.0.1:{load_settings().port}"), args.personagem, args.objeto)
        args.saida.write_bytes(data)
    except (ApiError, OSError, ValueError) as exc:
        parser.exit(1, f"Não foi possível baixar o pacote: {exc}\n")
    print(f"Pacote salvo em {args.saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
