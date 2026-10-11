"""python -m alterlife.mcp.export_schemas: exporta contratos sem abrir banco/serviços."""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ..agent_requests import RequestCreate
from ..config import Settings
from ..domain.authored import AuthoredScriptPropose
from ..domain.dramatic_profile import ProfilePropose
from ..domain.editing import EditPlanSave, EditReviewIn
from ..domain.influencer import PostWrite, ProfileSave
from ..domain.narrative import NarrativeReadingDoc
from ..domain.prompts import ProposalFileIn
from ..domain.publicacao import AgendaFill, DraftSave, SlotPlan
from ..domain.story_synopsis import SynopsisPropose
from ..domain.swaps import SwapPropose
from .inputs import tool_input_schemas
from .server import build_server


def main() -> None:
    target = Path(__file__).resolve().parents[4] / "docs" / "schemas"
    target.mkdir(parents=True, exist_ok=True)
    models = {
        "authored-script": AuthoredScriptPropose,
        "agent-request": RequestCreate,
        "prompt-proposal": ProposalFileIn,
        "narrative-reading": NarrativeReadingDoc,
        "character-profile": ProfilePropose,
        "edit-plan": EditPlanSave,
        "edit-review": EditReviewIn,
        "influencer-profile": ProfileSave,
        "story-synopsis": SynopsisPropose,
        "influencer-post": PostWrite,
        "person-swap": SwapPropose,
        "publication-draft": DraftSave,
        "publication-slot": SlotPlan,
        "publication-agenda": AgendaFill,
    }
    schemas = {name: model.model_json_schema() for name, model in models.items()}
    with TemporaryDirectory(prefix="alterlife-schemas-") as root:
        settings = Settings(data_dir=Path(root), import_roots=[], frontend_dist=None)
        # build_server só registra ferramentas; nenhuma consulta, migração ou gravação.
        for name, schema in tool_input_schemas(build_server(settings)).items():
            schemas[f"mcp-{name}"] = schema
    for name, schema in schemas.items():
        schema = {"$schema": "https://json-schema.org/draft/2020-12/schema", **schema}
        (target / f"{name}.json").write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(schemas)} schemas publicados em {target}; nenhum banco aberto.")


if __name__ == "__main__":
    main()
