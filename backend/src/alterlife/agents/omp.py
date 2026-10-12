"""Transporte OMP não interativo. Escolha e reservas pertencem ao router."""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np

EXTENSOES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}


class ModeloFalhou(Exception):
    """O modelo não respondeu (erro, tempo esgotado, programa ausente)."""

    def __init__(self, message: str, *, quota: bool = False) -> None:
        super().__init__(message)
        self.quota = quota


class Modelo(Protocol):
    nome: str

    def responder(self, sistema: str, contexto: str, imagem: tuple[bytes, str] | None) -> str: ...

    def responder_imagens(self, sistema: str, contexto: str, imagens: list[tuple[bytes, str]]) -> str: ...


def folhas_numeradas(imagens: list[tuple[bytes, str]]) -> tuple[list[tuple[bytes, str]], str]:
    """O canal Antigravity cai no teto OMP de 5 imagens; não deixar anexos serem descartados."""
    if len(imagens) <= 5:
        return imagens, ""
    por_folha = math.ceil(len(imagens) / 5)
    folhas = []
    for inicio in range(0, len(imagens), por_folha):
        lote = imagens[inicio:inicio + por_folha]
        colunas = min(3, len(lote))
        altura, largura, legenda = 854, 480, 40
        canvas = np.full((math.ceil(len(lote) / colunas) * (altura + legenda), colunas * largura, 3), 24, np.uint8)
        for pos, (data, _) in enumerate(lote):
            frame = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                raise ModeloFalhou(f"Imagem {inicio + pos} ilegível.")
            h, w = frame.shape[:2]
            escala = min(largura / w, altura / h)
            w, h = max(1, round(w * escala)), max(1, round(h * escala))
            x, y = pos % colunas * largura, pos // colunas * (altura + legenda)
            canvas[y + legenda:y + legenda + h, x:x + w] = cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA)
            cv2.putText(canvas, f"imagem {inicio + pos}", (x + 8, y + 29),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        ok, png = cv2.imencode(".png", canvas)
        if not ok:
            raise ModeloFalhou("Não foi possível montar a folha visual.")
        folhas.append((png.tobytes(), "image/png"))
    return folhas, ("Todos os anexos estão nas folhas numeradas, em ordem de leitura (esquerda→direita, cima→baixo). "
                    "O número 'imagem N' corresponde ao índice N, começando em 0, da lista imagens no contexto. "
                    "Compare TODAS as células, incluindo referências; use o evidence_id/frame_id e o segundo da "
                    "entrada correspondente, não o índice da folha. São miniaturas: declare limites para detalhes pequenos.")


def comando_omp() -> list[str]:
    """No Windows, omp.cmd só repassa ao Bun: chamar o Bun direto evita a reinterpretação dos argumentos pelo cmd."""
    explicito = os.environ.get("ATENDENTE_OMP")
    if explicito:
        return [explicito]
    omp = shutil.which("omp")
    if omp is None:
        raise ModeloFalhou("omp não encontrado no PATH.")
    pasta = Path(omp).parent
    cli = pasta / "node_modules" / "@oh-my-pi" / "pi-coding-agent" / "dist" / "cli.js"
    bun = pasta / "bun.exe" if (pasta / "bun.exe").is_file() else shutil.which("bun")
    if os.name == "nt" and cli.is_file() and bun:
        return [str(bun), str(cli)]
    return [omp]


class ModeloOmp:
    def __init__(self, modelo: str, esforco: str = "medium", tempo_limite_s: int = 300) -> None:
        self.nome = modelo
        self.esforco = esforco
        self.tempo_limite_s = tempo_limite_s

    def responder(self, sistema: str, contexto: str, imagem: tuple[bytes, str] | None) -> str:
        return self.responder_imagens(sistema, contexto, [imagem] if imagem else [])

    def responder_imagens(self, sistema: str, contexto: str, imagens: list[tuple[bytes, str]]) -> str:
        with tempfile.TemporaryDirectory(prefix="atendente-") as pasta:
            imagens, legenda = folhas_numeradas(imagens)
            Path(pasta, "pedido.md").write_text(contexto + "\n\n" + legenda, encoding="utf-8")
            anexos = ["@pedido.md"]
            for index, imagem in enumerate(imagens):
                nome = f"imagem-{index:04d}" + EXTENSOES.get(imagem[1], ".png")
                Path(pasta, nome).write_bytes(imagem[0])
                anexos.append("@" + nome)
            # Uma requisição por entrada: o OMP ainda reveza suas contas, mas não repete turns.
            Path(pasta, "router.yml").write_text(
                "retry:\n  enabled: false\n", encoding="utf-8"
            )
            cmd = [*comando_omp(), "-p", "--mode", "json", "--model", self.nome, "--thinking", self.esforco,
                   "--no-tools", "--no-session", "--no-skills", "--no-rules", "--no-extensions", "--no-title",
                   "--no-lsp", "--no-prewalk", "--config", str(Path(pasta, "router.yml")),
                   "--system-prompt", sistema, *anexos, "Devolva só o JSON pedido."]  # fmt: skip
            try:
                feito = subprocess.run(cmd, cwd=pasta, capture_output=True, timeout=self.tempo_limite_s,  # noqa: S603 - lista montada aqui, sem shell
                                       stdin=subprocess.DEVNULL, check=False,
                                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)  # fmt: skip
            except subprocess.TimeoutExpired as exc:
                raise ModeloFalhou(f"sem resposta em {self.tempo_limite_s} s") from exc
            except OSError as exc:
                raise ModeloFalhou(str(exc)) from exc
        saida = feito.stdout.decode("utf-8", errors="replace")
        messages = []
        for line in saida.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") == "message_end" and event.get("message", {}).get("role") == "assistant":
                messages.append(event["message"])
        last = messages[-1] if messages else {}
        if feito.returncode != 0 or last.get("stopReason") in ("error", "aborted"):
            erro = last.get("errorMessage") or feito.stderr.decode("utf-8", errors="replace").strip() or saida
            quota = bool(re.search(r"\b429\b|usage_limit_reached|RESOURCE_EXHAUSTED", erro, re.I))
            raise ModeloFalhou(f"OMP: {erro[-500:]}", quota=quota)
        if not last:
            raise ModeloFalhou("OMP não devolveu mensagem final.")
        return "".join(part["text"] for part in last.get("content", []) if part.get("type") == "text")
