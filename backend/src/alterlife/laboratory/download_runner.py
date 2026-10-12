"""Executado no Python do vTower; reutiliza pesquisa/lab-baixar/baixar.py, sem expor proxies."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

# Falha definitiva ganha de 403/bloqueio: nunca trocar proxy para post privado/apagado.
DEFINITIVO = re.compile(
    r"private|deleted|removed|not found|does not exist|no longer available|video (?:is )?unavailable|"
    r"video (?:is )?not available|status code (?:10216|10222)|privado|apagado|removido", re.I,
)


def sanitizar(texto: str) -> str:
    return re.sub(r"https?://[^\s/@]+(?::[^\s/@]+)?@[^\s]+", "[proxy oculto]", texto)[:500]


class Silencioso:
    def debug(self, *_): pass
    def warning(self, *_): pass
    def error(self, *_): pass


def baixar_link(driver, url: str, destino: Path) -> dict:
    status = destino.parent / "download-status.json"
    if status.is_file():
        anterior = json.loads(status.read_text(encoding="utf-8"))
        if anterior.get("definitivo") and anterior.get("url") == url:
            return anterior
    if destino.is_file() and destino.stat().st_size:
        reg = {"url": url, "sucesso": True, "arquivo": str(destino), "reaproveitado": True}
        status.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
        return reg
    lista = driver.proxies()
    if not lista:
        raise RuntimeError("Lista de proxies vazia.")
    atual = driver.random.randrange(len(lista))
    reg = {"url": url, "sucesso": False, "definitivo": False}
    for tentativa in range(min(3, len(lista))):
        proxy = lista[atual]
        factory = driver._factory(proxy)
        # Uma chamada por proxy: yt-dlp não repete por dentro.
        def sem_repeticao(opts, factory=factory):
            return factory({**opts, "retries": 0, "fragment_retries": 0, "extractor_retries": 0,
                            "logger": Silencioso(), "noplaylist": True})
        try:
            r = driver.baixar(url, destino, ydl_factory=sem_repeticao)
        except driver.FalhaDownload as exc:
            texto = str(exc)
            reg.update(erro=sanitizar(texto), proxy=atual + 1, tentativas=tentativa + 1,
                       definitivo=bool(DEFINITIVO.search(texto)))
            # Persiste antes de qualquer outra ação: inclusive uma futura retomada respeita a negativa.
            status.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
            if reg["definitivo"] or not driver.BLOQUEIO.search(texto):
                break
            atual = (atual + 1) % len(lista)
        else:
            reg.update(sucesso=True, arquivo=str(r.caminho), bytes=r.bytes, proxy=atual + 1,
                       tentativas=tentativa + 1)
            reg.pop("erro", None)
            break
    status.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    return reg


def main():
    driver_path, vtower_root, url, destino = sys.argv[1:]
    sys.path.insert(0, str(Path(vtower_root) / "backend"))
    spec = importlib.util.spec_from_file_location("lab_baixar", driver_path)
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    target = Path(destino)
    target.parent.mkdir(parents=True, exist_ok=True)
    baixar_link(driver, url, target)


if __name__ == "__main__":
    main()
