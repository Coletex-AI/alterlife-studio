-- Vez global do Flow (F2-29): uma fila ativa por vez, em ordem de chegada, entre TODOS os projetos.
-- Dois estados novos da fila de pacote:
--   queued — “aguardando a vez”: iniciada (com a confirmação de gasto e o projeto do Flow) enquanto outra fila estava
--            ativa; a posição é a ordem de turn_requested_at;
--   turn   — “na vez”: a anterior terminou; a extensão lê a caixa sem enviar e só essa leitura (feita na vez) decide se
--            a fila começa. Leitura de antes da espera não vale.
-- turn_json guarda quem pediu (pessoa ou agente), a confirmação de gasto, o projeto do Flow escolhido, “seguir no
-- projeto aberto” (allow_copy), quando a vez chegou e o desfecho da vez.
-- O CHECK do status muda, então a tabela é refeita DENTRO da transação (como na 0029): as linhas vão para uma cópia, a
-- tabela é recriada com as colunas antigas na mesma ordem e as novas no fim, e as linhas voltam com os mesmos valores.
PRAGMA defer_foreign_keys = ON;
CREATE TABLE asset_runs_copia AS SELECT * FROM asset_runs;
DROP TABLE asset_runs;
CREATE TABLE asset_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    -- asset_exports.id (source = asset) ou flow_exports.id (source = scene_image | scene_video)
    export_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ready', 'queued', 'turn', 'running', 'paused', 'stopped', 'done')),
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
    source TEXT NOT NULL DEFAULT 'asset' CHECK (source IN ('asset', 'scene_image', 'scene_video')),
    turn_requested_at TEXT,
    turn_json TEXT,
    CHECK (status NOT IN ('queued', 'turn') OR (turn_requested_at IS NOT NULL AND turn_json IS NOT NULL))
);
INSERT INTO asset_runs (id, project_id, export_id, status, pause_reason, max_attempts, expected_settings_json,
                        flow_project, revision, actor, created_at, updated_at, flow_seen_json, flow_seen_at, source)
SELECT id, project_id, export_id, status, pause_reason, max_attempts, expected_settings_json, flow_project, revision,
       actor, created_at, updated_at, flow_seen_json, flow_seen_at, source
FROM asset_runs_copia;
DROP TABLE asset_runs_copia;
CREATE INDEX asset_runs_by_project ON asset_runs (project_id, created_at);
CREATE INDEX asset_runs_turn ON asset_runs (status, turn_requested_at);
