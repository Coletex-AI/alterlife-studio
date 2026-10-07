-- AlterLife Studio — migração 0036 (F2-20: final de um trecho de blocos, com MP4 em 720p).
-- assembly_outputs é reconstruída (padrão _copia da 0034) só para aceitar dois tipos novos: segment_final (marcação
-- final de um trecho contíguo de blocos, sem arquivo, sempre com snapshot do trecho) e segment_final_mp4 (MP4 do
-- trecho, com arquivo e snapshot). Os tipos antigos e as regras deles não mudam; todas as linhas entram como estão
-- (ids, datas, manifestos, snapshot_sha256).

PRAGMA defer_foreign_keys = ON;

CREATE TABLE assembly_outputs_copia AS SELECT * FROM assembly_outputs;
DROP TABLE assembly_outputs;
CREATE TABLE assembly_outputs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    kind TEXT NOT NULL
        CHECK (kind IN ('preview', 'capcut', 'final', 'final_mp4', 'segment_final', 'segment_final_mp4')),
    complete INTEGER NOT NULL CHECK (complete IN (0, 1)),
    timeline_sha256 TEXT NOT NULL,
    manifest_json TEXT NOT NULL,
    relative_path TEXT,                     -- ausente nas marcações (final e final do trecho não geram arquivo)
    sha256 TEXT,
    size_bytes INTEGER,
    job_id TEXT REFERENCES jobs (id),
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    snapshot_sha256 TEXT,                   -- NULL nas saídas anteriores à 0034 (regra de "atual" antiga)
    CHECK (kind IN ('final', 'segment_final') OR relative_path IS NOT NULL),
    CHECK (kind NOT IN ('final', 'segment_final', 'segment_final_mp4') OR complete = 1),
    CHECK (kind NOT IN ('final_mp4', 'segment_final', 'segment_final_mp4') OR snapshot_sha256 IS NOT NULL)
);
INSERT INTO assembly_outputs (id, project_id, kind, complete, timeline_sha256, manifest_json, relative_path, sha256,
                              size_bytes, job_id, actor, created_at, snapshot_sha256)
SELECT id, project_id, kind, complete, timeline_sha256, manifest_json, relative_path, sha256, size_bytes, job_id,
       actor, created_at, snapshot_sha256
FROM assembly_outputs_copia;
DROP TABLE assembly_outputs_copia;
CREATE INDEX assembly_outputs_by_project ON assembly_outputs (project_id, kind, created_at);
CREATE UNIQUE INDEX assembly_outputs_job_unique ON assembly_outputs (job_id)
    WHERE snapshot_sha256 IS NOT NULL AND job_id IS NOT NULL;
