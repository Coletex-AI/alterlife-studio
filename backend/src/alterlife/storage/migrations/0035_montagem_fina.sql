-- AlterLife Studio — migração 0035 (montagem fina autoral: corte de entrada/saída e ganho por cena).
-- Plano: docs/planejamento/plano-montagem-fina-autoral-2026-10-06.md (aceito em 628defa).
-- timeline_clip_edits é nova (só cresce; superar uma vez). timeline_block_decisions ganha cut_key (nulo nas linhas
-- antigas = sem corte), e o gatilho de “só superar” é recriado incluindo a coluna. Nenhuma linha antiga muda.

CREATE TABLE timeline_clip_edits (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),
    action TEXT NOT NULL CHECK (action IN ('set', 'restore')),
    frame_rate INTEGER NOT NULL DEFAULT 30 CHECK (frame_rate = 30),
    in_frame INTEGER,
    out_frame INTEGER,
    gain_tenths_db INTEGER,
    note TEXT,
    acknowledged_risks_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(acknowledged_risks_json)),
    measure_json TEXT CHECK (measure_json IS NULL OR json_valid(measure_json)),
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL,
    superseded_at TEXT,
    base_edit_id TEXT REFERENCES timeline_clip_edits (id),
    -- impressão dos insumos (como MF4): o ajuste só se aplica enquanto todos forem iguais aos de agora
    result_id TEXT REFERENCES generation_results (id),
    result_revision INTEGER,
    result_sha256 TEXT,
    clip_duration_us INTEGER,
    block_duration_us INTEGER,
    content_sha256 TEXT,
    proposal_sha256 TEXT,                   -- MF-P1: a proposta conferida e confirmada (só em set)
    CHECK ((in_frame IS NULL) = (out_frame IS NULL)),
    CHECK (action = 'restore' OR (gain_tenths_db IS NOT NULL AND result_id IS NOT NULL AND result_revision IS NOT NULL
           AND result_sha256 IS NOT NULL AND clip_duration_us IS NOT NULL AND block_duration_us IS NOT NULL
           AND content_sha256 IS NOT NULL AND proposal_sha256 IS NOT NULL)),
    CHECK (action = 'set' OR (in_frame IS NULL AND gain_tenths_db IS NULL AND proposal_sha256 IS NULL)),
    CHECK (in_frame IS NULL OR (in_frame >= 0 AND out_frame - in_frame >= 15)),
    CHECK (gain_tenths_db IS NULL OR (gain_tenths_db BETWEEN -240 AND 120 AND gain_tenths_db % 5 = 0)),
    CHECK (acknowledged_risks_json = '[]' OR (note IS NOT NULL AND length(trim(note)) BETWEEN 1 AND 500)),
    CHECK (note IS NULL OR length(note) <= 500)
);
CREATE INDEX timeline_clip_edits_by_block ON timeline_clip_edits (project_id, block_id, superseded_at);

CREATE TRIGGER timeline_clip_edits_never_delete BEFORE DELETE ON timeline_clip_edits
BEGIN
    SELECT RAISE (ABORT, 'ajustes da montagem nunca são apagados: supere com um novo');
END;
CREATE TRIGGER timeline_clip_edits_only_supersede BEFORE UPDATE ON timeline_clip_edits
WHEN OLD.superseded_at IS NOT NULL OR NEW.superseded_at IS NULL
     OR NEW.id IS NOT OLD.id OR NEW.project_id IS NOT OLD.project_id OR NEW.block_id IS NOT OLD.block_id
     OR NEW.action IS NOT OLD.action OR NEW.frame_rate IS NOT OLD.frame_rate
     OR NEW.in_frame IS NOT OLD.in_frame OR NEW.out_frame IS NOT OLD.out_frame
     OR NEW.gain_tenths_db IS NOT OLD.gain_tenths_db OR NEW.note IS NOT OLD.note
     OR NEW.acknowledged_risks_json IS NOT OLD.acknowledged_risks_json OR NEW.measure_json IS NOT OLD.measure_json
     OR NEW.actor IS NOT OLD.actor OR NEW.actor_kind IS NOT OLD.actor_kind OR NEW.created_at IS NOT OLD.created_at
     OR NEW.base_edit_id IS NOT OLD.base_edit_id OR NEW.result_id IS NOT OLD.result_id
     OR NEW.result_revision IS NOT OLD.result_revision OR NEW.result_sha256 IS NOT OLD.result_sha256
     OR NEW.clip_duration_us IS NOT OLD.clip_duration_us OR NEW.block_duration_us IS NOT OLD.block_duration_us
     OR NEW.content_sha256 IS NOT OLD.content_sha256 OR NEW.proposal_sha256 IS NOT OLD.proposal_sha256
BEGIN
    SELECT RAISE (ABORT, 'ajuste da montagem: só é possível marcar como superado, uma vez');
END;

ALTER TABLE timeline_block_decisions ADD COLUMN cut_key TEXT;  -- "in-out" em quadros; NULL = sem corte
DROP TRIGGER timeline_block_decisions_only_supersede;
CREATE TRIGGER timeline_block_decisions_only_supersede BEFORE UPDATE ON timeline_block_decisions
WHEN OLD.superseded_at IS NOT NULL
     OR NEW.superseded_at IS NULL
     OR NEW.id IS NOT OLD.id OR NEW.project_id IS NOT OLD.project_id OR NEW.block_id IS NOT OLD.block_id
     OR NEW.kind IS NOT OLD.kind OR NEW.value_us IS NOT OLD.value_us OR NEW.note IS NOT OLD.note
     OR NEW.actor IS NOT OLD.actor OR NEW.actor_kind IS NOT OLD.actor_kind OR NEW.created_at IS NOT OLD.created_at
     OR NEW.result_id IS NOT OLD.result_id OR NEW.result_revision IS NOT OLD.result_revision
     OR NEW.result_sha256 IS NOT OLD.result_sha256 OR NEW.review_state IS NOT OLD.review_state
     OR NEW.block_duration_us IS NOT OLD.block_duration_us OR NEW.clip_duration_us IS NOT OLD.clip_duration_us
     OR NEW.measure_sha256 IS NOT OLD.measure_sha256 OR NEW.content_sha256 IS NOT OLD.content_sha256
     OR NEW.params_json IS NOT OLD.params_json OR NEW.cut_key IS NOT OLD.cut_key
BEGIN
    SELECT RAISE (ABORT, 'decisão da montagem: só é possível marcar como superada, uma vez');
END;
