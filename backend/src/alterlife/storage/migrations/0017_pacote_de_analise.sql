-- AlterLife Studio — migração 0017 (pacote de análise para o Claude sem MCP).
-- O pacote guarda a foto do que foi exportado (versões, blocos, falas, frames, Biblioteca, leituras); o zip é refeito
-- a partir dela, sempre igual. A resposta do Claude volta como proposta de leitura ligada ao pacote; os avisos de
-- versão antiga (o que mudou entre exportar e importar) ficam gravados com a proposta. Nada é apagado.

CREATE TABLE analysis_packages (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    code TEXT NOT NULL,
    block_ids_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    created_by TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent'))
);
CREATE INDEX analysis_packages_by_project ON analysis_packages (project_id, created_at);

ALTER TABLE narrative_proposals ADD COLUMN package_id TEXT REFERENCES analysis_packages (id);
ALTER TABLE narrative_proposals ADD COLUMN version_warnings_json TEXT NOT NULL DEFAULT '[]';
