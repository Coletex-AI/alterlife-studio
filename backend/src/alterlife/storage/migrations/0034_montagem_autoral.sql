-- AlterLife Studio — migração 0034 (Fase 2: montagem da obra autoral, validade das saídas e MP4 final).
-- Plano: docs/planejamento/plano-fase2-montagem-autoral-2026-10-05.md (revisão 2).
-- assembly_outputs é reconstruída (padrão _copia da 0029/0033) só para aceitar o tipo final_mp4 e guardar o snapshot
-- de validade; as linhas antigas entram como estão (ids, datas, manifestos) e ficam com snapshot_sha256 NULL — a regra
-- de "atual" delas continua a de antes (D-F2-4). generation_results ganha speech_measure_json (classificação do som,
-- nula nas linhas antigas; speech_end_us não muda). timeline_block_decisions é nova: decisões por bloco presas aos
-- insumos (MF4), que nunca são apagadas, só superadas.

PRAGMA defer_foreign_keys = ON;

CREATE TABLE assembly_outputs_copia AS SELECT * FROM assembly_outputs;
DROP TABLE assembly_outputs;
CREATE TABLE assembly_outputs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    kind TEXT NOT NULL CHECK (kind IN ('preview', 'capcut', 'final', 'final_mp4')),
    complete INTEGER NOT NULL CHECK (complete IN (0, 1)),
    timeline_sha256 TEXT NOT NULL,
    manifest_json TEXT NOT NULL,
    relative_path TEXT,                     -- ausente na marcação final (não gera arquivo)
    sha256 TEXT,
    size_bytes INTEGER,
    job_id TEXT REFERENCES jobs (id),
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    snapshot_sha256 TEXT,                   -- NULL nas saídas anteriores à 0034 (regra de "atual" antiga)
    CHECK (kind = 'final' OR relative_path IS NOT NULL),
    CHECK (kind <> 'final' OR complete = 1),
    CHECK (kind <> 'final_mp4' OR snapshot_sha256 IS NOT NULL)
);
INSERT INTO assembly_outputs (id, project_id, kind, complete, timeline_sha256, manifest_json, relative_path, sha256,
                              size_bytes, job_id, actor, created_at)
SELECT id, project_id, kind, complete, timeline_sha256, manifest_json, relative_path, sha256, size_bytes, job_id,
       actor, created_at
FROM assembly_outputs_copia;
DROP TABLE assembly_outputs_copia;
CREATE INDEX assembly_outputs_by_project ON assembly_outputs (project_id, kind, created_at);
-- Registro idempotente das saídas novas (passo register): uma saída por tarefa. As antigas podem repetir job_id.
CREATE UNIQUE INDEX assembly_outputs_job_unique ON assembly_outputs (job_id)
    WHERE snapshot_sha256 IS NOT NULL AND job_id IS NOT NULL;

ALTER TABLE generation_results ADD COLUMN speech_measure_json TEXT
    CHECK (speech_measure_json IS NULL OR json_valid(speech_measure_json));

CREATE TABLE timeline_block_decisions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),
    kind TEXT NOT NULL CHECK (kind IN ('fill_freeze', 'fill_black', 'not_speech_after', 'speech_checked')),
    value_us INTEGER,                       -- só em not_speech_after: µs relativos ao início do clipe
    note TEXT,
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL,
    superseded_at TEXT,
    -- impressão dos insumos (MF4): a decisão só vale enquanto todos forem iguais aos de agora
    result_id TEXT NOT NULL REFERENCES generation_results (id),
    result_revision INTEGER NOT NULL,
    result_sha256 TEXT NOT NULL,
    review_state TEXT,
    block_duration_us INTEGER NOT NULL,
    clip_duration_us INTEGER,
    measure_sha256 TEXT,
    content_sha256 TEXT NOT NULL,
    params_json TEXT NOT NULL CHECK (json_valid(params_json)),
    CHECK ((kind = 'not_speech_after') = (value_us IS NOT NULL)),
    CHECK (value_us IS NULL OR value_us >= 0),
    CHECK (kind NOT IN ('not_speech_after', 'speech_checked')
           OR (note IS NOT NULL AND length(trim(note)) BETWEEN 1 AND 500))
);
CREATE INDEX timeline_block_decisions_by_block ON timeline_block_decisions (project_id, block_id, superseded_at);

CREATE TRIGGER timeline_block_decisions_never_delete BEFORE DELETE ON timeline_block_decisions
BEGIN
    SELECT RAISE (ABORT, 'decisões da montagem nunca são apagadas: supere com uma nova');
END;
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
     OR NEW.params_json IS NOT OLD.params_json
BEGIN
    SELECT RAISE (ABORT, 'decisão da montagem: só é possível marcar como superada, uma vez');
END;
