"""X01: fila de imagens pelo Gemini web (gemini.google.com), feita pela extensão no navegador de Coletex.

- “Gerar ficha pelo Gemini” (Personagens novos): descrição + referência viram 8 pedidos, um por vista. A frente vai
  primeiro com a referência enviada; as outras vistas só saem depois e levam a imagem da frente como referência.
- Pedir variação de um candidato também pode usar a fila: a frente dele vira a referência de um lote novo.
- A extensão pega UM pedido por vez (índice único no banco), com pausa mínima entre pedidos (ritmo humano), e devolve
  os bytes com conta usada e tempo. O estúdio confere o SHA-256 e as dimensões lendo os próprios bytes.
- Limite de uso não conta como tentativa: o pedido volta à fila e a extensão troca de conta (u/0…u/4).
- Com todas as vistas, o lote vira um candidato de origem ``gemini-web`` pelo mesmo caminho dos pacotes do G01.

Nada aqui fala com o Google, gasta crédito ou aprova: aprovar continua só da pessoa, em Personagens novos.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from urllib.parse import unquote

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field

from ..domain.errors import InvalidOperation, NotFound
from ..domain.library import MAX_NAME_CHARS
from ..request_agent import current_agent
from ..storage.database import Database, utc_now
from ..storage.media import check_uuid, safe_join
from . import candidates
from .images import inspect_image

SHEETS_PATH = "/api/gemini-web/fichas"
VARIATION_PATH = "/api/gemini-web/variacoes"
BRIDGE_PREFIX = "/api/ponte/gemini"
MAX_IMAGE_BYTES = candidates.MAX_IMAGE_BYTES
# Referência em base64 dentro do JSON da tela: 4/3 do arquivo e folga para os textos.
MAX_SHEET_BODY_BYTES = MAX_IMAGE_BYTES * 4 // 3 + 256 * 1024
MAX_ATTEMPTS = 3
# Ritmo humano: entre o fim de um pedido e o envio do próximo (qualquer lote), pelo menos este intervalo.
PAUSE_SECONDS = 40
# Pedido que a extensão pegou e não respondeu: volta à fila (conta como tentativa).
STALE_MINUTES = 12
MODEL = "Gemini web (gemini.google.com)"
LICENSE = "Termos de uso do Google Gemini; gerado na conta pessoal de Coletex pelo navegador"
KIND_WORDS = {"character": "personagem", "setting": "cenário", "prop": "objeto"}

FRAME = (
    "Gere uma imagem nova com a sua ferramenta de geração de imagens (não pesquise na web nem use foto de banco). "
    "Fundo branco liso, luz de estúdio suave, sem texto nem marca d'água. {formato}"
)
FRONT_REF = (
    "Use a imagem anexada só como referência de estilo; crie um {kind} original, sem copiar o da imagem."
)
SAME_AS_FRONT = (
    "A imagem anexada é a vista de frente aprovada deste {kind}: mantenha exatamente o mesmo rosto, proporções, "
    "cores, roupa e acessórios. Mude só o ângulo ou a expressão pedida."
)
# Ordem e texto das vistas do plano do Antigravity (8 por personagem). (vista, descrição, quadrada?)
VIEWS: tuple[tuple[str, str, bool], ...] = (
    ("frente", "corpo inteiro, de frente, pose neutra", False),
    ("tres-quartos", "corpo inteiro, girado 45 graus (vista 3/4)", False),
    ("perfil", "corpo inteiro, de lado (perfil, 90 graus)", False),
    ("costas", "corpo inteiro, de costas", False),
    ("close", "busto e rosto, de frente", True),
    ("expressao-alegria", "busto, expressão de alegria", True),
    ("expressao-raiva", "busto, expressão de raiva", True),
    ("expressao-susto", "busto, expressão de susto", True),
)


def _fail(message: str, code: str = "gemini_web_invalid") -> InvalidOperation:
    return InvalidOperation(message, code=code)


def _now() -> datetime:
    return datetime.now(UTC)


def _parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def view_prompt(kind: str, style: str, description: str, view: str) -> str:
    """Prompt de uma vista: moldura fixa (gerar, não pesquisar), estilo, descrição e a vista pedida."""
    text, square = next((t, s) for v, t, s in VIEWS if v == view)
    word = KIND_WORDS[kind]
    parts = [
        FRAME.format(formato="Formato quadrado 1:1." if square else "Formato vertical 9:16."),
        f"Estilo: {style}.",
        f"{word.capitalize()}: {description}",
        f"Vista: {text}.",
        FRONT_REF.format(kind=word) if view == "frente" else SAME_AS_FRONT.format(kind=word),
    ]
    return " ".join(p.strip() for p in parts)


# ---------------------------------------------------------------- pedidos da tela


class SheetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=MAX_NAME_CHARS)
    kind: Literal["character", "setting", "prop"] = "character"
    style: str = Field(min_length=1, max_length=candidates.MAX_STYLE_CHARS)
    description: str = Field(min_length=1, max_length=2000)
    reference_base64: str = Field(
        min_length=1, description="Imagem de referência (PNG, JPEG ou WebP) em base64."
    )
    reference_note: str = Field(
        default="", max_length=300, description="De onde veio a referência (nome do arquivo)."
    )
    project_id: str | None = None
    views: list[str] | None = Field(
        default=None,
        description="Só estas vistas (a frente sempre entra; as outras dependem dela). Vazio: as 8 do plano.",
    )


class VariationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    candidate_id: str = Field(min_length=1)
    comment: str = Field(min_length=1, max_length=1000)


def _decode_reference(payload: str) -> bytes:
    if payload.startswith("data:"):
        payload = payload.split(",", 1)[-1]
    try:
        data = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise _fail("Referência: base64 inválido.") from exc
    if len(data) > MAX_IMAGE_BYTES:
        raise _fail(f"A referência passa de {MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
    return data


def _insert_sheet(
    db: Database, root: Path, *, name: str, kind: str, style: str, description: str, reference: bytes,
    reference_note: str, variation_of: str | None, project_id: str | None, actor: str, views: list[str] | None = None,
) -> dict[str, Any]:  # fmt: skip
    info = inspect_image(reference)
    known = [v for v, _t, _s in VIEWS]
    if views is not None and (not set(views) <= set(known) or "frente" not in views):
        raise _fail(f"Vistas devem incluir a frente e vir de: {', '.join(known)}.")
    chosen = [v for v in known if views is None or v in views]
    if project_id is not None:
        try:
            project_id = check_uuid(project_id)
        except ValueError as exc:
            raise _fail("project_id deve ser o id de um projeto.") from exc
    sheet_id = str(uuid.uuid4())
    folder = root / sheet_id
    folder.mkdir(parents=True, exist_ok=True)
    ref_name = f"referencia{info.extension}"
    (folder / ref_name).write_bytes(reference)
    now = utc_now()
    try:
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO gemini_web_sheets (id, name, kind, style, description, reference_file, reference_sha256, "
                "reference_note, variation_of, suggested_project_id, requested_by, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (sheet_id, name, kind, style, description, ref_name, hashlib.sha256(reference).hexdigest(),
                 reference_note or None, variation_of, project_id, actor, now),
            )  # fmt: skip
            for position, view in enumerate(chosen):
                conn.execute(
                    "INSERT INTO gemini_web_requests (id, sheet_id, position, view, prompt, uses_front) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (str(uuid.uuid4()), sheet_id, position, view, view_prompt(kind, style, description, view),
                     0 if view == "frente" else 1),
                )  # fmt: skip
            return _sheet_view(conn, _sheet_row(conn, sheet_id))
    except BaseException:
        for item in folder.iterdir():
            item.unlink()
        folder.rmdir()
        raise


def create_sheet(db: Database, root: Path, data: SheetCreate, actor: str) -> dict[str, Any]:
    return _insert_sheet(
        db, root, name=data.name, kind=data.kind, style=data.style, description=data.description,
        reference=_decode_reference(data.reference_base64), reference_note=data.reference_note, variation_of=None,
        project_id=data.project_id, actor=actor, views=data.views,
    )  # fmt: skip


def create_variation(
    db: Database, root: Path, candidates_root: Path, data: VariationCreate, actor: str
) -> dict:
    """Variação pela fila do Gemini: a frente do candidato é a referência; o candidato fica em “Variação pedida”."""
    with db.read() as conn:
        row = candidates._row(conn, data.candidate_id)
        candidates._undecided(row)
    views = json.loads(row["views_json"])
    front = next((v for v in views if v["view"] == "frente"), views[0])
    reference = safe_join(candidates_root / row["id"], front["file"]).read_bytes()
    description = f"{row['identity_spec']} Variação pedida: {data.comment}"[:2000]
    sheet = _insert_sheet(
        db, root, name=row["name"], kind=row["kind"], style=row["style"], description=description,
        reference=reference, reference_note=f"vista {front['label']} do candidato {row['external_id']}",
        variation_of=row["id"], project_id=row["suggested_project_id"], actor=actor,
    )  # fmt: skip
    with db.transaction() as conn:
        candidates._undecided(candidates._row(conn, row["id"]))
        conn.execute(
            "UPDATE library_candidates SET state = 'variation', decision_note = ? WHERE id = ?",
            (f"Variação pelo Gemini web: {data.comment}", row["id"]),
        )
    return sheet


def cancel_sheet(db: Database, sheet_id: str) -> dict[str, Any]:
    """Cancela o que ainda não saiu. Um pedido em envio termina (a extensão já está nele); o resultado é guardado."""
    with db.transaction() as conn:
        sheet = _sheet_row(conn, sheet_id)
        if sheet["state"] != "queued":
            raise _fail("Este lote já terminou.", "gemini_web_finished")
        conn.execute(
            "UPDATE gemini_web_requests SET state = 'cancelled' WHERE sheet_id = ? AND state = 'queued'",
            (sheet_id,),
        )
        conn.execute(
            "UPDATE gemini_web_sheets SET state = 'cancelled', finished_at = ?, message = 'cancelado na tela' WHERE id = ?",
            (utc_now(), sheet_id),
        )
        return _sheet_view(conn, _sheet_row(conn, sheet_id))


def _sheet_row(conn: sqlite3.Connection, sheet_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM gemini_web_sheets WHERE id = ?", (sheet_id,)).fetchone()
    if row is None:
        raise NotFound("Lote do Gemini não encontrado.", sheet_id=sheet_id)
    return row


def _sheet_view(conn: sqlite3.Connection, sheet: sqlite3.Row) -> dict[str, Any]:
    requests = conn.execute(
        "SELECT * FROM gemini_web_requests WHERE sheet_id = ? ORDER BY position", (sheet["id"],)
    )
    return {
        "id": sheet["id"], "name": sheet["name"], "kind": sheet["kind"], "style": sheet["style"],
        "description": sheet["description"], "state": sheet["state"], "variation_of": sheet["variation_of"],
        "candidate_id": sheet["candidate_id"], "created_at": sheet["created_at"], "finished_at": sheet["finished_at"],
        "message": sheet["message"], "requested_by": sheet["requested_by"],
        "requests": [
            {"id": r["id"], "view": r["view"], "label": candidates.view_label(r["view"]), "state": r["state"],
             "attempts": r["attempts"], "account": r["account"], "duration_ms": r["duration_ms"],
             "sha256": r["result_sha256"], "width": r["width"], "height": r["height"], "last_error": r["last_error"]}
            for r in requests
        ],
    }  # fmt: skip


def list_sheets(db: Database, limit: int = 20) -> list[dict[str, Any]]:
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM gemini_web_sheets ORDER BY created_at DESC, id LIMIT ?", (limit,)
        ).fetchall()
        return [_sheet_view(conn, r) for r in rows]


# ---------------------------------------------------------------- extensão


def _release_stale(conn: sqlite3.Connection, now: datetime) -> None:
    limit = (now - timedelta(minutes=STALE_MINUTES)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    for row in conn.execute(
        "SELECT * FROM gemini_web_requests WHERE state = 'sending' AND started_at < ?", (limit,)
    ):
        _requeue_or_fail(conn, row, f"a extensão não respondeu em {STALE_MINUTES} min")


def _requeue_or_fail(conn: sqlite3.Connection, row: sqlite3.Row, message: str) -> None:
    if row["attempts"] >= MAX_ATTEMPTS:
        conn.execute(
            "UPDATE gemini_web_requests SET state = 'failed', last_error = ?, finished_at = ? WHERE id = ?",
            (message, utc_now(), row["id"]),
        )
        conn.execute(
            "UPDATE gemini_web_requests SET state = 'cancelled' WHERE sheet_id = ? AND state = 'queued'",
            (row["sheet_id"],),
        )
        conn.execute(
            "UPDATE gemini_web_sheets SET state = 'failed', finished_at = ?, message = ? WHERE id = ?",
            (utc_now(), f"{candidates.view_label(row['view'])}: {MAX_ATTEMPTS} tentativas sem imagem ({message})",
             row["sheet_id"]),
        )  # fmt: skip
    else:
        conn.execute(
            "UPDATE gemini_web_requests SET state = 'queued', last_error = ?, link_id = NULL WHERE id = ?",
            (message, row["id"]),
        )


def _reference(root: Path, sheet: sqlite3.Row, front: sqlite3.Row | None) -> dict[str, str]:
    folder = root / sheet["id"]
    name = front["result_file"] if front is not None else sheet["reference_file"]
    data = safe_join(folder, name).read_bytes()
    mime = {".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp"}[Path(name).suffix]
    return {"name": name, "mime": mime, "sha256": hashlib.sha256(data).hexdigest(),
            "data_base64": base64.b64encode(data).decode()}  # fmt: skip


def next_task(db: Database, root: Path, link_id: str) -> dict[str, Any]:
    """Um pedido por vez: espera se outro está em envio ou se a pausa desde o último ainda não passou."""
    now = _now()
    with db.transaction() as conn:
        _release_stale(conn, now)
        busy = conn.execute("SELECT view FROM gemini_web_requests WHERE state = 'sending'").fetchone()
        if busy is not None:
            return {
                "action": "wait",
                "reason": f"outro pedido do Gemini em envio ({busy['view']})",
                "retry_after_s": 15,
            }
        last = conn.execute(
            "SELECT MAX(finished_at) AS at FROM gemini_web_requests WHERE finished_at IS NOT NULL"
        ).fetchone()["at"]
        if last is not None:
            remaining = PAUSE_SECONDS - (now - _parse_time(last)).total_seconds()
            if remaining > 0:
                return {
                    "action": "wait",
                    "reason": "pausa entre pedidos (ritmo humano)",
                    "retry_after_s": int(remaining) + 1,
                }
        row = conn.execute(
            "SELECT r.* FROM gemini_web_requests r JOIN gemini_web_sheets s ON s.id = r.sheet_id "
            "WHERE r.state = 'queued' AND s.state = 'queued' AND (r.uses_front = 0 OR EXISTS ("
            "  SELECT 1 FROM gemini_web_requests f WHERE f.sheet_id = r.sheet_id AND f.view = 'frente' AND f.state = 'done')) "
            "ORDER BY s.created_at, s.id, r.position LIMIT 1"
        ).fetchone()  # fmt: skip
        if row is None:
            return {
                "action": "wait",
                "reason": "nenhum pedido de imagem do Gemini na fila",
                "retry_after_s": 30,
            }
        sheet = _sheet_row(conn, row["sheet_id"])
        front = None
        if row["uses_front"]:
            front = conn.execute(
                "SELECT * FROM gemini_web_requests WHERE sheet_id = ? AND view = 'frente'", (row["sheet_id"],)
            ).fetchone()
        reference = _reference(root, sheet, front)
        conn.execute(
            "UPDATE gemini_web_requests SET state = 'sending', attempts = attempts + 1, link_id = ?, started_at = ?, "
            "account = NULL WHERE id = ?", (link_id, utc_now(), row["id"]),
        )  # fmt: skip
        return {
            "action": "send",
            "task": {"id": row["id"], "sheet_id": sheet["id"], "name": sheet["name"], "view": row["view"],
                     "label": candidates.view_label(row["view"]), "position": row["position"],
                     "attempt": row["attempts"] + 1, "prompt": row["prompt"], "references": [reference]},
        }  # fmt: skip


def _sending(conn: sqlite3.Connection, request_id: str, link_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM gemini_web_requests WHERE id = ?", (request_id,)).fetchone()
    if row is None:
        raise NotFound("Pedido do Gemini não encontrado.", request_id=request_id)
    if row["state"] != "sending" or row["link_id"] != link_id:
        raise _fail("Este pedido não está em envio por esta extensão.", "gemini_web_not_sending")
    return row


class Failure(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["limite", "erro"]
    message: str = Field(default="", max_length=500)
    account: int | None = Field(default=None, ge=0, le=9)
    duration_ms: int | None = Field(default=None, ge=0)


def report_failure(db: Database, link_id: str, request_id: str, data: Failure) -> dict[str, Any]:
    """Limite de uso: volta à fila sem gastar tentativa (a extensão troca de conta). Erro: conta como tentativa."""
    with db.transaction() as conn:
        row = _sending(conn, request_id, link_id)
        conn.execute(
            "UPDATE gemini_web_requests SET account = ?, duration_ms = ?, finished_at = ? WHERE id = ?",
            (data.account, data.duration_ms, utc_now(), request_id),
        )
        if data.kind == "limite":
            conn.execute(
                "UPDATE gemini_web_requests SET state = 'queued', attempts = attempts - 1, link_id = NULL, "
                "last_error = ? WHERE id = ?", (f"limite de uso na conta {data.account}: {data.message}"[:500], request_id),
            )  # fmt: skip
        else:
            _requeue_or_fail(conn, row, data.message or "erro sem mensagem")
        state = conn.execute("SELECT state FROM gemini_web_requests WHERE id = ?", (request_id,)).fetchone()[
            "state"
        ]
        return {"state": state}


def _header(request: Request, name: str) -> str:
    return unquote(request.headers.get(name, "")).strip()


def store_result(db: Database, root: Path, candidates_root: Path, link_id: str, request_id: str, body: bytes,
                 request: Request) -> dict[str, Any]:  # fmt: skip
    """Bytes da imagem baixada pela extensão. O estúdio lê tipo e dimensões dos bytes e confere o SHA-256 enviado."""
    if not body:
        raise _fail("Imagem vazia.")
    if len(body) > MAX_IMAGE_BYTES:
        raise _fail(f"A imagem passa de {MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
    digest = hashlib.sha256(body).hexdigest()
    claimed = _header(request, "x-sha256").lower()
    if claimed and claimed != digest:
        raise _fail("O SHA-256 enviado pela extensão não confere com os bytes recebidos.")
    info = inspect_image(body)
    account_text = _header(request, "x-conta")
    duration_text = _header(request, "x-duracao-ms")
    account = int(account_text) if account_text.isdigit() and int(account_text) <= 9 else None
    duration = int(duration_text) if duration_text.isdigit() else None
    with db.read() as conn:
        row = _sending(conn, request_id, link_id)
        duplicate = conn.execute(
            "SELECT view FROM gemini_web_requests WHERE sheet_id = ? AND result_sha256 = ?",
            (row["sheet_id"], digest),
        ).fetchone()
    if duplicate is not None:
        # A mesma imagem de outra vista (a página devolveu a anterior): não serve; conta como tentativa.
        report_failure(db, link_id, request_id, Failure(kind="erro", message=f"imagem igual à vista {duplicate['view']}",
                                                         account=account, duration_ms=duration))  # fmt: skip
        raise _fail(
            f"A imagem recebida é igual à da vista {duplicate['view']}; o pedido volta à fila.",
            "gemini_web_duplicate",
        )
    name = f"{row['position'] + 1:02d}-{row['view']}{info.extension}"
    (root / row["sheet_id"]).mkdir(parents=True, exist_ok=True)
    (root / row["sheet_id"] / name).write_bytes(body)
    with db.transaction() as conn:
        row = _sending(conn, request_id, link_id)
        conn.execute(
            "UPDATE gemini_web_requests SET state = 'done', account = ?, duration_ms = ?, finished_at = ?, "
            "result_file = ?, result_sha256 = ?, width = ?, height = ?, how = ?, mode_label = ?, last_error = NULL "
            "WHERE id = ?",
            (account, duration, utc_now(), name, digest, info.width, info.height, _header(request, "x-como")[:200] or None,
             _header(request, "x-modo")[:200] or None, request_id),
        )  # fmt: skip
        open_count = conn.execute(
            "SELECT COUNT(*) AS n FROM gemini_web_requests WHERE sheet_id = ? AND state != 'done'",
            (row["sheet_id"],),
        ).fetchone()["n"]
    candidate_id = _finish_sheet(db, root, candidates_root, row["sheet_id"]) if open_count == 0 else None
    return {
        "state": "done",
        "sha256": digest,
        "width": info.width,
        "height": info.height,
        "candidate_id": candidate_id,
    }


def _finish_sheet(db: Database, root: Path, candidates_root: Path, sheet_id: str) -> str:
    """Todas as vistas chegaram: monta o pacote G01 (origem gemini-web) e entra em Personagens novos."""
    with db.read() as conn:
        sheet = _sheet_row(conn, sheet_id)
        rows = conn.execute(
            "SELECT * FROM gemini_web_requests WHERE sheet_id = ? ORDER BY position", (sheet_id,)
        ).fetchall()
    folder = root / sheet_id
    files = {
        sheet["reference_file"]: base64.b64encode((folder / sheet["reference_file"]).read_bytes()).decode()
    }
    views, trail = [], []
    for r in rows:
        files[r["result_file"]] = base64.b64encode((folder / r["result_file"]).read_bytes()).decode()
        views.append(
            {
                "vista": r["view"],
                "arquivo": r["result_file"],
                "prompt": r["prompt"],
                "sha256": r["result_sha256"],
            }
        )
        trail.append({"vista": r["view"], "conta": r["account"], "tempo_ms": r["duration_ms"], "tentativas": r["attempts"],
                      "como": r["how"], "modo": r["mode_label"], "sha256": r["result_sha256"]})  # fmt: skip
    modes = sorted({r["mode_label"] for r in rows if r["mode_label"]})
    candidate = {
        "id": f"gemini-web-{sheet_id}", "origem": "gemini-web", "tipo": sheet["kind"], "estilo": sheet["style"],
        "nome": sheet["name"], "identidade": sheet["description"], "prompt": sheet["description"],
        "modelo": MODEL + (f" · {', '.join(modes)}" if modes else ""), "licenca": LICENSE,
        "referencia": {"arquivo": sheet["reference_file"], "sha256": sheet["reference_sha256"],
                       "descricao": sheet["reference_note"] or "referência enviada em Personagens novos"},
        "vistas": views, "gemini_web": {"lote": sheet_id, "pedidos": trail},
        "variacao_de": sheet["variation_of"], "projeto_id": sheet["suggested_project_id"],
    }  # fmt: skip
    package = {"schema": candidates.SCHEMA, "candidate": candidate, "files": files}
    try:
        result = candidates.submit(
            db, candidates_root, json.dumps(package).encode(), "Gemini web (extensão)", "agent"
        )[0]
    except InvalidOperation as exc:
        with db.transaction() as conn:
            conn.execute(
                "UPDATE gemini_web_sheets SET state = 'failed', finished_at = ?, message = ? WHERE id = ?",
                (utc_now(), f"o candidato não entrou: {exc}"[:500], sheet_id),
            )
        raise
    candidate_id = result["candidate"]["id"]
    with db.transaction() as conn:
        conn.execute(
            "UPDATE gemini_web_sheets SET state = 'done', finished_at = ?, candidate_id = ? WHERE id = ?",
            (utc_now(), candidate_id, sheet_id),
        )
    return candidate_id


# ---------------------------------------------------------------- rotas


def register_routes(app, settings, db: Database, linked) -> None:
    root = settings.data_dir / "gemini-web"
    candidates_root = settings.data_dir / "candidatos"

    def human() -> None:
        if settings.reviewer_kind != "human" or current_agent():
            raise InvalidOperation(
                "Pedir variação de candidato é só da pessoa.", code="candidate_human_required"
            )

    @app.get(SHEETS_PATH, tags=["biblioteca"], operation_id="gemini_web_sheets")
    def sheets() -> dict:
        return {"sheets": list_sheets(db), "pause_seconds": PAUSE_SECONDS}

    @app.post(SHEETS_PATH, tags=["biblioteca"], status_code=201, operation_id="gemini_web_sheet_create")
    def sheet_create(body: SheetCreate) -> dict:
        """Descrição + referência → 8 pedidos (frente primeiro). Não gasta crédito: o Gemini web é da conta pessoal."""
        return create_sheet(db, root, body, current_agent() or settings.reviewer_name)

    @app.post(
        SHEETS_PATH + "/{sheet_id}/cancelar", tags=["biblioteca"], operation_id="gemini_web_sheet_cancel"
    )
    def sheet_cancel(sheet_id: str) -> dict:
        return cancel_sheet(db, sheet_id)

    @app.post(VARIATION_PATH, tags=["biblioteca"], status_code=201, operation_id="gemini_web_variation")
    def variation(body: VariationCreate) -> dict:
        human()
        return create_variation(db, root, candidates_root, body, settings.reviewer_name)

    @app.post(BRIDGE_PREFIX + "/proxima", tags=["ponte da extensão"], operation_id="bridge_gemini_next")
    def bridge_next(request: Request) -> dict:
        return next_task(db, root, linked(request))

    @app.post(BRIDGE_PREFIX + "/pedidos/{request_id}/resultado", tags=["ponte da extensão"],
              operation_id="bridge_gemini_result")  # fmt: skip
    async def bridge_result(request_id: str, request: Request) -> dict:
        link = linked(request)
        return store_result(db, root, candidates_root, link, request_id, await request.body(), request)

    @app.post(BRIDGE_PREFIX + "/pedidos/{request_id}/falha", tags=["ponte da extensão"],
              operation_id="bridge_gemini_failure")  # fmt: skip
    def bridge_failure(request_id: str, body: Failure, request: Request) -> dict:
        return report_failure(db, linked(request), request_id, body)
