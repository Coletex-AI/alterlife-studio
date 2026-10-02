-- AlterLife Studio — migração 0016 (prompts pela leitura narrativa, revisão em conjunto e tipo de ator das decisões).
-- Só acrescenta tabelas. A tabela approvals exige actor_kind = 'human' (restrição antiga); em vez de reconstruí-la,
-- o tipo real do ator de cada decisão fica em decision_actor_kinds (sem linha = decisão humana registrada antes).

CREATE TABLE decision_actor_kinds (
    decision_id TEXT PRIMARY KEY,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    review_set_id TEXT
);

CREATE TABLE review_sets (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    items_json TEXT NOT NULL,               -- itens com a revisão exata vista ao abrir o conjunto
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX review_sets_by_project ON review_sets (project_id, created_at);

CREATE TABLE reading_prompt_proposals (
    prompt_proposal_id TEXT PRIMARY KEY,
    prompt_id TEXT NOT NULL,
    block_id TEXT NOT NULL,
    reading_proposal_id TEXT NOT NULL,      -- leitura aceita usada para escrever a proposta
    created_at TEXT NOT NULL
);
CREATE INDEX reading_prompt_proposals_by_prompt ON reading_prompt_proposals (prompt_id, created_at);
