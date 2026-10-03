-- Fila de pacotes no MODO DIRETO do Flow (Agente desligado; caixa da grade, “Gatilho de configurações”, “Iniciar
-- geração”). O modo Agente sai. Acrescenta:
-- - a leitura prévia das configurações e do custo indicado pelo Flow, feita pela extensão SEM enviar, antes de iniciar;
-- - a linha de base da grade antes do clique (só os blocos novos pertencem ao envio);
-- - os tempos de cada tentativa (clique, aceitação, primeiro resultado, fim, download);
-- - por resultado: id do editor (/edit/<id>), id do arquivo (/image/<uuid>), conferência do histórico, dimensões e tipo.

ALTER TABLE asset_runs ADD COLUMN flow_seen_json TEXT;
ALTER TABLE asset_runs ADD COLUMN flow_seen_at TEXT;

ALTER TABLE asset_attempts ADD COLUMN baseline_json TEXT;
ALTER TABLE asset_attempts ADD COLUMN accepted_at TEXT;
ALTER TABLE asset_attempts ADD COLUMN first_result_at TEXT;
ALTER TABLE asset_attempts ADD COLUMN results_done_at TEXT;

ALTER TABLE asset_attempt_options ADD COLUMN edit_id TEXT;
ALTER TABLE asset_attempt_options ADD COLUMN file_id TEXT;
ALTER TABLE asset_attempt_options ADD COLUMN history_check TEXT;
ALTER TABLE asset_attempt_options ADD COLUMN width INTEGER;
ALTER TABLE asset_attempt_options ADD COLUMN height INTEGER;
ALTER TABLE asset_attempt_options ADD COLUMN mime TEXT;
ALTER TABLE asset_attempt_options ADD COLUMN delivered_at TEXT;
