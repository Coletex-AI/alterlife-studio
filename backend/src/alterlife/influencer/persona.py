"""Pacote aberto de personagem. Valida tudo antes da transação; reaproveita os serviços da Biblioteca."""

from __future__ import annotations

import hashlib
import io
import json
import re
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path

from pydantic import ValidationError

from ..domain.errors import ImportRejected, InvalidOperation
from ..domain.influencer import InfluencerLook, ProfileSave
from ..domain.library import LibraryOrigin, ReferenceAttach
from ..domain.persona import Persona, PersonaImportResult
from ..editing.service import _probe_audio
from ..library.images import inspect_image
from ..library.inheritance import inherit_verified
from ..library.queries import entity_view, load_library
from ..library.service import (
    add_entity_variant,
    attach_reference,
    create_entity,
    get_entity,
    upload_reference_image,
)
from ..projects.service import _linked_roots, project_row, resolve_file
from ..request_agent import current_agent
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import normalize_relative_path, safe_join
from . import profiles
from .persona_signing import SIGNATURE_FILE, sign, verified

MAX_PACKAGE_BYTES = 100 * 1024 * 1024
MAX_MANIFEST_BYTES = 2 * 1024 * 1024
AUDIO_SUFFIXES = {".wav", ".mp3", ".ogg", ".m4a", ".webm", ".flac"}
UNTRUSTED_NOTE = "pacote de outra origem: aprovações não herdadas"
# Não transportamos os campos de conta, autores/decisores, armazenamento ou histórico bruto.
_PRIVATE_TEXT = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\|(?<!\w)/)[^\n\"<>]*|[\w.+-]+@[\w.-]+|(?<!\w)@[\w.]+")


def portable_text(text: str) -> str:
    return _PRIVATE_TEXT.sub("[dado privado omitido]", text)


def _portable(value):
    if isinstance(value, str):
        return portable_text(value)
    if isinstance(value, dict):
        return {k: _portable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_portable(v) for v in value]
    return value


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(data) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _reject(reason: str):
    return InvalidOperation(f"Pacote recusado: {reason} Nada foi importado. Baixe o pacote novamente e clique em Importar pacote de personagem.", code="persona_invalid")


def _zip(manifest: dict, files: dict[str, bytes], data_dir: Path) -> bytes:
    raw = _canonical(manifest)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, content in {"persona.json": raw, "persona.sha256": _hash(raw).encode("ascii"),
                              SIGNATURE_FILE: sign(data_dir, raw), **files}.items():
            archive.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), content)
    data = out.getvalue()
    if len(data) > MAX_PACKAGE_BYTES:
        raise _reject("o arquivo tem mais de 100 MB.")
    return data


def export_package(db, store, entity_id: str, object_ids: list[str] | None = None) -> tuple[bytes, str]:
    """Objetos são escolhidos explicitamente: a Biblioteca não tem vínculo objeto → personagem."""
    files: dict[str, bytes] = {}
    with db.read() as conn:
        source = profiles.character_row(conn, entity_id)
        project = project_row(conn, source["project_id"])
        imported_origin = conn.execute(
            "SELECT json_extract(details_json, '$.origin') AS origin FROM history "
            "WHERE subject_id = ? AND event_kind = 'persona_imported' ORDER BY id LIMIT 1", (entity_id,),
        ).fetchone()
        # Uma única leitura conserva estados, revisões e arquivos registrados coerentes.
        lib = load_library(conn, source["project_id"])
        # O banco aceita hash ausente; a vista pública pede texto. Só o instantâneo de transporte recebe
        # string vazia: a conferência abaixo lê o registro original e mantém verified=False.
        for asset_id, asset in lib.assets.items():
            if asset["sha256"] is None:
                lib.assets[asset_id] = {**dict(asset), "sha256": ""}
        chosen = [entity_view(lib, store, entity_id)]
        for object_id in dict.fromkeys(object_ids or []):
            obj = entity_view(lib, store, object_id) if object_id in lib.entities and lib.entities[object_id]["kind"] == "prop" else None
            if obj is None:
                raise _reject("um objeto escolhido não está neste projeto.")
            chosen.append(obj)
        refs_map, variants_map = {}, {}
        items = []
        for index, entity in enumerate(chosen):
            key = f"e{index}"
            variants = []
            for n, variant in enumerate(entity.variants):
                vkey = f"{key}-v{n}"
                variants_map[variant.id] = vkey
                original = {"name": variant.name, "variant_spec": variant.variant_spec, "notes": variant.notes}
                portable = _portable(original)
                variants.append({"key": vkey, "data": portable, "origin": variant.origin.value,
                                 "state": variant.review.state.value, "unchanged": portable == original})
            references = []
            for n, ref in enumerate(entity.references):
                asset = conn.execute("SELECT * FROM assets WHERE id = ?", (ref.asset.id,)).fetchone()
                path = resolve_file(store, asset, _linked_roots(conn, entity.project_id))
                try:
                    content = path.read_bytes()
                except OSError as exc:
                    raise _reject(f"a imagem “{portable_text(ref.caption)}” está ausente.") from exc
                info = inspect_image(content)
                digest = _hash(content)
                if asset["sha256"] and asset["sha256"] != digest:
                    raise _reject("uma imagem foi alterada na pasta do projeto.")
                filename = f"visual/{digest}{info.extension}"
                files[filename] = content
                rkey = f"{key}-r{n}"
                refs_map[ref.id] = rkey
                caption = portable_text(ref.caption)
                references.append({"key": rkey, "variant_key": variants_map.get(ref.variant_id), "caption": caption,
                                   "state": ref.review.state.value, "file": {"path": filename, "sha256": digest,
                                   "bytes": len(content), "verified": bool(asset["sha256"]) and caption == ref.caption}})
            original = {"kind": entity.kind.value, "name": entity.name, "identity_spec": entity.identity_spec,
                        "style_spec": entity.style_spec, "notes": entity.notes}
            portable = _portable(original)
            items.append({"key": key, "data": portable, "origin": entity.origin.value,
                          "state": entity.review.state.value, "unchanged": portable == original,
                          "variants": variants, "references": references})
        view = profiles.view_in(conn, store, source, lib)
        profile = None
        if view.current:
            current = view.current
            fields = _portable(current.fields.model_dump())
            fields["handle"] = ""
            look = current.look.model_dump()
            look["variant_id"] = variants_map.get(current.look.variant_id)
            look["master_reference_id"] = refs_map.get(current.look.master_reference_id)
            look["views"] = [
                {**v, "reference_id": refs_map[v["reference_id"]]}
                for v in look["views"] if v["reference_id"] in refs_map
            ]
            profile = {"fields": fields, "look": look, "state": current.status,
                       "unchanged": fields == current.fields.model_dump(), "sources_current": not view.needs_review}
        audio = None
        row = conn.execute("SELECT * FROM persona_audio WHERE entity_id = ?", (entity_id,)).fetchone()
        if row:
            try:
                content = safe_join(store.project_dir(source["project_id"]), row["relative_path"]).read_bytes()
            except (OSError, ValueError) as exc:
                raise _reject("a amostra de voz está ausente.") from exc
            if _hash(content) != row["sha256"]:
                raise _reject("a amostra de voz foi alterada.")
            filename = f"audio/{row['sha256']}{Path(row['relative_path']).suffix}"
            files[filename] = content
            audio = {"file": {"path": filename, "sha256": row["sha256"], "bytes": len(content),
                             "verified": portable_text(row["origin"]) == row["origin"]},
                     "origin": portable_text(row["origin"]), "state": row["state"]}
        manifest = {"schema_version": "alterlife.persona/1", "name": items[0]["data"]["name"],
                    "origin": portable_text(imported_origin["origin"] if imported_origin else project["name"])[:300],
                    "character": items[0], "objects": items[1:],
                    "influencer": profile, "audio": audio}
        Persona.model_validate(manifest)
        filename = re.sub(r"[^\w-]+", "-", manifest["name"]).strip("-") or "personagem"
        return _zip(manifest, files, db.path.parent), f"{filename}.persona.zip"


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("campo repetido")
        result[key] = value
    return result


def read_package(data: bytes, settings) -> tuple[Persona, dict[str, bytes], str, bool]:
    if len(data) > MAX_PACKAGE_BYTES:
        raise _reject("o arquivo tem mais de 100 MB.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            names = [e.filename for e in entries]
            if len(entries) > 1000 or len(set(names)) != len(names) or len({n.casefold() for n in names}) != len(names):
                raise ValueError("arquivos repetidos ou excesso de arquivos")
            if sum(e.file_size for e in entries) > MAX_PACKAGE_BYTES:
                raise ValueError("conteúdo descompactado acima de 100 MB")
            for entry in entries:
                normalized = str(normalize_relative_path(entry.filename))
                if normalized != entry.filename or entry.is_dir() or entry.flag_bits & 1 or (entry.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError("caminho de arquivo não permitido")
            if "persona.json" not in names or "persona.sha256" not in names:
                raise ValueError("faltam persona.json ou persona.sha256")
            if archive.getinfo("persona.json").file_size > MAX_MANIFEST_BYTES or archive.getinfo("persona.sha256").file_size != 64:
                raise ValueError("cadastro ou conferência inválida")
            raw = archive.read("persona.json")
            if archive.read("persona.sha256").decode("ascii") != _hash(raw):
                raise ValueError("o cadastro foi alterado")
            document = json.loads(raw, object_pairs_hook=_unique_pairs)
            persona = Persona.model_validate(document)
            if persona.model_dump(mode="json") != document or _portable(document) != document or persona.influencer and persona.influencer.fields.handle:
                raise ValueError("cadastro alterado, incompleto ou com dados privados")
            entities = [persona.character, *persona.objects]
            if persona.character.data.kind != "character" or any(e.data.kind != "prop" for e in persona.objects):
                raise ValueError("o pacote precisa de um personagem e objetos")
            keys = []
            records = []
            for entity in entities:
                LibraryOrigin(entity.origin)
                keys.append(entity.key)
                variants = {v.key for v in entity.variants}
                for variant in entity.variants:
                    LibraryOrigin(variant.origin)
                    keys.append(variant.key)
                for ref in entity.references:
                    keys.append(ref.key)
                    if ref.variant_key is not None and ref.variant_key not in variants:
                        raise ValueError("aparência de uma imagem não encontrada")
                    if not ref.file.path.startswith("visual/"):
                        raise ValueError("uma imagem está fora de visual/")
                    records.append(ref.file)
            if len(keys) != len(set(keys)):
                raise ValueError("itens repetidos no cadastro")
            if persona.influencer:
                look = persona.influencer.look
                refs = {r.key: r for r in persona.character.references}
                variants = {v.key for v in persona.character.variants}
                if look.variant_id is not None and look.variant_id not in variants:
                    raise ValueError("aparência da ficha não encontrada")
                picked = ([look.master_reference_id] if look.master_reference_id else []) + [v.reference_id for v in look.views]
                if any(k not in refs or refs[k].variant_key != look.variant_id for k in picked):
                    raise ValueError("imagem da ficha não encontrada ou de outra aparência")
            if persona.audio:
                if not persona.audio.file.path.startswith("audio/") or Path(persona.audio.file.path).suffix.lower() not in AUDIO_SUFFIXES:
                    raise ValueError("a amostra de voz não está em audio/ ou tem formato desconhecido")
                records.append(persona.audio.file)
            expected = {"persona.json", "persona.sha256", *(r.path for r in records)}
            if SIGNATURE_FILE in names:
                expected.add(SIGNATURE_FILE)
            if set(names) != expected:
                raise ValueError("há arquivos ausentes ou arquivos fora do cadastro")
            files = {}
            for record in records:
                if record.path not in files:
                    files[record.path] = archive.read(record.path)
                content = files[record.path]
                if len(content) != record.bytes or _hash(content) != record.sha256:
                    raise ValueError("uma imagem ou amostra de voz foi alterada")
                if record.path.startswith("visual/"):
                    info = inspect_image(content)
                    if Path(record.path).suffix != info.extension:
                        raise ValueError("formato de imagem diferente do cadastro")
            if persona.audio:
                with tempfile.TemporaryDirectory(prefix="alterlife-persona-voz-") as temporary:
                    path = Path(temporary) / Path(persona.audio.file.path).name
                    path.write_bytes(files[persona.audio.file.path])
                    _probe_audio(settings, path)
            signature = (archive.read(SIGNATURE_FILE) if SIGNATURE_FILE in names
                         and archive.getinfo(SIGNATURE_FILE).file_size == 64 else None)
            return persona, files, _hash(_canonical(document)), verified(settings.data_dir, raw, signature)
    except (ValueError, KeyError, UnicodeError, ValidationError, zipfile.BadZipFile, RuntimeError, OSError, InvalidOperation, ImportRejected) as exc:
        raise _reject("o arquivo está incompleto, foi alterado ou não é um .persona.zip válido.") from exc


class _PackageDatabase(Database):
    """Mesmo padrão do preparo F2-38: serviços participam da transação externa."""

    def __init__(self, db, conn):
        super().__init__(db.path)
        self.conn = conn

    @contextmanager
    def read(self):
        yield self.conn

    @contextmanager
    def transaction(self):
        yield self.conn


def import_package(db, store, settings, project_id: str, data: bytes, actor: str, actor_kind: str) -> PersonaImportResult:
    persona, files, digest, signed_here = read_package(data, settings)
    human_import = actor_kind == "human" and settings.reviewer_kind == "human" and not current_agent()
    can_inherit = signed_here and human_import
    note = (f"herdada do pacote {persona.name} (mesmo arquivo)" if can_inherit else
            "importação por agente: aprovações não herdadas" if signed_here else UNTRUSTED_NOTE)
    with db.transaction() as conn:
        project_row(conn, project_id)
        prior = conn.execute("SELECT * FROM persona_imports WHERE project_id = ? AND package_sha256 = ?", (project_id, digest)).fetchone()
        if prior:
            result = json.loads(prior["result_json"])
            result.update(created=False, message="Este pacote já está neste projeto. Nenhum personagem foi duplicado.")
            return PersonaImportResult.model_validate(result)
        tx = _PackageDatabase(db, conn)
        variants, refs, imported = {}, {}, []
        now = utc_now()
        revision_note = None if can_inherit else note
        for source in [persona.character, *persona.objects]:
            entity = create_entity(tx, store, project_id, source.data, actor, revision_note=revision_note)
            conn.execute("UPDATE library_entities SET origin = ? WHERE id = ?", (source.origin, entity.id))
            for variant in source.variants:
                item = add_entity_variant(tx, store, entity.id, variant.data, actor, revision_note=revision_note)
                variants[variant.key] = item.id
                conn.execute("UPDATE library_variants SET origin = ? WHERE id = ?", (variant.origin, item.id))
            for ref in source.references:
                asset = upload_reference_image(tx, store, project_id, files[ref.file.path], Path(ref.file.path).name, actor).asset
                stored = conn.execute("SELECT * FROM assets WHERE id = ?", (asset.id,)).fetchone()
                if _hash(resolve_file(store, stored, _linked_roots(conn, project_id)).read_bytes()) != ref.file.sha256:
                    raise _reject("uma imagem já guardada neste projeto foi alterada.")
                item = attach_reference(tx, store, entity.id, ReferenceAttach(asset_id=asset.id,
                    variant_id=variants.get(ref.variant_key), caption=ref.caption), actor, revision_note=revision_note)
                refs[ref.key] = item.id
            copied = get_entity(tx, store, entity.id)
            if can_inherit and source.unchanged:
                inherit_verified(conn, copied, source.state == "approved",
                    {variants[v.key] for v in source.variants if v.state == "approved" and v.unchanged},
                    {refs[r.key] for r in source.references if r.state == "approved"},
                    {refs[r.key] for r in source.references if r.file.verified}, note, actor, now)
            imported.append(entity.id)
        entity_id = imported[0]
        if persona.influencer:
            profile = persona.influencer
            look = profile.look.model_dump()
            look["variant_id"] = variants.get(profile.look.variant_id)
            look["master_reference_id"] = refs.get(profile.look.master_reference_id)
            for v in look["views"]:
                v["reference_id"] = refs[v["reference_id"]]
            entity = profiles.character_row(conn, entity_id)
            library = load_library(conn, project_id)
            current = profiles.available_sources(library, entity)
            new_look = InfluencerLook.model_validate(look)
            sources = [current[key] for key in profiles.look_keys(entity_id, new_look)]
            view = profiles.save_profile(tx, store, entity_id, ProfileSave(expected_revision=0,
                fields=profile.fields, look=new_look, sources_read=[s.model_dump() for s in sources],
                note=(f"Importada do pacote {persona.name}; conferir antes de mudar ou usar." if can_inherit else note)), actor, actor_kind)
            if can_inherit and profile.state == "approved" and profile.unchanged and profile.sources_current and sources and all(s.state == "approved" for s in sources) and not view.approval_blockers:
                conn.execute("UPDATE influencer_profiles SET status = 'approved', decided_by = ?, decided_kind = 'agent', decided_at = ?, decision_note = ? WHERE entity_id = ? AND revision = 1", (actor, now, note, entity_id))
        if persona.audio:
            audio = persona.audio
            relative = f"persona/audio/{audio.file.sha256}{Path(audio.file.path).suffix}"
            target = safe_join(store.project_dir(project_id), relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(files[audio.file.path])
            conn.execute("INSERT INTO persona_audio VALUES (?, ?, ?, ?, ?, ?)", (entity_id, relative,
                audio.file.sha256, audio.file.bytes, audio.origin, "approved" if can_inherit and audio.state == "approved" and audio.file.verified else "draft"))
        result = PersonaImportResult(project_id=project_id, entity_id=entity_id, object_ids=imported[1:],
            package_sha256=digest, created=True, message="Personagem importado. Abra o cartão na Biblioteca para conferir; "
            + ("o que não herdou aprovação está em rascunho." if can_inherit else f"Tudo está em rascunho: {note}."))
        conn.execute("INSERT INTO persona_imports VALUES (?, ?, ?, ?, ?)", (project_id, digest, entity_id, dumps(result.model_dump()), now))
        record_history(conn, project_id, "persona_imported", f"Pacote {persona.name} importado: {note}.", actor,
            subject_type="library_entity", subject_id=entity_id, subject_revision=1,
            details={"package_sha256": digest, "origin": persona.origin, "items": imported,
                     "audio": bool(persona.audio), "inheritance_note": note}, now=now)
        return result
