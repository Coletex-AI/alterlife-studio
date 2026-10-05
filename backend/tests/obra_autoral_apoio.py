"""Apoio dos testes da obra autoral: projeto vazio, itens da Biblioteca e um roteiro de exemplo (“O bolo da mãe”,
dado de ensaio; a história não está escolhida)."""

from __future__ import annotations

from dataclasses import dataclass, field

from alterlife.authored import script as authored
from alterlife.domain.authored import AuthoredScriptDecision, AuthoredScriptPropose
from alterlife.domain.library import EntityCreate, EntityKind, VariantCreate
from alterlife.domain.models import Decision, ProjectCreate, SubjectType
from alterlife.library.service import add_entity_variant, create_entity, record_library_decision
from alterlife.projects.service import create_project
from alterlife.storage.database import Database
from alterlife.storage.media import MediaStore

S = 1_000_000


@dataclass
class Elenco:
    project_id: str
    ids: dict[str, str] = field(default_factory=dict)  # nome curto → entity_id
    variants: dict[str, str] = field(default_factory=dict)  # nome curto da aparência → variant_id


def projeto_vazio(db: Database, nome: str = "Piloto — O bolo da mãe (ensaio)") -> str:
    return create_project(db, ProjectCreate(name=nome)).id


def elenco(db: Database, store: MediaStore, project_id: str, aprovar: bool = True) -> Elenco:
    out = Elenco(project_id)
    itens = [
        (
            "framboesa",
            EntityKind.CHARACTER,
            "Framboesa",
            "Moça framboesa, aluna de confeitaria, olhos grandes.",
        ),
        ("melancia", EntityKind.CHARACTER, "Dona Melancia", "Mãe melancia, simples, avental com farinha."),
        ("ameixa", EntityKind.CHARACTER, "Ameixa", "Jurada ameixa, elegante, colar de pérolas."),
        ("entrada", EntityKind.SETTING, "Entrada da escola", "Fachada da escola de confeitaria com colunas."),
        ("cozinha", EntityKind.SETTING, "Cozinha do concurso", "Bancadas de inox e forno grande."),
        ("caixa", EntityKind.PROP, "Caixa de bolo", "Caixa de papelão simples, laço vermelho."),
    ]
    for key, kind, name, spec in itens:
        entity = create_entity(
            db,
            store,
            project_id,
            EntityCreate(
                kind=kind, name=name, identity_spec=spec, style_spec="3D de bonequinho, render suave."
            ),
            "Coletex",
        )
        out.ids[key] = entity.id
        if aprovar:
            record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, entity.id, entity.revision,
                                    Decision.APPROVED, "Coletex")  # fmt: skip
    for key, entity_key, name, spec in (
        ("aluna", "framboesa", "moça, aluna", "Uniforme branco de aluna."),
        ("manha", "entrada", "manhã", "Luz da manhã, céu claro."),
        ("tarde", "entrada", "tarde", "Luz dourada do fim da tarde."),
    ):
        variant = add_entity_variant(
            db, store, out.ids[entity_key], VariantCreate(name=name, variant_spec=spec), "Coletex"
        )
        out.variants[key] = variant.id
        if aprovar:
            record_library_decision(db, store, SubjectType.LIBRARY_VARIANT, variant.id, variant.revision,
                                    Decision.APPROVED, "Coletex")  # fmt: skip
    return out


def cena(e: Elenco, titulo: str, segundos: float, falas=(), key=None, **extra) -> dict:
    """Uma cena com Framboesa (aluna) e a mãe, na entrada de manhã, com a caixa de bolo."""
    base = {
        "key": key,
        "title": titulo,
        "planned_duration_us": int(segundos * S),
        "where": "Entrada da escola de confeitaria, manhã",
        "what": titulo,
        "starts": "Framboesa segura o braço da mãe.",
        "ends": "A mãe baixa os olhos.",
        "acting": [{"entity_id": e.ids["framboesa"], "visible": "olha para os lados", "emotion": "vergonha"}],
        "objects": "Caixa de bolo simples.",
        "camera": "Plano médio, câmera na altura dos olhos.",
        "cast": [
            {"entity_id": e.ids["framboesa"], "variant_id": e.variants["aluna"]},
            {"entity_id": e.ids["melancia"], "variant_id": None},
        ],
        "setting": {"entity_id": e.ids["entrada"], "variant_id": e.variants["manha"]},
        "props": [{"entity_id": e.ids["caixa"], "variant_id": None}],
        "lines": [
            {"key": None, "speaker_entity_id": e.ids["framboesa"], "speaker_label": None, "text": texto,
             "start_us": int(a * S), "end_us": int(b * S)}
            for texto, a, b in falas
        ],
    }  # fmt: skip
    base.update(extra)
    return base


def roteiro(e: Elenco, cenas: list[dict]) -> dict:
    return {
        "title": "O bolo da mãe (exemplo de ensaio)",
        "logline": "Uma aluna apresenta o bolo da mãe como seu.",
        "synopsis": "Exemplo de planejamento; a história não está escolhida.",
        "cast": [{"entity_id": e.ids["framboesa"], "variant_id": None}, {"entity_id": e.ids["melancia"], "variant_id": None}],
    }, cenas  # fmt: skip


def fontes(db: Database, project_id: str) -> list[dict]:
    return [s.model_dump() for s in authored.script_view(db, project_id).current_sources]


def propor(db: Database, e: Elenco, cenas: list[dict], expected: int | None = None, kind: str = "agent",
           sources: list[dict] | None = None):  # fmt: skip
    view = authored.script_view(db, e.project_id)
    latest = view.current.revision if view.current else 0
    story, scenes = roteiro(e, cenas)
    data = AuthoredScriptPropose(
        expected_revision=latest if expected is None else expected, story=story, scenes=scenes,
        sources_read=sources if sources is not None else fontes(db, e.project_id),
    )  # fmt: skip
    return authored.propose_script(db, e.project_id, data, "Claude Code (teste)", kind)


def decidir(db: Database, project_id: str, decisao: str = "approved", kind: str = "human"):
    view = authored.script_view(db, project_id)
    data = AuthoredScriptDecision(expected_revision=view.current.revision, decision=decisao)
    return authored.decide_script(db, project_id, data, "Coletex", kind)


def chaves(view) -> list[str]:
    return [s.key for s in view.current.scenes]


def cenas_atuais(view) -> list[dict]:
    """As cenas da revisão mais nova, prontas para propor de novo (com as chaves dadas)."""
    return [s.model_dump() for s in view.current.scenes]


def aprovar_roteiros(
    db: Database, project_id: str, chaves: list[str] | None = None
) -> dict[str, tuple[str, int]]:
    """Aprova (como Coletex) os roteiros de produção (todos, ou só os das chaves); devolve chave → (id, revisão)."""
    from alterlife.prompts import service as prompts

    out = {}
    for entry in prompts.prompts_board(db, project_id).entries:
        prompt = entry.prompt
        if prompt is None or (chaves is not None and _key_of(db, entry.block_id) not in chaves):
            continue
        assert prompt.can_approve, [b.message for b in prompt.blockers]
        prompts.record_prompt_decision(db, prompt.id, prompt.revision, Decision.APPROVED, "Coletex")
        out[_key_of(db, entry.block_id)] = (prompt.id, prompt.revision)
    return out


def _key_of(db: Database, block_id: str) -> str:
    with db.read() as conn:
        return conn.execute("SELECT scene_key FROM storyboard_blocks WHERE id = ?", (block_id,)).fetchone()[0]


def roteiros(db: Database, project_id: str) -> dict[str, object]:
    """Chave da cena → vista do roteiro de produção atual."""
    from alterlife.prompts import service as prompts

    return {
        _key_of(db, e.block_id): e.prompt for e in prompts.prompts_board(db, project_id).entries if e.prompt
    }


def blocos(db: Database, project_id: str) -> dict[str, dict]:
    with db.read() as conn:
        return {
            r["scene_key"]: dict(r)
            for r in conn.execute(
                "SELECT * FROM storyboard_blocks WHERE project_id = ? AND scene_key IS NOT NULL",
                (project_id,),
            )
        }


def falas(db: Database, project_id: str) -> dict[str, dict]:
    with db.read() as conn:
        return {
            r["line_key"]: dict(r)
            for r in conn.execute(
                "SELECT * FROM transcript_segments WHERE project_id = ? AND line_key IS NOT NULL",
                (project_id,),
            )
        }
