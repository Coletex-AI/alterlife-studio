-- AlterLife Studio — migração 0013 (pacotes de IMAGENS DE REFERÊNCIA da Biblioteca para gerar no Flow).
-- Só acrescenta uma tabela. Cada pacote guarda no manifesto a direção de arte, o texto de cada prompt, a revisão da
-- ficha (item/aparência) e as imagens de apoio. As imagens geradas voltam como referências em rascunho, com a origem
-- (pacote e item) na proveniência do asset.

CREATE TABLE asset_exports (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    code TEXT NOT NULL UNIQUE,              -- 6 caracteres; vai no nome dos arquivos (AL-<code>-R01)
    manifest_json TEXT NOT NULL,
    package_relative_path TEXT NOT NULL,
    package_sha256 TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX asset_exports_by_project ON asset_exports (project_id, created_at);
