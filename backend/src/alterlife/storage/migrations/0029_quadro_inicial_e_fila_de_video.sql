-- Quadro inicial da cena e fila de vídeo em Frames.
-- 1. Pacote de imagens das cenas pode ser de QUADRO (início ou fim da cena): o resultado aprovado é o quadro que vai
--    ao vídeo em Frames; não ocupa o lugar do resultado final da cena (nem entra na montagem).
ALTER TABLE flow_exports ADD COLUMN frame TEXT CHECK (frame IS NULL OR frame IN ('inicio', 'fim'));

-- 2. A fila do Flow tem uma origem: pacote de imagens da Biblioteca (asset), quadros das cenas (scene_image) ou vídeo
--    das cenas (scene_video). O pacote vem de asset_exports (Biblioteca) ou de flow_exports (cenas): a referência fixa
--    a asset_exports sai, e a origem diz de qual tabela é. A tabela é refeita DENTRO da transação: as linhas vão para
--    uma cópia, a tabela é recriada e as linhas voltam (as referências dos itens da fila se fecham antes do commit).
PRAGMA defer_foreign_keys = ON;
CREATE TABLE asset_runs_copia AS SELECT * FROM asset_runs;
DROP TABLE asset_runs;
CREATE TABLE asset_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    -- asset_exports.id (source = asset) ou flow_exports.id (source = scene_image | scene_video)
    export_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ready', 'running', 'paused', 'stopped', 'done')),
    pause_reason TEXT,
    max_attempts INTEGER NOT NULL,
    -- Configurações esperadas (só conferidas, nunca alteradas): modo, modelo, formato, quantidade; vídeo: Frames ou
    -- Elementos, 720p, duração e o custo da tabela.
    expected_settings_json TEXT NOT NULL,
    flow_project TEXT,
    revision INTEGER NOT NULL DEFAULT 1,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    flow_seen_json TEXT,
    flow_seen_at TEXT,
    source TEXT NOT NULL DEFAULT 'asset' CHECK (source IN ('asset', 'scene_image', 'scene_video'))
);
INSERT INTO asset_runs (id, project_id, export_id, status, pause_reason, max_attempts, expected_settings_json,
                        flow_project, revision, actor, created_at, updated_at, flow_seen_json, flow_seen_at, source)
SELECT id, project_id, export_id, status, pause_reason, max_attempts, expected_settings_json, flow_project, revision,
       actor, created_at, updated_at, flow_seen_json, flow_seen_at, 'asset'
FROM asset_runs_copia;
DROP TABLE asset_runs_copia;
CREATE INDEX asset_runs_by_project ON asset_runs (project_id, created_at);

-- 3. Resultado de cada opção: tentativa da Biblioteca (asset_results) ou resultado da cena (generation_results), pela
--    origem da fila; e o contrato do arquivo de vídeo conferido na importação (ffprobe: resolução, duração e áudio).
--    Nenhuma tabela aponta para esta: refeita com as linhas de volta.
CREATE TABLE asset_attempt_options_copia AS SELECT * FROM asset_attempt_options;
DROP TABLE asset_attempt_options;
CREATE TABLE asset_attempt_options (
    attempt_id TEXT NOT NULL REFERENCES asset_attempts (id),
    option_key TEXT NOT NULL,       -- identificador estável da opção (caminho da prévia, sem query)
    ordinal INTEGER NOT NULL,
    result_id TEXT,                 -- asset_results.id (Biblioteca) ou generation_results.id (cenas)
    file_name TEXT,
    sha256 TEXT,
    created_at TEXT NOT NULL,
    edit_id TEXT,
    file_id TEXT,
    history_check TEXT,
    width INTEGER,
    height INTEGER,
    mime TEXT,
    delivered_at TEXT,
    contract_json TEXT,
    PRIMARY KEY (attempt_id, option_key)
);
INSERT INTO asset_attempt_options (attempt_id, option_key, ordinal, result_id, file_name, sha256, created_at, edit_id,
                                   file_id, history_check, width, height, mime, delivered_at)
SELECT attempt_id, option_key, ordinal, result_id, file_name, sha256, created_at, edit_id, file_id, history_check,
       width, height, mime, delivered_at
FROM asset_attempt_options_copia;
DROP TABLE asset_attempt_options_copia;
