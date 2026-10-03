-- AlterLife Studio — migração 0023 (rodada 3.1: referência por aparência).
-- Uma aparência sem imagem própria só tem a imagem PRINCIPAL do item (ex.: a jabuticaba adulta para a aparência
-- “Menina”). Essa imagem não é a imagem da aparência: quem revisa decide, uma vez por aparência, o que fazer com ela —
-- usar como apoio de identidade (rosto, cores, acabamento), retirar (só pelo texto) ou preparar a imagem certa (o vídeo
-- espera). A decisão vale para a aparência enquanto ela não tiver imagem própria; reference_ids_json registra as
-- imagens principais avaliadas. O prompt registra a decisão nas versões que usou e o pacote a leva no manifesto.

CREATE TABLE appearance_reference_decisions (
    project_id TEXT NOT NULL REFERENCES projects (id),
    entity_id TEXT NOT NULL REFERENCES library_entities (id),
    variant_id TEXT NOT NULL REFERENCES library_variants (id),
    decision TEXT NOT NULL CHECK (decision IN ('apoio', 'remover', 'preparar')),
    reference_ids_json TEXT NOT NULL,       -- imagens principais avaliadas, em ordem
    note TEXT NOT NULL DEFAULT '',
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL,
    PRIMARY KEY (entity_id, variant_id)
);
