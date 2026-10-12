"""T62: originais da Fenaky (baixados pelo script de console) para `videos/originais/<id>.mp4` + manifesto.

Para cada receita de `recipes.json`, o original vale quando é o mesmo vídeo da cópia leve `videos/playback/<id>.mp4`
(duração ± 0,2 s). O que já está em `videos/originais/<id>.mp4` é conferido e fica; o que falta é COPIADO (nunca
movido) de `<Downloads>/fenaky-original-<id>.mp4`. Um arquivo da pasta nunca é sobrescrito. O manifesto
`videos/originais/manifesto-originais.json` (id, arquivo, sha256, bytes, largura, altura, duração) é regravado com o
que foi conferido; a versão anterior fica ao lado (`manifesto-originais.anterior-<data>.json`). A importação do
estúdio (Influencer → banco de movimentos → “Conferir conjunto Fenaky”) troca a cópia leve pelo original no MESMO
movimento.

Uso (na pasta do repositório):
  backend\\.venv\\Scripts\\python scripts\\fenaky_originais.py --simular   # só confere e conta; não grava nada
  backend\\.venv\\Scripts\\python scripts\\fenaky_originais.py             # copia e grava o manifesto
Opções: --fenaky <pasta do conjunto> (padrão: a do alterlife.toml), --downloads <pasta> (padrão: ~/Downloads),
--relatorio <arquivo.json>.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend" / "src")]

from alterlife.config import Settings, load_settings  # noqa: E402
from alterlife.domain.errors import ImportRejected  # noqa: E402
from alterlife.influencer.referencias import (  # noqa: E402
    FENAKY_LICENSE,
    ORIGINAL_DURATION_TOLERANCE_US,
    ORIGINALS_MANIFEST,
)
from alterlife.media.probe import probe_media  # noqa: E402
from alterlife.storage.media import sha256_file  # noqa: E402

DOWNLOAD_PREFIX = "fenaky-original-"
DOWNLOAD_ORIGIN = "Fenaky, script de console na conta logada de Coletex (Downloads/fenaky-original-<id>.mp4)"


def _seconds(us: int) -> float:
    return round(us / 1_000_000, 3)


def _iso(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _check(original: Path, playback: Path, settings: Settings) -> tuple[dict, str | None]:
    """(medidas do original, motivo da recusa ou None). Mesmo vídeo = duração da cópia leve ± 0,2 s."""
    if not playback.is_file():
        return {}, "sem a cópia leve (videos/playback) para conferir"
    try:
        probe, light = probe_media(original, settings), probe_media(playback, settings)
    except ImportRejected as exc:
        return {}, f"não deu para ler o vídeo: {exc}"
    measures = {
        "largura": probe.width, "altura": probe.height, "duracao_s": _seconds(probe.duration_us),
        "duracao_copia_leve_s": _seconds(light.duration_us),
    }  # fmt: skip
    if abs(probe.duration_us - light.duration_us) > ORIGINAL_DURATION_TOLERANCE_US:
        return measures, (
            f"duração {measures['duracao_s']} s ≠ cópia leve {measures['duracao_copia_leve_s']} s: não é o mesmo vídeo"
        )
    return measures, None


def run(folder: Path, downloads: Path, settings: Settings, *, write: bool) -> dict:
    recipes = json.loads((folder / "recipes.json").read_text(encoding="utf-8"))
    manifest_path = folder / ORIGINALS_MANIFEST
    previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    prior = {str(i["id"]): i for i in previous.get("itens", [])}
    ids = [str(r["id"]) for r in recipes]
    items: dict[str, dict] = {}
    report: dict = {
        "pasta": str(folder), "downloads": str(downloads), "gravado": write, "receitas": len(ids),
        "ja_na_pasta": [], "copiados": [], "faltando": [], "recusados": {}, "divergentes": [],
    }  # fmt: skip
    for key in ids:
        target = folder / "videos" / "originais" / f"{key}.mp4"
        download = downloads / f"{DOWNLOAD_PREFIX}{key}.mp4"
        source = target if target.is_file() else download if download.is_file() else None
        if source is None:
            report["faltando"].append(key)
            continue
        measures, refused = _check(source, folder / "videos" / "playback" / f"{key}.mp4", settings)
        if refused:
            report["recusados"][key] = f"{source.name}: {refused}"
            report["faltando"].append(key)
            continue
        digest, size = sha256_file(source)
        if source == target:
            report["ja_na_pasta"].append(key)
            if download.is_file() and sha256_file(download)[0] != digest:
                report["divergentes"].append(key)  # a pasta fica como está; o download novo não a sobrescreve
            old = prior.get(key, {})
            origin = {
                "origem": old.get("origem") or "Fenaky (já em videos/originais; origem não registrada)",
                "proveniencia": old.get("proveniencia") or FENAKY_LICENSE,
                "baixado_em": old.get("baixado_em") or _iso(target.stat().st_mtime),
            }
        else:
            report["copiados"].append(key)
            origin = {"origem": DOWNLOAD_ORIGIN, "proveniencia": FENAKY_LICENSE,
                      "baixado_em": _iso(download.stat().st_mtime)}  # fmt: skip
            if write:
                part = target.with_name(f"{target.name}.part")
                shutil.copyfile(download, part)
                if sha256_file(part)[0] != digest:
                    part.unlink()
                    raise RuntimeError(f"{key}: a cópia não bate com o download (SHA-256). Nada foi gravado.")
                part.replace(target)
        items[key] = {"id": key, "arquivo": f"videos/originais/{key}.mp4", "sha256": digest, "bytes": size,
                      **measures, **origin}  # fmt: skip
    # Itens antigos fora das receitas atuais ficam registrados como estavam.
    kept = [i for k, i in prior.items() if k not in ids]
    missing = set(report["faltando"])
    manifest = {
        "itens": [*items.values(), *kept],
        "faltando": report["faltando"],
        "substituicoes": [s for s in previous.get("substituicoes", []) if str(s["id"]) in missing],
    }
    report["originais"] = len(items)
    report["maior_diferenca_duracao_s"] = max(
        (round(abs(i["duracao_s"] - i["duracao_copia_leve_s"]), 3) for i in items.values()), default=None
    )
    report["manifesto_mudou"] = manifest != previous
    if write and report["manifesto_mudou"]:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        if manifest_path.is_file():
            stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
            shutil.copyfile(
                manifest_path, manifest_path.with_name(f"manifesto-originais.anterior-{stamp}.json")
            )
        part = manifest_path.with_name(f"{manifest_path.name}.part")
        part.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        part.replace(manifest_path)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fenaky", type=Path, help="pasta do conjunto (com recipes.json)")
    parser.add_argument("--downloads", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--simular", action="store_true", help="só confere e conta; não copia nem grava")
    parser.add_argument("--relatorio", type=Path, help="grava o resultado em JSON")
    args = parser.parse_args(argv)
    settings = load_settings()
    folder = args.fenaky or settings.fenaky_dir
    if folder is None or not (folder / "recipes.json").is_file():
        print(f"Conjunto Fenaky não encontrado em {folder} (falta recipes.json). Use --fenaky <pasta>.")
        return 2
    report = run(folder, args.downloads, settings, write=not args.simular)
    if args.relatorio:
        args.relatorio.parent.mkdir(parents=True, exist_ok=True)
        args.relatorio.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    verb = "copiados" if not args.simular else "a copiar (simulação)"
    print(f"Receitas: {report['receitas']} · originais conferidos: {report['originais']} "
          f"(já na pasta {len(report['ja_na_pasta'])}, {verb} {len(report['copiados'])}) · "
          f"faltando: {len(report['faltando'])}")  # fmt: skip
    if report["maior_diferenca_duracao_s"] is not None:
        print(f"  maior diferença de duração original × cópia leve: {report['maior_diferenca_duracao_s']} s")
    for key, why in report["recusados"].items():
        print(f"  recusado {key}: {why}")
    if report["divergentes"]:
        print(
            f"  download diferente do que já está na pasta (a pasta ficou): {', '.join(report['divergentes'])}"
        )
    if report["faltando"]:
        print(f"  faltando: {', '.join(report['faltando'])}")
    if args.simular:
        print("Simulação: nada foi copiado nem gravado.")
    elif report["manifesto_mudou"]:
        print(f"Manifesto gravado: {folder / ORIGINALS_MANIFEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
