"""Galeria de vídeos de referência do banco de movimentos (M02).

- Conjunto Fenaky: lê `recipes.json` e prefere o original em alta de `videos/originais/` (listado e com SHA-256 em
  `manifesto-originais.json`, gravado por `scripts/fenaky_originais.py`); sem ele, cai para a cópia leve
  `videos/playback/<id>.mp4`. Importa cada vídeo pelo caminho de sempre (original, SHA-256, trecho, miniatura, folha),
  com origem e licença numa linha. Rodar de novo não duplica: o vídeo cujo SHA-256 já está no banco do projeto, ou
  cuja receita já está ligada a um movimento, é pulado (e ganha a receita, se ainda não tiver). O movimento que entrou
  pela cópia leve e agora tem original ganha revisão nova com o original (mesmo movimento, trecho e conferências).
- Pexels: busca com a chave de `<dados>/segredos/pexels.key` (nunca devolvida nem registrada); importar baixa o arquivo
  vertical escolhido e entra como licenciado (licença Pexels).
- A ligação vídeo ↔ origem/receita fica em `referencia.json`, na pasta do movimento (sem mudar o banco); a
  compatibilidade (`compat_of`) continua decidindo o que pode virar vídeo.
"""

from __future__ import annotations

import json
import tempfile
import threading
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from ..config import Settings
from ..domain.errors import ImportRejected, InvalidOperation, NotFound, ToolFailed
from ..domain.influencer import (
    FenakyImportResult,
    MotionKind,
    MotionRecipe,
    MotionReference,
    MotionView,
    PexelsImport,
    PexelsSearch,
    PexelsVideo,
    RecipeRole,
)
from ..storage.database import Database
from ..storage.media import MediaStore, sha256_file
from ..storyboard.queries import project_row
from .motions import MAX_MOTION_BYTES, _folder, get_motion, import_motion, replace_original

REFERENCE_FILE = "referencia.json"
FENAKY_LICENSE = "Fenaky, autorização de reuso do criador relatada por Coletex em 11/10/2026"
PEXELS_LICENSE = "Licença Pexels: uso gratuito, atribuição opcional (https://www.pexels.com/license/)"
PEXELS_API = "https://api.pexels.com/videos"
PEXELS_PER_PAGE = 24
PEXELS_MEDIA_HOSTS = ("pexels.com", "vimeo.com", "vimeocdn.com")
ORIGINALS_MANIFEST = Path("videos") / "originais" / "manifesto-originais.json"
# O original e a cópia leve são o mesmo vídeo quando a duração bate (± 0,2 s).
ORIGINAL_DURATION_TOLERANCE_US = 200_000
_fenaky_lock = threading.Lock()


def _reference_path(store: MediaStore, project_id: str, motion_id: str) -> Path:
    return store.project_dir(project_id) / _folder(motion_id) / REFERENCE_FILE


def _write_reference(store: MediaStore, project_id: str, motion_id: str, data: dict) -> None:
    path = _reference_path(store, project_id, motion_id)
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    part.replace(path)


def _link_recipe(store: MediaStore, project_id: str, motion_id: str, key: str, recipe: MotionRecipe) -> bool:
    """Liga a receita ao vídeo. O conjunto tem vídeos idênticos com receitas diferentes: o vídeo entra uma vez e
    guarda todas. Falso se esta receita já estava ligada."""
    path = _reference_path(store, project_id, motion_id)
    data = (
        json.loads(path.read_text(encoding="utf-8"))
        if path.is_file()
        else {"source": "fenaky", "keys": [], "recipes": []}
    )
    if f"fenaky:{key}" in data["keys"]:
        return False
    data["keys"].append(f"fenaky:{key}")
    data["recipes"].append(recipe.model_dump())
    _write_reference(store, project_id, motion_id, data)
    return True


def list_references(db: Database, store: MediaStore, project_id: str) -> list[MotionReference]:
    """Origem e receita dos vídeos do banco que vieram de um conjunto ou de uma busca."""
    with db.read() as conn:
        project_row(conn, project_id)
        ids = [
            r[0]
            for r in conn.execute("SELECT id FROM influencer_motions WHERE project_id = ?", (project_id,))
        ]
    out: list[MotionReference] = []
    for motion_id in ids:
        path = _reference_path(store, project_id, motion_id)
        if path.is_file():
            out.append(MotionReference(motion_id=motion_id, **json.loads(path.read_text(encoding="utf-8"))))
    return out


def _motion_by_sha(db: Database, project_id: str, digest: str) -> str | None:
    with db.read() as conn:
        row = conn.execute(
            "SELECT id FROM influencer_motions WHERE project_id = ? AND original_sha256 = ? ORDER BY created_at",
            (project_id, digest),
        ).fetchone()
    return row[0] if row else None


def recipe_of(raw: dict) -> MotionRecipe:
    cast = raw.get("elenco") or {}
    return MotionRecipe(
        titulo=str(raw.get("titulo") or raw["id"]), categoria=str(raw.get("categoria") or ""),
        formato=str(raw.get("formato") or ""), pessoas_min=cast.get("minimo"), pessoas_max=cast.get("maximo"),
        papeis=[RecipeRole(papel=str(p.get("papel") or ""), acao=str(p.get("acao") or "")) for p in cast.get("papeis") or []],
        prompt_visivel=str(raw.get("promptVisivel") or ""),
    )  # fmt: skip


def _kind_of(category: str) -> MotionKind:
    return "danca" if "danca" in category else "gesto"


def _originals(folder: Path) -> dict[str, tuple[Path, str]]:
    """id → (arquivo em alta, SHA-256 do manifesto); inclui as substituições registradas no manifesto."""
    path = folder / ORIGINALS_MANIFEST
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    root = folder.resolve()
    out: dict[str, tuple[Path, str]] = {}
    for item in [*data.get("itens", []), *data.get("substituicoes", [])]:
        file = (folder / item["arquivo"]).resolve()
        if file.is_relative_to(root):
            out[str(item["id"])] = (file, item["sha256"])
    return out


def _fenaky_video(
    folder: Path, key: str, originals: dict[str, tuple[Path, str]]
) -> tuple[Path, str, bool] | None:
    """(arquivo, SHA-256, veio do playback). O original só vale se o arquivo bater com o SHA-256 do manifesto."""
    if key in originals:
        path, expected = originals[key]
        if path.is_file():
            digest, _ = sha256_file(path)
            if digest == expected:
                return path, digest, False
    path = _playback(folder, key)
    return (path, sha256_file(path)[0], True) if path.is_file() else None


def _playback(folder: Path, key: str) -> Path:
    return folder / "videos" / "playback" / f"{key}.mp4"


def _fenaky_keys(db: Database, store: MediaStore, project_id: str) -> dict[str, str]:
    """id da receita → movimento a que ela já está ligada (referencia.json)."""
    return {
        k.removeprefix("fenaky:"): ref.motion_id
        for ref in list_references(db, store, project_id)
        for k in ref.keys
        if k.startswith("fenaky:")
    }


def import_fenaky(
    db: Database, store: MediaStore, settings: Settings, project_id: str, actor: str
) -> FenakyImportResult:
    """Importa os vídeos do conjunto Fenaky que ainda não estão no banco do projeto e liga cada receita ao seu vídeo.
    O movimento que ainda guarda a cópia leve ganha o original, quando há, numa revisão nova."""
    folder = settings.fenaky_dir
    if folder is None or not (folder / "recipes.json").is_file():
        raise NotFound(
            f"Conjunto Fenaky não encontrado em {folder}: falta recipes.json. Rode o instalar-tudo.bat (ele baixa a "
            "galeria de referência do GitHub) ou informe a pasta em ALTERLIFE_FENAKY_DIR ou em alterlife.toml "
            "([importacao] fenaky)."
        )
    with db.read() as conn:
        project_row(conn, project_id)
    recipes = json.loads((folder / "recipes.json").read_text(encoding="utf-8"))
    originals = _originals(folder)
    imported = linked = already = 0
    failed: list[str] = []
    playback: list[str] = []
    upgraded: list[str] = []
    with _fenaky_lock:
        by_key = _fenaky_keys(db, store, project_id)
        by_light: dict[str, str] = {}  # SHA-256 da cópia leve → movimento (gêmeos: mesma cópia leve)
        for raw in recipes:
            key = str(raw["id"])
            found = _fenaky_video(folder, key, originals)
            if found is None:
                failed.append(f"{key}: vídeo não encontrado em videos/originais nem em videos/playback")
                continue
            video, digest, from_playback = found
            if from_playback:
                playback.append(key)
            light = _playback(folder, key)
            light_sha = digest if from_playback else (sha256_file(light)[0] if light.is_file() else None)
            recipe = recipe_of(raw)
            existing = (
                _motion_by_sha(db, project_id, digest) or by_key.get(key)
                or (light_sha and (by_light.get(light_sha) or _motion_by_sha(db, project_id, light_sha)))
            )  # fmt: skip
            # Ainda guarda a cópia leve e o arquivo achado é outro (o original): revisão nova, mesmo movimento.
            if existing and digest != light_sha and get_motion(db, existing).original_sha256 == light_sha:
                try:
                    replace_original(
                        db, store, settings, existing, video, original_name=video.name,
                        tolerance_us=ORIGINAL_DURATION_TOLERANCE_US, actor=actor,
                        note=f"Fenaky {key}: original em alta no lugar da cópia leve (videos/playback).",
                    )  # fmt: skip
                except (ImportRejected, InvalidOperation, ToolFailed) as exc:
                    failed.append(f"{key}: original não substituiu a cópia leve: {exc}")
                    continue
                upgraded.append(key)
            if existing:
                if _link_recipe(store, project_id, existing, key, recipe):
                    linked += 1
                else:
                    already += 1
            else:
                try:
                    motion = import_motion(
                        db, store, settings, project_id, video, original_name=video.name, title=recipe.titulo,
                        kind=_kind_of(recipe.categoria), rights="licensed", origin=f"Fenaky · {key}", performer="",
                        rights_note=FENAKY_LICENSE, actor=actor,
                    )  # fmt: skip
                except (ImportRejected, InvalidOperation, ToolFailed) as exc:
                    failed.append(f"{key}: {exc}")
                    continue
                existing = motion.id
                _link_recipe(store, project_id, existing, key, recipe)
                imported += 1
            by_key[key] = existing
            if light_sha:
                by_light.setdefault(light_sha, existing)
    return FenakyImportResult(
        folder=str(folder),
        total=len(recipes),
        imported=imported,
        linked=linked,
        already=already,
        failed=failed,
        playback=playback,
        upgraded=upgraded,
    )


# ── Pexels ──────────────────────────────────────────────────────────────────────────────────────────────────────


def pexels_key_path(settings: Settings) -> Path:
    return settings.data_dir / "segredos" / "pexels.key"


def _pexels_key(settings: Settings) -> str | None:
    path = pexels_key_path(settings)
    key = path.read_text(encoding="utf-8").strip() if path.is_file() else ""
    return key or None


def _pexels_get(key: str, path: str) -> dict:
    # Endereço fixo https da API do Pexels.
    request = Request(f"{PEXELS_API}{path}", headers={"Authorization": key, "User-Agent": "AlterLife-Studio"})  # noqa: S310
    try:
        with urlopen(request, timeout=30) as response:  # noqa: S310
            return json.loads(response.read())
    except HTTPError as exc:
        hint = " Confira a chave em segredos/pexels.key." if exc.code in (401, 403) else ""
        raise ToolFailed(f"O Pexels respondeu {exc.code}.{hint}", code="pexels_failed") from exc
    except (URLError, TimeoutError) as exc:
        raise ToolFailed(
            "Não foi possível falar com o Pexels (sem internet?).", code="pexels_offline"
        ) from exc


def _title_of(page_url: str, video_id: int) -> str:
    slug = urlsplit(page_url).path.rstrip("/").rsplit("/", 1)[-1]
    words = slug.removesuffix(str(video_id)).strip("-").replace("-", " ").strip()
    return (words[:1].upper() + words[1:]) if words else f"Vídeo Pexels {video_id}"


def _preview_file(files: list[dict]) -> str | None:
    mp4 = [f for f in files if f.get("file_type") == "video/mp4" and f.get("link") and f.get("width")]
    return min(mp4, key=lambda f: f["width"])["link"] if mp4 else None


def _import_file(files: list[dict]) -> dict | None:
    """O arquivo para o banco: MP4 vertical de até 1080 px de largura, o maior; senão o menor que houver."""
    mp4 = [f for f in files if f.get("file_type") == "video/mp4" and f.get("link") and f.get("width")]
    fits = [f for f in mp4 if f["width"] <= 1080]
    if fits:
        return max(fits, key=lambda f: f["width"])
    return min(mp4, key=lambda f: f["width"]) if mp4 else None


def _video_of(raw: dict) -> PexelsVideo:
    pictures = raw.get("video_pictures") or []
    return PexelsVideo(
        id=raw["id"], page_url=raw.get("url") or "", title=_title_of(raw.get("url") or "", raw["id"]),
        author=(raw.get("user") or {}).get("name") or "", duration_s=int(raw.get("duration") or 0),
        width=int(raw.get("width") or 0), height=int(raw.get("height") or 0),
        image=raw.get("image") or (pictures[0]["picture"] if pictures else ""),
        preview_url=_preview_file(raw.get("video_files") or []),
    )  # fmt: skip


def search_pexels(settings: Settings, query: str, page: int = 1) -> PexelsSearch:
    """Busca vídeos verticais no Pexels. Sem chave, não busca: diz onde pôr a chave."""
    key = _pexels_key(settings)
    query = query.strip()[:100]
    page = max(1, min(page, 50))
    empty = PexelsSearch(configured=key is not None, key_path=str(pexels_key_path(settings)), query=query, page=page,
                         total=0, videos=[])  # fmt: skip
    if key is None or not query:
        return empty
    params = urlencode({"query": query, "orientation": "portrait", "per_page": PEXELS_PER_PAGE, "page": page})
    data = _pexels_get(key, f"/search?{params}")
    return empty.model_copy(update={
        "total": int(data.get("total_results") or 0), "videos": [_video_of(v) for v in data.get("videos") or []],
    })  # fmt: skip


def _download(url: str, target: Path) -> None:
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.scheme != "https" or not any(host == h or host.endswith(f".{h}") for h in PEXELS_MEDIA_HOSTS):
        raise ImportRejected("O endereço do arquivo não é do Pexels: nada foi baixado.")
    size = 0
    try:
        request = Request(url, headers={"User-Agent": "AlterLife-Studio"})  # noqa: S310 - https do Pexels, conferido acima
        with urlopen(request, timeout=120) as source, target.open("wb") as out:  # noqa: S310
            while chunk := source.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_MOTION_BYTES:
                    raise ImportRejected("O vídeo passa do limite de 300 MB do banco de movimentos.")
                out.write(chunk)
    except (HTTPError, URLError, TimeoutError) as exc:
        raise ToolFailed("Não foi possível baixar o vídeo do Pexels.", code="pexels_download") from exc


def import_pexels(
    db: Database, store: MediaStore, settings: Settings, project_id: str, data: PexelsImport, actor: str
) -> MotionView:
    """Baixa o vídeo escolhido e o guarda no banco como licenciado (licença Pexels), com autor e página na origem.
    Se o mesmo arquivo já está no banco do projeto, devolve o que está lá."""
    key = _pexels_key(settings)
    if key is None:
        raise InvalidOperation(f"Falta a chave do Pexels em {pexels_key_path(settings)}.", code="pexels_key")
    with db.read() as conn:
        project_row(conn, project_id)
    raw = _pexels_get(key, f"/videos/{data.video_id}")
    video = _video_of(raw)
    chosen = _import_file(raw.get("video_files") or [])
    if chosen is None:
        raise ImportRejected("O Pexels não ofereceu um MP4 deste vídeo.")
    reference = {
        "source": "pexels",
        "keys": [f"pexels:{video.id}"],
        "recipes": [],
        "page_url": video.page_url,
        "author": video.author,
    }
    with tempfile.TemporaryDirectory(prefix="alterlife-movimento-pexels-") as work:
        file = Path(work) / f"pexels-{video.id}.mp4"
        _download(chosen["link"], file)
        digest, _ = sha256_file(file)
        existing = _motion_by_sha(db, project_id, digest)
        if existing:
            return get_motion(db, existing)
        motion = import_motion(
            db, store, settings, project_id, file, original_name=file.name, title=video.title, kind=data.kind,
            rights="licensed", origin=f"Pexels · {video.author} · {video.page_url}", performer="",
            rights_note=PEXELS_LICENSE, actor=actor,
        )  # fmt: skip
    _write_reference(store, project_id, motion.id, reference)
    return motion
