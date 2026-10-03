-- AlterLife Studio — migração 0019 (bloqueios da revisão integrada da rodada 2).
-- 1. Proposta de prompt SUPERADA: uma proposta pendente fica superada quando uma proposta mais nova do mesmo prompt
--    (pendente ou aceita) propõe todos os campos dela. Nada é apagado nem aplicado: ela continua no histórico, marcada.
-- 2. Dúvidas da leitura no prompt: locutor, identidade, ação ou dúvida livre precisam ser resolvidas ou assumidas
--    explicitamente antes de aprovar; a decisão fica registrada com quem decidiu.
-- 3. Duração planejada diferente da cena: a estratégia (adaptar o ritmo ou dividir) fica registrada para os valores
--    exatos (duração planejada e duração da cena); mudou um deles, a decisão deixa de valer.

ALTER TABLE prompt_proposals ADD COLUMN superseded_by TEXT;
ALTER TABLE prompt_proposals ADD COLUMN superseded_at TEXT;

UPDATE prompt_proposals SET superseded_by = (
    SELECT n.id FROM prompt_proposals AS n
    WHERE n.prompt_id = prompt_proposals.prompt_id
      AND n.id != prompt_proposals.id
      AND n.status IN ('pending', 'accepted')
      AND (n.created_at > prompt_proposals.created_at
           OR (n.created_at = prompt_proposals.created_at AND n.rowid > prompt_proposals.rowid))
      AND NOT EXISTS (
          SELECT 1 FROM json_each(prompt_proposals.fields_json) AS k
          WHERE k.key NOT IN (SELECT j.key FROM json_each(n.fields_json) AS j)
      )
    ORDER BY n.created_at, n.rowid
    LIMIT 1
)
WHERE status = 'pending';

UPDATE prompt_proposals
SET superseded_at = (SELECT n.created_at FROM prompt_proposals AS n WHERE n.id = prompt_proposals.superseded_by)
WHERE superseded_by IS NOT NULL;

CREATE TABLE prompt_doubt_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prompt_id TEXT NOT NULL REFERENCES prompts (id),
    doubt_key TEXT NOT NULL,               -- tipo:alvo@leitura (a leitura nova pede decisão nova)
    decision TEXT NOT NULL CHECK (decision IN ('resolvida', 'assumida')),
    note TEXT,
    prompt_revision INTEGER NOT NULL,
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL
);
CREATE INDEX prompt_doubt_decisions_by_prompt ON prompt_doubt_decisions (prompt_id, doubt_key, id);

CREATE TABLE prompt_duration_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prompt_id TEXT NOT NULL REFERENCES prompts (id),
    block_id TEXT NOT NULL,
    planned_us INTEGER NOT NULL,
    scene_us INTEGER NOT NULL,
    strategy TEXT NOT NULL CHECK (strategy IN ('adaptar', 'dividir')),
    note TEXT,
    prompt_revision INTEGER NOT NULL,
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL
);
CREATE INDEX prompt_duration_decisions_by_prompt ON prompt_duration_decisions (prompt_id, id);
