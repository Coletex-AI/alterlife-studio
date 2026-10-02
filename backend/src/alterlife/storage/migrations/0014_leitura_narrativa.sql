-- AlterLife Studio — migração 0014 (leitura narrativa do vídeo: contexto da história e leitura por bloco).
-- Só acrescenta tabelas. A proposta guarda o documento do agente (com evidência e base de cada afirmação) e não muda
-- storyboard, Biblioteca nem prompts. O aceite é registrado por bloco (e para o contexto), com quem decidiu e se foi
-- usuário ou agente; a leitura atual de um bloco é o aceite mais recente. Nada é apagado.

CREATE TABLE narrative_proposals (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    fingerprint TEXT NOT NULL,              -- SHA-256 do documento: reenviar o mesmo não duplica
    agent TEXT NOT NULL,
    via TEXT NOT NULL CHECK (via IN ('mcp', 'arquivo')),
    document_json TEXT NOT NULL,
    warnings_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL CHECK (status IN ('pending', 'accepted', 'partial', 'discarded')),
    created_at TEXT NOT NULL,
    created_by TEXT NOT NULL,
    resolved_at TEXT,
    resolved_by TEXT,
    resolved_actor_kind TEXT CHECK (resolved_actor_kind IN ('human', 'agent')),
    UNIQUE (project_id, fingerprint)
);
CREATE INDEX narrative_proposals_by_project ON narrative_proposals (project_id, created_at);

CREATE TABLE narrative_acceptances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id TEXT NOT NULL REFERENCES narrative_proposals (id),
    project_id TEXT NOT NULL REFERENCES projects (id),
    block_id TEXT,                          -- NULL = contexto da história
    accepted_at TEXT NOT NULL,
    accepted_by TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    note TEXT
);
CREATE INDEX narrative_acceptances_by_project ON narrative_acceptances (project_id, block_id, id);
