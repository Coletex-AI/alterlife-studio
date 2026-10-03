-- AlterLife Studio — migração 0025 (retorno da geração externa: recibo, verificação técnica e revisão audiovisual).
--
-- 1. Vídeo (generation_results): o RECIBO da execução real (tentativa, executor, modelo/workflow efetivo, referências
--    usadas, origem e tratamento do áudio), separado do que o pacote pediu; os CRITÉRIOS da revisão audiovisual; o
--    TIPO de quem decidiu (usuário ou agente); e a política de áudio padrão do resultado na montagem. Resultados
--    anteriores ficam com audio_default NULL (= mudo, como antes): montagens existentes não mudam.
-- 2. Imagem (asset_results): cada importação de imagem gerada é uma TENTATIVA ligada ao item do pacote de imagens
--    (pelo prefixo ou escolhida à mão), com recibo e critérios; a imagem continua sendo uma imagem da Biblioteca, com
--    a aprovação de sempre. Nada é sobrescrito: outra tentativa é outra linha.
-- 3. Montagem: a política “preserve” (o áudio aprovado do vídeo no lugar do original, naquele bloco).

ALTER TABLE generation_results ADD COLUMN receipt_json TEXT;
ALTER TABLE generation_results ADD COLUMN review_json TEXT;
ALTER TABLE generation_results ADD COLUMN decided_kind TEXT CHECK (decided_kind IS NULL OR decided_kind IN ('human', 'agent'));
ALTER TABLE generation_results ADD COLUMN audio_default TEXT CHECK (audio_default IS NULL OR audio_default IN ('mute', 'preserve'));

CREATE TABLE asset_results (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    export_id TEXT NOT NULL REFERENCES asset_exports (id),
    item_code TEXT NOT NULL,                 -- R01…
    reference_id TEXT NOT NULL REFERENCES library_references (id),
    asset_id TEXT NOT NULL REFERENCES assets (id),
    link TEXT NOT NULL CHECK (link IN ('prefix', 'manual')),
    original_name TEXT,
    attempt INTEGER,                          -- do nome do arquivo (_tentativaN) ou do recibo; NULL = desconhecida
    width INTEGER,
    height INTEGER,
    receipt_json TEXT,                        -- NULL = recibo não informado
    review_json TEXT,                         -- critérios da revisão audiovisual (NULL = nenhum avaliado)
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (export_id, item_code, asset_id)
);
CREATE INDEX asset_results_by_project ON asset_results (project_id, created_at);
CREATE INDEX asset_results_by_reference ON asset_results (reference_id);

-- Imagens geradas importadas antes desta versão: viram tentativas (pelo pacote e item gravados na origem do arquivo).
INSERT OR IGNORE INTO asset_results (
    id, project_id, export_id, item_code, reference_id, asset_id, link, original_name, attempt, width, height,
    receipt_json, review_json, actor, created_at
)
SELECT
    lower(hex(randomblob(16))), r.project_id, x.id, json_extract(a.provenance_json, '$.item'), r.id, a.id, 'prefix',
    json_extract(a.provenance_json, '$.original_name'), json_extract(a.provenance_json, '$.attempt'), a.width, a.height,
    NULL, NULL,
    'migração 0025', r.created_at
FROM library_references r
JOIN assets a ON a.id = r.asset_id
JOIN asset_exports x ON x.project_id = r.project_id AND x.code = json_extract(a.provenance_json, '$.asset_export')
WHERE json_extract(a.provenance_json, '$.kind') = 'asset_generation' AND r.deleted = 0
  AND json_extract(a.provenance_json, '$.item') IS NOT NULL;

CREATE TABLE timeline_audio_choices_v2 (
    project_id TEXT NOT NULL REFERENCES projects (id),
    block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),
    policy TEXT NOT NULL CHECK (policy IN ('mute', 'generated', 'preserve')),
    note TEXT,
    actor TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (project_id, block_id)
);
INSERT INTO timeline_audio_choices_v2 SELECT project_id, block_id, policy, note, actor, updated_at FROM timeline_audio_choices;
DROP TABLE timeline_audio_choices;
ALTER TABLE timeline_audio_choices_v2 RENAME TO timeline_audio_choices;
