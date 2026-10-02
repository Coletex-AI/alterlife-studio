-- AlterLife Studio — migração 0007 (etapa 6: linha do tempo, áudio e pacote para o CapCut).
-- Não altera nenhuma tabela existente: só acrescenta. Tempos em microssegundos; datas em ISO 8601 UTC.
--
-- A linha do tempo não é guardada: é calculada do estado atual (blocos, falas, resultados aprovados). Aqui ficam
-- só as decisões humanas de áudio por bloco (o áudio gerado vem mudo por padrão) e as saídas produzidas
-- (prévia MP4, pacote CapCut e a marcação de montagem final), cada uma com o hash da linha do tempo usada.

CREATE TABLE timeline_audio_choices (
    project_id TEXT NOT NULL REFERENCES projects (id),
    block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),
    policy TEXT NOT NULL CHECK (policy IN ('mute', 'generated')),
    note TEXT,
    actor TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (project_id, block_id)
);

CREATE TABLE assembly_outputs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    kind TEXT NOT NULL CHECK (kind IN ('preview', 'capcut', 'final')),
    complete INTEGER NOT NULL CHECK (complete IN (0, 1)),
    timeline_sha256 TEXT NOT NULL,
    manifest_json TEXT NOT NULL,
    relative_path TEXT,                     -- ausente na marcação final (não gera arquivo)
    sha256 TEXT,
    size_bytes INTEGER,
    job_id TEXT REFERENCES jobs (id),
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    CHECK (kind = 'final' OR relative_path IS NOT NULL),
    CHECK (kind <> 'final' OR complete = 1)
);
CREATE INDEX assembly_outputs_by_project ON assembly_outputs (project_id, kind, created_at);
