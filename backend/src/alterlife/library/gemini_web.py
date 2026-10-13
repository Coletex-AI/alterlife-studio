"""Fila de imagens Gemini web: uma conversa por personagem, vistas e ajustes por continuação.

Referência externa define só o estilo da frente. As demais vistas mantêm a identidade na conversa;
a frente só é reanexada quando o contexto precisa ser recuperado. Recusa exige revisão humana do
prompt, nunca repetição automática. Nada aqui fala com o Google ou aprova candidatos.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import sqlite3
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from urllib.parse import unquote

from fastapi import Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from ..domain.errors import InvalidOperation, NotFound
from ..domain.library import MAX_NAME_CHARS
from ..production import bridge
from ..request_agent import current_agent
from ..storage.database import Database, utc_now
from ..storage.media import check_uuid, safe_join
from . import candidates, prevoo, vistas
from .images import inspect_image

SHEETS_PATH = "/api/gemini-web/fichas"
VARIATION_PATH = "/api/gemini-web/variacoes"
REDO_VIEW_PATH = "/api/gemini-web/refazer-vista"
BRIDGE_PREFIX = "/api/ponte/gemini"
MAX_IMAGE_BYTES = candidates.MAX_IMAGE_BYTES
# Referência em base64 dentro do JSON da tela: 4/3 do arquivo e folga para os textos.
MAX_SHEET_BODY_BYTES = MAX_IMAGE_BYTES * 4 // 3 + 256 * 1024
MAX_ATTEMPTS = 3
# Ritmo humano: entre o fim de um pedido e o envio do próximo (qualquer lote), pelo menos este intervalo.
PAUSE_SECONDS = 40
# Pedido que a extensão pegou e não respondeu: volta à fila (conta como tentativa).
STALE_MINUTES = 12
OWNER_GONE_MINUTES = 3  # sem batimento por este tempo, o navegador dono da ficha é dado como fechado
MAX_CONVERSATION_IMAGES = 12
MODEL = "Gemini web (gemini.google.com)"
LICENSE = "Termos de uso do Google Gemini; gerado na conta pessoal de Coletex pelo navegador"
KIND_WORDS = {"character": "personagem", "setting": "cenário", "prop": "objeto"}

FRAME = "Fundo branco liso, luz de estúdio suave, sem texto nem marca d'água. {formato}"
FRONT_REF = (
    "A imagem anexada mostra só o ESTILO visual desejado (tipo de render 3D, materiais, luz); "
    "o {kind} é outro."
)
# Recuperação com a frente anexada: ela só segura a identidade. "Mantenha idêntico" + imagem anexada fazia o Gemini
# repetir a pose (3/4 igual à frente, 12/10); por isso a âncora diz que a pose pedida é outra.
SAME_AS_FRONT = (
    "A imagem anexada é a frente deste {kind}, só para manter a identidade; a pose e o ângulo pedidos a seguir são "
    "outros."
)
# (vista, descrição, proporção no botão “Proporção” do Gemini). A proporção vale pelo BOTÃO; escrever no texto não
# muda o formato (teste de Coletex, 12/10).
VIEWS: tuple[tuple[str, str, str], ...] = (
    ("frente", "corpo inteiro, de frente, pose neutra", "9:16"),
    # Padrão das vistas de corpo (X02 c2): uma folha 16:9 com 4 vistas, recortada pelo Estúdio. Testada por Coletex
    # em 12/10: 3/4, perfil e costas de verdade, mesma identidade e escala.
    ("folha", "folha de personagem com 4 vistas: frente, três-quartos, perfil e costas", "16:9"),
    # Vistas avulsas: só se a folha falhar (pedido explícito em ``views``).
    ("tres-quartos", "corpo inteiro, girado 45 graus (vista 3/4)", "9:16"),
    ("perfil", "corpo inteiro, de lado (perfil, 90 graus)", "9:16"),
    ("costas", "corpo inteiro, de costas", "9:16"),
    ("close", "busto e rosto, de frente", "1:1"),
    ("expressao-alegria", "busto, expressão de alegria", "1:1"),
    ("expressao-raiva", "busto, expressão de raiva", "1:1"),
    ("expressao-susto", "busto, expressão de susto", "1:1"),
)
DEFAULT_VIEWS = ("frente", "folha", "close", "expressao-alegria", "expressao-raiva", "expressao-susto")
BODY_VIEWS = ("tres-quartos", "perfil", "costas")
# Texto das vistas seguintes, na mesma conversa: o ÂNGULO primeiro, com o que muda no corpo; nada de "exatamente"
# nem de repetir a descrição inteira (ela já está na conversa).
FOLLOW_UP = {
    "folha": (
        "Agora faça uma folha de personagem deste mesmo {word}: 4 vistas lado a lado, na mesma escala, separadas por "
        "espaço branco — frente, três-quartos (rosto e corpo virados para a direita da imagem), perfil completo (só um "
        "olho visível) e costas (sem rosto). Corpo inteiro em todas, fundo branco liso, mesma roupa, cores e acessórios."
    ),
    "tres-quartos": (
        "Agora mostre este mesmo {word} girado 45° para a esquerda: vemos mais o lado direito do rosto e do corpo, o "
        "ombro esquerdo fica atrás e os pés apontam na diagonal. A pose tem de ser diferente da imagem anterior. "
        "Corpo inteiro, mesmo rosto, roupa, cores e acessórios, fundo branco liso."
    ),
    "perfil": (
        "Agora mostre este mesmo {word} de lado, em perfil completo (90°): só um olho visível, nariz e queixo em "
        "silhueta. A pose tem de ser diferente da imagem anterior. Corpo inteiro, mesmo rosto, roupa, cores e "
        "acessórios, fundo branco liso."
    ),
    "costas": (
        "Agora mostre este mesmo {word} de costas: o rosto não aparece; vemos o cabelo e as costas da roupa. Corpo "
        "inteiro, mesma roupa, cores e acessórios, fundo branco liso."
    ),
    "close": (
        "Agora um close deste mesmo {word}: busto e rosto, de frente. Mesmo rosto, cabelo, cores e acessórios, fundo "
        "branco liso."
    ),
}
EXPRESSION_FOLLOW_UP = (
    "Agora um close deste mesmo {word} com expressão de {expressao}: boca, olhos e sobrancelhas mudam claramente. "
    "Mesmo rosto, cabelo, cores e acessórios, fundo branco liso."
)
# Segunda chance de uma vista avulsa que saiu igual à frente (no máximo 1): ângulo ainda mais forte.
STRONGER_ANGLE = "A imagem anterior saiu quase igual à frente; gire o corpo muito mais, sem repetir aquela pose."
STRONGER_IDENTITY = (
    "A vista anterior mudou a identidade. Use a frente anexada como referência do MESMO personagem: "
    "preserve formato do rosto, pele e sua textura, olhos, sobrancelhas, nariz, bigode, cabelo, "
    "cores, proporções, roupa e acessórios; mude somente a vista ou expressão pedida."
)
ASPECT_WORDS = {"9:16": "vertical 9:16", "1:1": "quadrado 1:1", "16:9": "horizontal 16:9"}
# Seletor de modelo do Gemini logado (telas de Coletex, 11/10/2026) e nível de detalhe. Padrão da ficha: 3.8 Flash Máx.
LEVELS = {"min": "Mín.", "medio": "Médio", "max": "Máx."}
DEFAULT_MODEL = "3.8 Flash"
# A folha é a imagem que mais importa (vira 3/4, perfil e costas). Coletex comparou em 12/10: o “Refazer com o Pro”
# deu 3/4 com pose própria, perfil limpo e costas com detalhe. O Pro não gera do zero no Gemini web; só refaz um
# resultado. Por isso a folha sai no modelo pedido e a extensão faz ⋯ → “Refazer com o Pro” (com a proporção
# conferida no botão); se a opção faltar, fica o resultado original, com o motivo na trilha.
REDO_WITH_PRO = ("folha",)
DEFAULT_LEVEL = "max"
GeminiModel = Literal["3.8 Flash", "3.1 Pro", "3.5 Flash Lite"]
GeminiLevel = Literal["min", "medio", "max"]


def _fail(message: str, code: str = "gemini_web_invalid") -> InvalidOperation:
    return InvalidOperation(message, code=code)


def _now() -> datetime:
    return datetime.now(UTC)


def _parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def visual_style(style: str) -> str:
    """Retira notas de produção, preservando qualificadores visuais como '(vinil fosco)'."""
    return prevoo.limpar_estilo(style)


def view_prompt(kind: str, style: str, description: str, view: str, *, has_reference: bool = False) -> str:
    text, aspect = next((t, a) for v, t, a in VIEWS if v == view)
    word = KIND_WORDS[kind]
    if view == "frente":
        parts = [
            f"Crie um {word} novo com a sua ferramenta de geração de imagens.",
            f"Estilo visual: {visual_style(style)}.",
            f"Descrição: {description.rstrip('.')}. Vista: {text}.",
            FRAME.format(formato=f"Formato {ASPECT_WORDS[aspect]}."),
        ]
        if has_reference:
            parts.append(FRONT_REF.format(kind=word))
        return " ".join(parts)
    if view.startswith("expressao-"):
        return EXPRESSION_FOLLOW_UP.format(word=word, expressao=view.removeprefix("expressao-").replace("-", " "))
    return FOLLOW_UP[view].format(word=word)


def _reference_role(view: str, has_reference: bool) -> prevoo.Referencia:
    if view == "frente":
        return "estilo" if has_reference else "nenhuma"
    return "mesmo-personagem"


# ---------------------------------------------------------------- pedidos da tela


class PromptPreview(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["character", "setting", "prop"] = "character"
    style: str = Field(min_length=1, max_length=candidates.MAX_STYLE_CHARS)
    description: str = Field(min_length=1, max_length=2000)
    has_reference: bool = False


class SheetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=MAX_NAME_CHARS)
    kind: Literal["character", "setting", "prop"] = "character"
    style: str = Field(min_length=1, max_length=candidates.MAX_STYLE_CHARS)
    description: str = Field(min_length=1, max_length=2000)
    reference_base64: str | None = Field(
        default=None, description="Referência externa de estilo opcional (PNG, JPEG ou WebP) em base64."
    )
    reference_note: str = Field(
        default="", max_length=300, description="De onde veio a referência (nome do arquivo)."
    )
    project_id: str | None = None
    views: list[str] | None = Field(
        default=None,
        description="Só estas vistas (a frente sempre entra; as outras dependem dela). Vazio: as 8 do plano.",
    )
    model: GeminiModel = Field(default=DEFAULT_MODEL, description="Modelo no seletor do Gemini.")
    level: GeminiLevel = Field(default=DEFAULT_LEVEL, description="Nível de detalhe: min, medio ou max.")


class VariationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    candidate_id: str = Field(min_length=1)
    comment: str = Field(min_length=1, max_length=1000)


class ViewRedo(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    candidate_id: str = Field(min_length=1)
    view: str = Field(min_length=1)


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
    db: Database, root: Path, *, name: str, kind: str, style: str, description: str, reference: bytes | None,
    reference_note: str, variation_of: str | None, project_id: str | None, actor: str, views: list[str] | None = None,
    model: str = DEFAULT_MODEL, level: str = DEFAULT_LEVEL, conversation: sqlite3.Row | None = None,
    adjustment: str | None = None, redo_view: str | None = None,
) -> dict[str, Any]:  # fmt: skip
    info = inspect_image(reference) if reference is not None else None
    style = visual_style(style)
    if not style:
        raise _fail("Informe uma descrição visual de estilo, sem notas internas.")
    known = [v for v, _t, _a in VIEWS]
    if views is not None and (not set(views) <= set(known) or ("frente" not in views and not redo_view)):
        raise _fail(f"Vistas devem incluir a frente e vir de: {', '.join(known)}.")
    wanted = DEFAULT_VIEWS if views is None else views
    chosen = [(v, a) for v, _t, a in VIEWS if v in wanted]
    prompts = []
    for view, aspect in chosen:
        text = (f"Edite a imagem deste {KIND_WORDS[kind]}: {adjustment}. Mantenha o restante igual, com o mesmo fundo "
                "e luz." if adjustment else
                view_prompt(kind, style, description, view, has_reference=reference is not None))  # fmt: skip
        # Pré-voo na origem: nada entra na fila com nota interna, contradição ou proporção divergente.
        prompts.append(prevoo.validar(
            text, referencia="mesmo-personagem" if adjustment else _reference_role(view, reference is not None),
            proporcao=aspect, vista=view,
        ))  # fmt: skip
    if project_id is not None:
        try:
            project_id = check_uuid(project_id)
        except ValueError as exc:
            raise _fail("project_id deve ser o id de um projeto.") from exc
    sheet_id = str(uuid.uuid4())
    folder = root / sheet_id
    folder.mkdir(parents=True, exist_ok=True)
    ref_name = f"referencia{info.extension}" if info else ""
    if reference is not None:
        (folder / ref_name).write_bytes(reference)
    now = utc_now()
    try:
        with db.transaction() as conn:
            if redo_view and conversation is not None and conn.execute(
                "SELECT 1 FROM gemini_web_sheets WHERE conversation_key = ? AND state = 'queued'",
                (conversation["conversation_key"],),
            ).fetchone():
                raise _fail("Esta conversa já tem um pedido em andamento; aguarde ou cancele.")
            conn.execute(
                "INSERT INTO gemini_web_sheets (id, name, kind, style, description, reference_file, reference_sha256, "
                "reference_note, variation_of, suggested_project_id, requested_by, created_at, "
                "conversation_key, conversation_url, conversation_images, redo_view) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (sheet_id, name, kind, style, description, ref_name,
                 hashlib.sha256(reference).hexdigest() if reference is not None else "",
                 reference_note or None, variation_of, project_id, actor, now,
                 conversation["conversation_key"] if conversation else sheet_id,
                 conversation["conversation_url"] if conversation else None,
                 conversation["conversation_images"] if conversation else 0, redo_view),
            )  # fmt: skip
            for position, ((view, aspect), prompt) in enumerate(zip(chosen, prompts, strict=True)):
                conn.execute(
                    "INSERT INTO gemini_web_requests (id, sheet_id, position, view, prompt, uses_front, model, level, "
                    "aspect) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (str(uuid.uuid4()), sheet_id, position, view, prompt,
                     0 if view == "frente" or redo_view else 1, model, level, aspect),
                )  # fmt: skip
            if redo_view:
                conn.execute("UPDATE gemini_web_requests SET recover_identity = 1 WHERE sheet_id = ?", (sheet_id,))
            return _sheet_view(conn, _sheet_row(conn, sheet_id))
    except BaseException:
        for item in folder.iterdir():
            item.unlink()
        folder.rmdir()
        raise


def create_sheet(db: Database, root: Path, data: SheetCreate, actor: str) -> dict[str, Any]:
    return _insert_sheet(
        db, root, name=data.name, kind=data.kind, style=data.style, description=data.description,
        reference=_decode_reference(data.reference_base64) if data.reference_base64 else None,
        reference_note=data.reference_note, variation_of=None,
        project_id=data.project_id, actor=actor, views=data.views, model=data.model, level=data.level,
    )  # fmt: skip


def create_variation(
    db: Database, root: Path, candidates_root: Path, data: VariationCreate, actor: str
) -> dict:
    """Um ajuste na conversa do candidato; o resultado editado vira candidato novo ligado ao original."""
    with db.read() as conn:
        row = candidates._row(conn, data.candidate_id)
        candidates._undecided(row)
        conversation = conn.execute(
            "SELECT * FROM gemini_web_sheets WHERE candidate_id = ? OR variation_of = ? "
            "ORDER BY created_at DESC LIMIT 1", (row["id"], row["id"]),
        ).fetchone()
    views = json.loads(row["views_json"])
    front = next((v for v in views if v["view"] == "frente"), views[0])
    reference = safe_join(candidates_root / row["id"], front["file"]).read_bytes()
    description = row["identity_spec"]
    sheet = _insert_sheet(
        db, root, name=row["name"], kind=row["kind"], style=row["style"], description=description,
        reference=reference, reference_note=f"vista {front['label']} do candidato {row['external_id']}",
        variation_of=row["id"], project_id=row["suggested_project_id"], actor=actor, views=["frente"],
        conversation=conversation, adjustment=data.comment,
    )  # fmt: skip
    with db.transaction() as conn:
        candidates._undecided(candidates._row(conn, row["id"]))
        conn.execute(
            "UPDATE library_candidates SET state = 'variation', decision_note = ? WHERE id = ?",
            (f"Variação pelo Gemini web: {data.comment}", row["id"]),
        )
    return sheet


def redo_candidate_view(db: Database, root: Path, candidates_root: Path, data: ViewRedo, actor: str) -> dict:
    """Uma vista nova na conversa original; nenhuma frente nova nem alteração do candidato existente."""
    with db.read() as conn:
        row = candidates._row(conn, data.candidate_id)
        if row["origin"] != "gemini-web" or row["kind"] != "character":
            raise _fail("Refazer vista exige uma ficha de personagem Gemini web.")
        if row["state"] in ("rejected", "withdrawn"):
            raise _fail("Esta ficha foi recusada ou retirada.")
        views = json.loads(row["views_json"])
        if data.view in ("frente", "folha") or not any(v["view"] == data.view for v in views):
            raise _fail("Escolha uma vista existente, exceto frente e folha.")
        if data.view not in {v for v, _, _ in VIEWS}:
            raise _fail("Esta vista não tem um prompt de refação.")
        front = next((v for v in views if v["view"] == "frente"), None)
        conversation = conn.execute(
            "SELECT * FROM gemini_web_sheets WHERE candidate_id = ?", (row["id"],)
        ).fetchone()
        if front is None or conversation is None or not conversation["conversation_url"]:
            raise _fail("A ficha precisa da frente e da conversa original guardadas.")
    reference = safe_join(candidates_root / row["id"], front["file"]).read_bytes()
    return _insert_sheet(
        db, root, name=row["name"], kind=row["kind"], style=row["style"], description=row["identity_spec"],
        reference=reference, reference_note="Frente da ficha original; refação de uma vista",
        variation_of=row["id"], project_id=row["suggested_project_id"], actor=actor, views=[data.view],
        conversation=conversation, redo_view=data.view,
    )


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
        "conversation_url": sheet["conversation_url"], "conversation_images": sheet["conversation_images"],
        "requests": [
            {"id": r["id"], "view": r["view"], "label": candidates.view_label(r["view"]),
             "state": "refused" if r["policy_refusal"] else "review" if r["needs_review"] else r["state"],
             "prompt": r["prompt"], "pose_similarity": r["pose_similarity"],
             "identity_scores": json.loads(r["identity_scores_json"]),
             "refusal_text": r["refusal_text"], "prompt_history": json.loads(r["prompt_history_json"]),
             "conversation_url": r["conversation_url"],
             "attempts": r["attempts"], "account": r["account"], "duration_ms": r["duration_ms"],
             "sha256": r["result_sha256"], "width": r["width"], "height": r["height"], "last_error": r["last_error"],
             "model": r["model"], "level": r["level"], "aspect": r["aspect"],
             "seen": {"model": r["mode_label"], "level": r["level_seen"], "aspect": r["aspect_seen"]},
             "image_url": f"{SHEETS_PATH}/{sheet['id']}/imagens/{r['id']}" if r["result_file"] else None,
             "steps": json.loads(r["steps_json"])}
            for r in requests
        ],
    }  # fmt: skip


def list_sheets(db: Database, limit: int = 20) -> list[dict[str, Any]]:
    with db.read() as conn:
        rows = conn.execute(
            # T67: ficha arquivada pela pessoa sai da lista (o limite conta só as visíveis).
            "SELECT * FROM gemini_web_sheets s WHERE NOT EXISTS (SELECT 1 FROM archived_items a WHERE "
            "a.kind = 'ficha_gemini' AND a.item_id = s.id AND a.state = 'archived') "
            "ORDER BY created_at DESC, id LIMIT ?",
            (limit,),
        ).fetchall()
        return [_sheet_view(conn, r) for r in rows]


def get_sheet(db: Database, sheet_id: str) -> dict[str, Any]:
    with db.read() as conn:
        return _sheet_view(conn, _sheet_row(conn, sheet_id))


def result_image(db: Database, root: Path, sheet_id: str, request_id: str) -> Path:
    with db.read() as conn:
        row = conn.execute(
            "SELECT result_file FROM gemini_web_requests WHERE id = ? AND sheet_id = ?", (request_id, sheet_id)
        ).fetchone()
    if row is None or not row["result_file"]:
        raise NotFound("Imagem do Gemini ainda não chegou.", request_id=request_id)
    return safe_join(root / sheet_id, row["result_file"])


# ---------------------------------------------------------------- extensão


def _release_stale(conn: sqlite3.Connection, now: datetime) -> None:
    limit = (now - timedelta(minutes=STALE_MINUTES)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    for row in conn.execute(
        "SELECT * FROM gemini_web_requests WHERE state = 'sending' AND started_at < ?", (limit,)
    ):
        _requeue_or_fail(conn, row, f"a extensão não respondeu em {STALE_MINUTES} min")


def _requeue_or_fail(conn: sqlite3.Connection, row: sqlite3.Row, message: str) -> None:
    sheet = _sheet_row(conn, row["sheet_id"])
    conn.execute(
        "UPDATE gemini_web_sheets SET conversation_url = NULL, conversation_images = 0 WHERE conversation_key = ?",
        (sheet["conversation_key"],),
    )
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


def _reference(root: Path, sheet: sqlite3.Row, front: sqlite3.Row | None) -> list[dict[str, str]]:
    name = front["result_file"] if front is not None else sheet["reference_file"]
    if not name:
        return []
    data = safe_join(root / sheet["id"], name).read_bytes()
    mime = {".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp"}[Path(name).suffix]
    return [{"name": name, "mime": mime, "sha256": hashlib.sha256(data).hexdigest(),
             "data_base64": base64.b64encode(data).decode()}]


def _task_content(conn: sqlite3.Connection, root: Path, sheet: sqlite3.Row, row: sqlite3.Row,
                  recover: bool = False) -> dict[str, Any]:
    url = sheet["conversation_url"] if (
        sheet["conversation_images"] < MAX_CONVERSATION_IMAGES or row["identity_retry"] or sheet["redo_view"]
    ) else None
    identity_ref = bool(row["uses_front"] or sheet["variation_of"])
    recover = identity_ref and (recover or bool(row["recover_identity"]) or not url)
    if sheet["variation_of"] and url:
        last = conn.execute(
            "SELECT r.result_sha256 FROM gemini_web_requests r JOIN gemini_web_sheets s ON s.id = r.sheet_id "
            "WHERE s.conversation_key = ? AND r.state = 'done' ORDER BY r.finished_at DESC, r.position DESC LIMIT 1",
            (sheet["conversation_key"],),
        ).fetchone()
        # O último resultado pode ser a expressão de susto ou uma edição de outro candidato.
        # Anexar a frente escolhida identifica qual imagem editar, sem abandonar a conversa.
        recover = recover or last is None or last["result_sha256"] != sheet["reference_sha256"]
    front = None
    if row["uses_front"]:
        front = conn.execute(
            "SELECT * FROM gemini_web_requests WHERE sheet_id = ? AND view = 'frente'", (sheet["id"],)
        ).fetchone()
    references = _reference(root, sheet, front) if recover or not identity_ref else []
    anchor = SAME_AS_FRONT.format(kind=KIND_WORDS[sheet["kind"]])
    prompt = row["prompt"]
    if recover and anchor not in prompt:
        prompt = f"{anchor} {prompt}"
    prevoo.validar(prompt, referencia="mesmo-personagem" if references and identity_ref else
                   _reference_role(row["view"], bool(references)), proporcao=row["aspect"], vista=row["view"])  # fmt: skip
    return {"prompt": prompt, "references": references, "conversation_url": url}


def next_task(db: Database, root: Path, link_id: str) -> dict[str, Any]:
    """Um pedido por vez: espera se outro está em envio ou se a pausa desde o último ainda não passou. Só entrega ao
    vínculo marcado para o Gemini (ou para os dois); a fila do Flow anda à parte, em outro navegador se quiser."""
    now = _now()
    with db.transaction() as conn:
        refusal = bridge.role_refusal(conn, link_id, "gemini")
        if refusal is not None:
            return {"action": "wait", "reason": refusal, "retry_after_s": 30}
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
        # Uma ficha fica no navegador que a começou (Coletex, 12/10: Edge e Chrome escutando, as vistas do Maracujá
        # pularam de navegador e cada uma abriu conversa nova, perdendo a do personagem). Dono = o navegador da última
        # imagem pronta da conversa (ficha e refações de vista); outro assume se ele sumiu ou deixou de atender Gemini.
        # Uma transferência fica válida.
        gone = (now - timedelta(minutes=OWNER_GONE_MINUTES)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        row = conn.execute(
            "SELECT r.* FROM gemini_web_requests r JOIN gemini_web_sheets s ON s.id = r.sheet_id "
            "WHERE r.state = 'queued' AND s.state = 'queued' AND (r.uses_front = 0 OR EXISTS ("
            "  SELECT 1 FROM gemini_web_requests f WHERE f.sheet_id = r.sheet_id AND f.view = 'frente' AND f.state = 'done')) "
            "AND NOT EXISTS ("
            "  SELECT 1 FROM bridge_links b WHERE b.id = (SELECT d.link_id FROM gemini_web_requests d "
            "    JOIN gemini_web_sheets ds ON ds.id = d.sheet_id "
            "    WHERE ds.conversation_key = s.conversation_key AND d.state = 'done' AND d.link_id IS NOT NULL "
            "    ORDER BY d.finished_at DESC, d.position DESC LIMIT 1) "
            "  AND b.id != ? AND b.role IN ('gemini', 'both') AND b.revoked_at IS NULL AND b.last_seen_at >= ?) "
            "ORDER BY s.created_at, s.id, r.position LIMIT 1",
            (link_id, gone),
        ).fetchone()  # fmt: skip
        if row is None:
            return {
                "action": "wait",
                "reason": "nenhum pedido de imagem do Gemini na fila para este navegador",
                "retry_after_s": 30,
            }
        sheet = _sheet_row(conn, row["sheet_id"])
        content = _task_content(conn, root, sheet, row)
        if content["prompt"] != row["prompt"]:
            conn.execute("UPDATE gemini_web_requests SET prompt = ? WHERE id = ?", (content["prompt"], row["id"]))
        conn.execute(
            "UPDATE gemini_web_requests SET state = 'sending', attempts = attempts + 1, link_id = ?, started_at = ?, "
            "account = NULL WHERE id = ?", (link_id, utc_now(), row["id"]),
        )  # fmt: skip
        return {
            "action": "send",
            "task": {"id": row["id"], "sheet_id": sheet["id"], "name": sheet["name"], "view": row["view"],
                     "label": candidates.view_label(row["view"]), "position": row["position"],
                     "attempt": row["attempts"] + 1, **content,
                     "model": row["model"], "level": row["level"], "level_label": LEVELS[row["level"]],
                     "aspect": row["aspect"], "redo_pro": row["view"] in REDO_WITH_PRO},
        }  # fmt: skip


def _sending(conn: sqlite3.Connection, request_id: str, link_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM gemini_web_requests WHERE id = ?", (request_id,)).fetchone()
    if row is None:
        raise NotFound("Pedido do Gemini não encontrado.", request_id=request_id)
    if row["state"] != "sending" or row["link_id"] != link_id:
        raise _fail("Este pedido não está em envio por esta extensão.", "gemini_web_not_sending")
    return row


class Preparation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recover_identity: bool = False


def prepare_task(db: Database, root: Path, link_id: str, request_id: str, data: Preparation) -> dict[str, Any]:
    """Persiste o texto efetivo antes de enviar, inclusive recuperação após falha ao abrir a conversa."""
    with db.transaction() as conn:
        row = _sending(conn, request_id, link_id)
        sheet = _sheet_row(conn, row["sheet_id"])
        content = _task_content(conn, root, sheet, row, data.recover_identity)
        conn.execute("UPDATE gemini_web_requests SET prompt = ? WHERE id = ?", (content["prompt"], request_id))
        return content


class PromptRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    prompt: str = Field(min_length=1, max_length=6000)
    recover_identity: bool = False


def revise_prompt(db: Database, request_id: str, data: PromptRevision) -> dict[str, Any]:
    with db.transaction() as conn:
        row = conn.execute("SELECT * FROM gemini_web_requests WHERE id = ?", (request_id,)).fetchone()
        if row is None:
            raise NotFound("Pedido do Gemini não encontrado.", request_id=request_id)
        if row["state"] != "queued" and not row["policy_refusal"] and not row["needs_review"]:
            raise _fail("Só pedidos na fila, recusados ou parados para conferência podem ser revisados.")
        prevoo.validar(data.prompt, referencia=_reference_role(row["view"], True), proporcao=row["aspect"],
                       vista=row["view"])
        history = json.loads(row["prompt_history_json"])
        refused = [h["prompt"] for h in history if h.get("refusal_text")]
        if row["policy_refusal"]:
            refused.append(row["prompt"])
        if " ".join(data.prompt.split()) in {" ".join(p.split()) for p in refused}:
            raise _fail("Este texto já foi recusado. Revise o prompt antes de reenviar.")
        history.append({"prompt": row["prompt"], "refusal_text": row["refusal_text"], "at": utc_now()})
        conn.execute(
            "UPDATE gemini_web_requests SET prompt = ?, prompt_history_json = ?, recover_identity = ?, identity_retry = 0, "
            "state = 'queued', policy_refusal = 0, needs_review = 0, attempts = 0, link_id = NULL, finished_at = NULL, "
            "last_error = NULL WHERE id = ?",
            (data.prompt, json.dumps(history, ensure_ascii=False), int(data.recover_identity), request_id),
        )
        conn.execute(
            "UPDATE gemini_web_requests SET state = 'queued' WHERE sheet_id = ? AND state = 'cancelled'",
            (row["sheet_id"],),
        )
        conn.execute(
            "UPDATE gemini_web_sheets SET state = 'queued', finished_at = NULL, message = NULL WHERE id = ?",
            (row["sheet_id"],),
        )
        return _sheet_view(conn, _sheet_row(conn, row["sheet_id"]))


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    t: datetime
    passo: str = Field(min_length=1, max_length=200)
    ok: bool = True
    detalhe: str | None = Field(default=None, max_length=300)
    account: int | None = Field(default=None, ge=0, le=9)


def record_step(db: Database, link_id: str, request_id: str, data: Step) -> None:
    with db.transaction() as conn:
        row = _sending(conn, request_id, link_id)
        steps = json.loads(row["steps_json"])
        steps.append({**data.model_dump(mode="json"), "attempt": row["attempts"]})
        conn.execute(
            "UPDATE gemini_web_requests SET steps_json = ?, account = COALESCE(?, account) WHERE id = ?",
            (json.dumps(steps, ensure_ascii=False), data.account, request_id),
        )
        conn.execute("UPDATE bridge_links SET last_seen_at = ? WHERE id = ?", (utc_now(), link_id))


class Failure(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["limite", "erro", "recusa", "download"]
    message: str = Field(default="", max_length=20000)
    account: int | None = Field(default=None, ge=0, le=9)
    conversation_url: str | None = None
    duration_ms: int | None = Field(default=None, ge=0)


def report_failure(db: Database, link_id: str, request_id: str, data: Failure) -> dict[str, Any]:
    """Limite de uso: volta à fila sem gastar tentativa (a extensão troca de conta). Erro: conta como tentativa."""
    with db.transaction() as conn:
        row = _sending(conn, request_id, link_id)
        url = conversation_url(data.conversation_url) if data.conversation_url else None
        if url:
            sheet = _sheet_row(conn, row["sheet_id"])
            conn.execute("UPDATE gemini_web_requests SET conversation_url = ? WHERE id = ?", (url, request_id))
            conn.execute(
                "UPDATE gemini_web_sheets SET conversation_url = ? WHERE conversation_key = ?",
                (url, sheet["conversation_key"]),
            )
        conn.execute(
            "UPDATE gemini_web_requests SET account = ?, duration_ms = ?, finished_at = ? WHERE id = ?",
            (data.account, data.duration_ms, utc_now(), request_id),
        )
        if data.kind == "limite":
            conn.execute(
                "UPDATE gemini_web_requests SET state = 'queued', attempts = attempts - 1, link_id = NULL, "
                "last_error = ? WHERE id = ?", (f"limite de uso na conta {data.account}: {data.message}"[:500], request_id),
            )  # fmt: skip
        elif data.kind == "download":
            _park(conn, row, "imagem gerada, mas não baixada; ela está na conversa (nada foi gerado de novo): "
                  + data.message)
        elif data.kind == "recusa":
            conn.execute(
                "UPDATE gemini_web_requests SET state = 'failed', policy_refusal = 1, refusal_text = ?, "
                "last_error = 'recusado: revisar o texto' WHERE id = ?", (data.message, request_id),
            )
            conn.execute(
                "UPDATE gemini_web_requests SET state = 'cancelled' WHERE sheet_id = ? AND state = 'queued'",
                (row["sheet_id"],),
            )
            conn.execute(
                "UPDATE gemini_web_sheets SET state = 'failed', finished_at = ?, "
                "message = 'recusado: revisar o texto' WHERE id = ?", (utc_now(), row["sheet_id"]),
            )
        else:
            _requeue_or_fail(conn, row, data.message or "erro sem mensagem")
        if data.kind == "limite":
            sheet = _sheet_row(conn, row["sheet_id"])
            conn.execute(
                "UPDATE gemini_web_sheets SET conversation_url = NULL, conversation_images = 0 "
                "WHERE conversation_key = ?", (sheet["conversation_key"],),
            )
        state = conn.execute("SELECT state FROM gemini_web_requests WHERE id = ?", (request_id,)).fetchone()["state"]
        return {"state": "refused" if data.kind == "recusa" else "review" if data.kind == "download" else state}


def _park(conn: sqlite3.Connection, row: sqlite3.Row, message: str, result_file: str | None = None,
          similarity: float | None = None) -> None:
    """Para o pedido para Coletex conferir, com a imagem recebida (se houver) visível. Não volta à fila sozinho."""
    conn.execute(
        "UPDATE gemini_web_requests SET state = 'failed', needs_review = 1, last_error = ?, finished_at = ?, "
        "result_file = COALESCE(?, result_file), pose_similarity = COALESCE(?, pose_similarity) WHERE id = ?",
        (message[:1000], utc_now(), result_file, similarity, row["id"]),
    )
    conn.execute(
        "UPDATE gemini_web_requests SET state = 'cancelled' WHERE sheet_id = ? AND state = 'queued'", (row["sheet_id"],)
    )
    conn.execute(
        "UPDATE gemini_web_sheets SET state = 'failed', finished_at = ?, message = ? WHERE id = ?",
        (utc_now(), f"parado para conferir — {candidates.view_label(row['view'])}: {message}"[:500], row["sheet_id"]),
    )


def _front_bytes(root: Path, conn: sqlite3.Connection, sheet_id: str) -> bytes | None:
    front = conn.execute(
        "SELECT result_file FROM gemini_web_requests WHERE sheet_id = ? AND view = 'frente' AND state = 'done'",
        (sheet_id,),
    ).fetchone()
    if front and front["result_file"]:
        return safe_join(root / sheet_id, front["result_file"]).read_bytes()
    sheet = _sheet_row(conn, sheet_id)
    if sheet["redo_view"]:
        return safe_join(root / sheet_id, sheet["reference_file"]).read_bytes()
    return None


def _check_view(root: Path, conn: sqlite3.Connection, row: sqlite3.Row, body: bytes) -> tuple[str | None, float | None,
                                                                                           list[vistas.Recorte]]:  # fmt: skip
    """Trava das vistas (X02 c2). Devolve (motivo para parar, semelhança com a frente, recortes da folha)."""
    front = _front_bytes(root, conn, row["sheet_id"])
    if row["view"] == "folha":
        try:
            crops = vistas.recortar_folha(body)
        except ValueError as exc:
            return f"folha: {exc}", None, []
        worst = 0.0
        for crop in crops[1:]:
            for base in [crops[0].png] + ([front] if front else []):
                repeated, fraction = vistas.vista_repetida(base, crop.png)
                worst = max(worst, fraction)
                if repeated:
                    return (f"folha: a vista {candidates.view_label(crop.vista)} saiu igual à frente "
                            f"(semelhança {fraction:.2f})", fraction, crops)  # fmt: skip
        return None, worst, crops
    if row["view"] in BODY_VIEWS and front is not None:
        repeated, fraction = vistas.vista_repetida(front, body)
        return ("vista repetida" if repeated else None), fraction, []
    return None, None, []


def _check_identity(root: Path, conn: sqlite3.Connection, row: sqlite3.Row, body: bytes,
                    crops: list[vistas.Recorte]) -> tuple[str | None, dict[str, float | None]]:
    sheet = _sheet_row(conn, row["sheet_id"])
    if row["view"] == "frente" or sheet["kind"] != "character":
        return None, {}
    front = _front_bytes(root, conn, row["sheet_id"])
    if front is None:
        return "identidade: frente indisponível para comparação", {}
    checks = [(crop.vista, crop.png) for crop in crops] if crops else [(row["view"], body)]
    scores = {}
    problems = []
    for view, image in checks:
        try:
            matches, score = vistas.identidade_confere(front, image, view)
        except ValueError:
            matches, score = False, None
        scores[view] = score
        if not matches:
            detail = f"{score:.4f}" if score is not None else "sem evidência visual suficiente"
            problems.append(f"{candidates.view_label(view)} ({detail})")
    return ("identidade divergente: " + ", ".join(problems) if problems else None), scores


def _header(request: Request, name: str) -> str:
    return unquote(request.headers.get(name, "")).strip()


def conversation_url(text: str | None) -> str:
    match = re.fullmatch(r"https://gemini\.google\.com/(?:u/(\d)/)?app/([A-Za-z0-9_-]+)", text or "")
    if not match:
        raise _fail("A extensão precisa informar a URL da conversa Gemini deste personagem.")
    return f"https://gemini.google.com/u/{match[1] or '0'}/app/{match[2]}"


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
    url = conversation_url(_header(request, "x-conversa"))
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
    if not vistas.proporcao_confere(row["aspect"], info.width, info.height):
        # Pediu 16:9 e veio 9:16 (ou o contrário): a imagem não serve; conta como tentativa.
        message = f"proporção errada: pediu {row['aspect']}, veio {info.width}×{info.height}"
        report_failure(db, link_id, request_id, Failure(kind="erro", message=message, account=account,
                                                         duration_ms=duration))  # fmt: skip
        raise _fail(f"{message}; o pedido volta à fila.", "gemini_web_wrong_aspect")
    suffix = f"-tentativa-{row['attempts']}" if row["identity_retry"] or STRONGER_ANGLE in row["prompt"] else ""
    name = f"{row['position'] + 1:02d}-{row['view']}{suffix}{info.extension}"
    (root / row["sheet_id"]).mkdir(parents=True, exist_ok=True)
    (root / row["sheet_id"] / name).write_bytes(body)
    with db.read() as conn:
        problem, similarity, crops = _check_view(root, conn, row, body)
        identity_problem, identity_scores = _check_identity(root, conn, row, body, crops) if problem is None else (None, {})
        problem = problem or identity_problem
    for crop in crops:
        (root / row["sheet_id"] / f"{row['position'] + 1:02d}-folha-{crop.vista}.png").write_bytes(crop.png)
    with db.transaction() as conn:
        row = _sending(conn, request_id, link_id)
        sheet = _sheet_row(conn, row["sheet_id"])
        count = sheet["conversation_images"] + 1 if sheet["conversation_url"] == url else 1
        conn.execute(
            "UPDATE gemini_web_sheets SET conversation_url = ?, conversation_images = ? WHERE conversation_key = ?",
            (url, count, sheet["conversation_key"]),
        )
        conn.execute("UPDATE gemini_web_requests SET conversation_url = ? WHERE id = ?", (url, request_id))
        conn.execute("UPDATE gemini_web_requests SET identity_scores_json = ? WHERE id = ?",
                     (json.dumps(identity_scores), request_id))
        if problem is not None:
            identity_failure = problem.startswith("identidade")
            retry = (identity_failure and not row["identity_retry"]) or (
                problem == "vista repetida" and STRONGER_ANGLE not in row["prompt"]
            )
            if retry:
                # Uma segunda chance na mesma conversa; identidade reanexa a frente e reforça os traços.
                history = json.loads(row["prompt_history_json"])
                history.append({"prompt": row["prompt"], "refusal_text": None, "at": utc_now(),
                                "motivo": f"{problem}; arquivo {name}", "identity_scores": identity_scores})
                reinforcement = (
                    f"{STRONGER_IDENTITY} Traços deste personagem: {sheet['description']}."
                    if identity_failure else STRONGER_ANGLE
                )
                conn.execute(
                    "UPDATE gemini_web_requests SET state = 'queued', link_id = NULL, finished_at = ?, prompt = ?, "
                    "prompt_history_json = ?, pose_similarity = ?, last_error = ?, recover_identity = ?, "
                    "identity_retry = ?, result_file = ? WHERE id = ?",
                    (utc_now(), f"{reinforcement} {row['prompt']}",
                     json.dumps(history, ensure_ascii=False), similarity, f"{problem}; pedindo uma vez de novo",
                     int(identity_failure or row["recover_identity"]), int(identity_failure or row["identity_retry"]),
                     name, request_id),
                )  # fmt: skip
                return {"state": "retry", "sha256": digest, "width": info.width, "height": info.height,
                        "candidate_id": None, "message": f"{problem}; vou pedir uma vez de novo"}
            if problem == "vista repetida":
                problem = f"a vista saiu igual à frente duas vezes (semelhança {similarity:.2f})"
            _park(conn, row, problem, result_file=name, similarity=similarity)
            return {"state": "review", "sha256": digest, "width": info.width, "height": info.height,
                    "candidate_id": None, "message": f"parado para Coletex conferir: {problem}"}  # fmt: skip
        conn.execute(
            "UPDATE gemini_web_requests SET state = 'done', account = ?, duration_ms = ?, finished_at = ?, "
            "result_file = ?, result_sha256 = ?, width = ?, height = ?, how = ?, mode_label = ?, level_seen = ?, "
            "aspect_seen = ?, last_error = NULL, pose_similarity = ? WHERE id = ?",
            (account, duration, utc_now(), name, digest, info.width, info.height, _header(request, "x-como")[:200] or None,
             _header(request, "x-modo")[:200] or None, _header(request, "x-nivel")[:40] or None,
             _header(request, "x-proporcao")[:20] or None, similarity, request_id),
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


def recheck_parked(db: Database, root: Path, candidates_root: Path, request_id: str) -> dict[str, Any]:
    """"Conferir de novo e continuar": a imagem que parou para conferência passa outra vez pelas travas, sem gerar
    nada (Georginho, 12/10: a folha estava certa e o recorte não via o fundo cinza). Passou: a vista fica pronta e as
    vistas canceladas pela parada voltam à fila. Não passou: continua parada, com o motivo de agora."""
    with db.read() as conn:
        row = conn.execute("SELECT * FROM gemini_web_requests WHERE id = ?", (request_id,)).fetchone()
        if row is None:
            raise NotFound("Pedido do Gemini não encontrado.", request_id=request_id)
        if not row["needs_review"] or not row["result_file"]:
            raise _fail("Só uma vista parada para conferir, com a imagem recebida, pode ser conferida de novo.")
        body = safe_join(root / row["sheet_id"], row["result_file"]).read_bytes()
        problem, similarity, crops = _check_view(root, conn, row, body)
        identity_problem, scores = _check_identity(root, conn, row, body, crops) if problem is None else (None, {})
        problem = problem or identity_problem
    if problem is not None:
        raise _fail(f"Continua parada: {problem}.", "gemini_web_still_parked")
    for crop in crops:
        (root / row["sheet_id"] / f"{row['position'] + 1:02d}-folha-{crop.vista}.png").write_bytes(crop.png)
    info = inspect_image(body)
    with db.transaction() as conn:
        conn.execute(
            "UPDATE gemini_web_requests SET state = 'done', needs_review = 0, last_error = NULL, finished_at = ?, "
            "result_sha256 = ?, width = ?, height = ?, pose_similarity = ?, identity_scores_json = ? WHERE id = ?",
            (utc_now(), hashlib.sha256(body).hexdigest(), info.width, info.height, similarity, json.dumps(scores),
             request_id),
        )  # fmt: skip
        conn.execute("UPDATE gemini_web_requests SET state = 'queued' WHERE sheet_id = ? AND state = 'cancelled'",
                     (row["sheet_id"],))  # fmt: skip
        open_count = conn.execute(
            "SELECT COUNT(*) AS n FROM gemini_web_requests WHERE sheet_id = ? AND state != 'done'", (row["sheet_id"],)
        ).fetchone()["n"]
        conn.execute("UPDATE gemini_web_sheets SET state = 'queued', finished_at = NULL, message = NULL WHERE id = ?",
                     (row["sheet_id"],))  # fmt: skip
    if open_count == 0:
        _finish_sheet(db, root, candidates_root, row["sheet_id"])
    return get_sheet(db, row["sheet_id"])


def _finish_sheet(db: Database, root: Path, candidates_root: Path, sheet_id: str) -> str:
    """Todas as vistas chegaram: monta o pacote G01 (origem gemini-web) e entra em Personagens novos."""
    with db.read() as conn:
        sheet = _sheet_row(conn, sheet_id)
        rows = conn.execute(
            "SELECT * FROM gemini_web_requests WHERE sheet_id = ? ORDER BY position", (sheet_id,)
        ).fetchall()
    folder = root / sheet_id
    files = {}
    if sheet["reference_file"]:
        files[sheet["reference_file"]] = base64.b64encode((folder / sheet["reference_file"]).read_bytes()).decode()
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
        if r["view"] == "folha":
            # As vistas de corpo saem dos recortes da folha (a frente fica a 9:16 gerada antes, em tamanho maior).
            for vista in vistas.VISTAS_DA_FOLHA[1:]:
                crop = f"{r['position'] + 1:02d}-folha-{vista}.png"
                data = (folder / crop).read_bytes()
                files[crop] = base64.b64encode(data).decode()
                views.append({"vista": vista, "arquivo": crop, "prompt": f"recorte da folha ({r['result_file']})",
                              "sha256": hashlib.sha256(data).hexdigest()})  # fmt: skip
        trail.append({"vista": r["view"], "conta": r["account"], "tempo_ms": r["duration_ms"], "tentativas": r["attempts"],
                      "como": r["how"], "pedido": {"modelo": r["model"], "nivel": LEVELS[r["level"]],
                                                   "proporcao": r["aspect"]},
                      "lido": {"modelo": r["mode_label"], "nivel": r["level_seen"], "proporcao": r["aspect_seen"]},
                      "sha256": r["result_sha256"], "prompt": r["prompt"], "conversa": r["conversation_url"],
                      "historico_prompt": json.loads(r["prompt_history_json"]),
                      "identidade": json.loads(r["identity_scores_json"])})  # fmt: skip
    modes = sorted({f"{r['mode_label'] or r['model']} {r['level_seen'] or LEVELS[r['level']]}" for r in rows})
    candidate = {
        "id": f"gemini-web-{sheet_id}", "origem": "gemini-web", "tipo": sheet["kind"], "estilo": sheet["style"],
        "nome": sheet["name"], "identidade": sheet["description"], "prompt": rows[0]["prompt"],
        "modelo": MODEL + (f" · {', '.join(modes)}" if modes else ""), "licenca": LICENSE,
        "referencia": {"arquivo": sheet["reference_file"] or None, "sha256": sheet["reference_sha256"] or None,
                       "descricao": sheet["reference_note"] or
                       ("referência externa de estilo" if sheet["reference_file"] else "Sem referência externa; descrição textual")},
        "vistas": views, "gemini_web": {"lote": sheet_id, "conversa": sheet["conversation_url"], "pedidos": trail},
        "variacao_de": sheet["variation_of"], "projeto_id": sheet["suggested_project_id"],
    }  # fmt: skip
    if sheet["redo_view"]:
        with db.read() as conn:
            original = candidates._row(conn, sheet["variation_of"])
        # Copia os bytes e prompts das outras vistas; não as regenera nem herda decisões.
        for view in json.loads(original["views_json"]):
            if view["view"] == sheet["redo_view"]:
                continue
            filename = "original-" + view["file"]
            data = safe_join(candidates_root / original["id"], view["file"]).read_bytes()
            files[filename] = base64.b64encode(data).decode()
            views.append({"vista": view["view"], "arquivo": filename, "sha256": view["sha256"],
                          "prompt": view["prompt"], "seed": view["seed"]})
        candidate["prompt"] = original["prompt"]
        candidate["aparencia"] = original["style_spec"]
        candidate["gemini_web"]["refeita"] = sheet["redo_view"]
        candidate["gemini_web"]["origem"] = {
            "id": original["external_id"], "modelo": original["model"], "licenca": original["license"],
        }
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

def preview_prompts(body: PromptPreview) -> dict:
    return {"requests": [
        {"view": v, "label": candidates.view_label(v),
         "prompt": (text := view_prompt(body.kind, body.style, body.description, v,
                                        has_reference=body.has_reference)),
         "problems": prevoo.problemas(text, referencia=_reference_role(v, body.has_reference),
                                      proporcao=aspect, vista=v)}
        for v, _text, aspect in VIEWS if v in DEFAULT_VIEWS
    ]}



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

    @app.post(SHEETS_PATH + "/preview", tags=["biblioteca"], operation_id="gemini_web_preview")
    def preview(body: PromptPreview) -> dict:
        return preview_prompts(body)

    @app.put("/api/gemini-web/pedidos/{request_id}/prompt", tags=["biblioteca"],
             operation_id="gemini_web_prompt_revision")
    def prompt_revision(request_id: str, body: PromptRevision) -> dict:
        human()
        return revise_prompt(db, request_id, body)

    @app.post("/api/gemini-web/pedidos/{request_id}/conferir-de-novo", tags=["biblioteca"],
              operation_id="gemini_web_recheck")
    def recheck(request_id: str) -> dict:
        human()
        return recheck_parked(db, root, candidates_root, request_id)

    @app.post(SHEETS_PATH, tags=["biblioteca"], status_code=201, operation_id="gemini_web_sheet_create")
    def sheet_create(body: SheetCreate) -> dict:
        """Descrição + referência → 8 pedidos (frente primeiro). Não gasta crédito: o Gemini web é da conta pessoal."""
        return create_sheet(db, root, body, current_agent() or settings.reviewer_name)

    @app.get(SHEETS_PATH + "/{sheet_id}", tags=["biblioteca"], operation_id="gemini_web_sheet")
    def sheet_get(sheet_id: str) -> dict:
        """Situação do pedido: cada vista com modelo, nível e proporção pedidos e lidos, e o endereço da imagem."""
        return get_sheet(db, sheet_id)

    @app.get(SHEETS_PATH + "/{sheet_id}/imagens/{request_id}", tags=["biblioteca"],
             operation_id="gemini_web_sheet_image")  # fmt: skip
    def sheet_image(sheet_id: str, request_id: str) -> FileResponse:
        return FileResponse(result_image(db, root, sheet_id, request_id))

    @app.post(
        SHEETS_PATH + "/{sheet_id}/cancelar", tags=["biblioteca"], operation_id="gemini_web_sheet_cancel"
    )
    def sheet_cancel(sheet_id: str) -> dict:
        return cancel_sheet(db, sheet_id)

    @app.post(VARIATION_PATH, tags=["biblioteca"], status_code=201, operation_id="gemini_web_variation")
    def variation(body: VariationCreate) -> dict:
        human()
        return create_variation(db, root, candidates_root, body, settings.reviewer_name)

    @app.post(REDO_VIEW_PATH, tags=["biblioteca"], status_code=201, operation_id="gemini_web_redo_view")
    def redo_view(body: ViewRedo) -> dict:
        human()
        return redo_candidate_view(db, root, candidates_root, body, settings.reviewer_name)

    @app.post(BRIDGE_PREFIX + "/proxima", tags=["ponte da extensão"], operation_id="bridge_gemini_next")
    def bridge_next(request: Request) -> dict:
        return next_task(db, root, linked(request))

    @app.post(BRIDGE_PREFIX + "/pedidos/{request_id}/preparar", tags=["ponte da extensão"],
              operation_id="bridge_gemini_prepare")
    def bridge_prepare(request_id: str, body: Preparation, request: Request) -> dict:
        return prepare_task(db, root, linked(request), request_id, body)

    @app.post(BRIDGE_PREFIX + "/pedidos/{request_id}/passos", tags=["ponte da extensão"],
              status_code=204, operation_id="bridge_gemini_step")  # fmt: skip
    def bridge_step(request_id: str, body: Step, request: Request) -> Response:
        record_step(db, linked(request), request_id, body)
        return Response(status_code=204)

    @app.post(BRIDGE_PREFIX + "/pedidos/{request_id}/resultado", tags=["ponte da extensão"],
              operation_id="bridge_gemini_result")  # fmt: skip
    async def bridge_result(request_id: str, request: Request) -> dict:
        link = linked(request)
        return store_result(db, root, candidates_root, link, request_id, await request.body(), request)

    @app.post(BRIDGE_PREFIX + "/pedidos/{request_id}/falha", tags=["ponte da extensão"],
              operation_id="bridge_gemini_failure")  # fmt: skip
    def bridge_failure(request_id: str, body: Failure, request: Request) -> dict:
        return report_failure(db, linked(request), request_id, body)
