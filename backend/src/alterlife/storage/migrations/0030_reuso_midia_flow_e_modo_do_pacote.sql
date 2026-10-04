-- Reuso das imagens já no Flow e modo do vídeo no pacote (04/10/2026). Desenho: docs/planejamento/
-- reuso-de-midia-e-video-em-elementos-2026-10-04.md (rev. 2). Nada é apagado; manifestos e anexos anteriores não mudam.

-- 1. Mídias do Flow: UMA LINHA POR MÍDIA (file_id) em cada projeto do Flow. Várias mídias podem ter o mesmo conteúdo
--    (sha256 = versão da imagem no estúdio): a original gerada e as cópias enviadas. Exatamente uma preferida por
--    (projeto do Flow, conteúdo); na busca, todas as do grupo valem.
CREATE TABLE flow_media (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,          -- projeto do estúdio que registrou (histórico)
    flow_project TEXT NOT NULL,
    file_id TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('gerada', 'enviada')),
    copy_of TEXT,                      -- nas cópias: a mídia que já existia com o mesmo conteúdo
    edit_id TEXT,
    flow_title TEXT,                   -- último título visto no Flow (nas enviadas, o nome do arquivo)
    attempt_id TEXT,                   -- tentativa da fila que gerou ou subiu
    result_id TEXT,                    -- resultado importado (geradas)
    preferred INTEGER NOT NULL DEFAULT 0 CHECK (preferred IN (0, 1)),
    preference_reason TEXT,
    preference_actor TEXT,             -- quem trocou a preferida (vazio = regra)
    last_found_at TEXT,
    last_search_json TEXT,
    source TEXT NOT NULL CHECK (source IN ('resultado', 'anexo', 'carga_inicial', 'copia_autorizada')),
    created_at TEXT NOT NULL,
    UNIQUE (flow_project, file_id)
);
CREATE UNIQUE INDEX flow_media_one_preferred ON flow_media (flow_project, sha256) WHERE preferred = 1;
CREATE INDEX flow_media_by_content ON flow_media (flow_project, sha256);

-- Carga inicial (só lê as tabelas de origem). Geradas: resultados de imagem importados pela fila.
INSERT OR IGNORE INTO flow_media (id, project_id, flow_project, file_id, sha256, origin, edit_id, attempt_id, result_id,
                                  source, created_at)
SELECT lower(hex(randomblob(16))), r.project_id, COALESCE(a.flow_project, r.flow_project), o.file_id, o.sha256,
       'gerada', o.edit_id, o.attempt_id, o.result_id, 'carga_inicial', o.created_at
FROM asset_attempt_options o
JOIN asset_attempts a ON a.id = o.attempt_id
JOIN asset_run_items i ON i.id = a.run_item_id
JOIN asset_runs r ON r.id = i.run_id
WHERE o.file_id IS NOT NULL AND o.sha256 IS NOT NULL AND COALESCE(a.flow_project, r.flow_project) IS NOT NULL
  AND (o.mime LIKE 'image/%' OR (o.mime IS NULL AND o.option_key LIKE '%/image/%'))
ORDER BY o.created_at, o.file_id;

-- Enviadas: anexos conferidos na caixa (o mesmo id reaparece em “já no projeto”: fica a primeira linha).
INSERT OR IGNORE INTO flow_media (id, project_id, flow_project, file_id, sha256, origin, flow_title, attempt_id,
                                  source, created_at)
SELECT lower(hex(randomblob(16))), r.project_id, COALESCE(a.flow_project, r.flow_project),
       json_extract(j.value, '$.file_id'), json_extract(j.value, '$.sha256'), 'enviada',
       json_extract(j.value, '$.name'), a.id, 'carga_inicial', a.created_at
FROM asset_attempts a
JOIN asset_run_items i ON i.id = a.run_item_id
JOIN asset_runs r ON r.id = i.run_id, json_each(a.attached_json) j
WHERE a.attached_json IS NOT NULL AND json_extract(j.value, '$.file_id') IS NOT NULL
  AND json_extract(j.value, '$.sha256') IS NOT NULL AND COALESCE(a.flow_project, r.flow_project) IS NOT NULL
ORDER BY a.created_at, CAST(j.key AS INTEGER);

-- Cópias: ligadas à gerada do mesmo conteúdo; sem gerada, à enviada mais antiga antes dela.
UPDATE flow_media SET copy_of = COALESCE(
    (SELECT g.file_id FROM flow_media g WHERE g.flow_project = flow_media.flow_project AND g.sha256 = flow_media.sha256
       AND g.origin = 'gerada' ORDER BY g.created_at, g.file_id LIMIT 1),
    (SELECT e.file_id FROM flow_media e WHERE e.flow_project = flow_media.flow_project AND e.sha256 = flow_media.sha256
       AND e.origin = 'enviada' AND (e.created_at < flow_media.created_at
            OR (e.created_at = flow_media.created_at AND e.file_id < flow_media.file_id))
     ORDER BY e.created_at, e.file_id LIMIT 1))
WHERE origin = 'enviada';

-- Preferida pela regra: a original gerada; sem gerada, a primeira enviada (empate: o menor id, determinístico).
UPDATE flow_media SET preferred = 1,
    preference_reason = CASE origin WHEN 'gerada' THEN 'regra: original gerada pelo Flow'
                                    ELSE 'regra: primeira enviada (sem original gerada)' END
WHERE id IN (SELECT id FROM (SELECT id, ROW_NUMBER() OVER (PARTITION BY flow_project, sha256
        ORDER BY CASE origin WHEN 'gerada' THEN 0 ELSE 1 END, created_at, file_id) AS n FROM flow_media) WHERE n = 1);

-- 2. Modo do vídeo NO PACOTE (o texto de Elementos tem abertura própria). Pacotes anteriores: o modo das filas que os
--    usaram; filas em modos diferentes ou nenhuma fila → sem modo, sinalizado (nada é classificado pelo padrão da época).
ALTER TABLE flow_exports ADD COLUMN video_mode TEXT CHECK (video_mode IS NULL OR video_mode IN ('Frames', 'Elementos'));
ALTER TABLE flow_exports ADD COLUMN video_mode_origin TEXT CHECK (video_mode_origin IS NULL OR video_mode_origin IN
    ('pacote', 'fila', 'filas_divergentes', 'sem_registro'));
UPDATE flow_exports SET
    video_mode = (SELECT MIN(json_extract(r.expected_settings_json, '$.video_mode')) FROM asset_runs r
                  WHERE r.export_id = flow_exports.id AND r.source = 'scene_video'),
    video_mode_origin = 'fila'
WHERE media_kind = 'video'
  AND (SELECT COUNT(DISTINCT COALESCE(json_extract(r.expected_settings_json, '$.video_mode'), '?')) FROM asset_runs r
       WHERE r.export_id = flow_exports.id AND r.source = 'scene_video') = 1
  AND (SELECT MIN(COALESCE(json_extract(r.expected_settings_json, '$.video_mode'), '?')) FROM asset_runs r
       WHERE r.export_id = flow_exports.id AND r.source = 'scene_video') IN ('Frames', 'Elementos');
UPDATE flow_exports SET video_mode_origin = 'filas_divergentes'
WHERE media_kind = 'video' AND video_mode_origin IS NULL
  AND (SELECT COUNT(*) FROM asset_runs r WHERE r.export_id = flow_exports.id AND r.source = 'scene_video') > 0;
UPDATE flow_exports SET video_mode_origin = 'sem_registro' WHERE media_kind = 'video' AND video_mode_origin IS NULL;

-- 3. Título do resultado no Flow (rodapé do bloco) e recuperação de item (não localizada, termos, cópia autorizada,
--    escolha manual).
ALTER TABLE asset_attempt_options ADD COLUMN flow_title TEXT;
ALTER TABLE asset_run_items ADD COLUMN recovery_json TEXT;
