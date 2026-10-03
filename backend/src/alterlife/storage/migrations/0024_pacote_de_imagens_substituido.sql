-- AlterLife Studio — migração 0024 (rodada 3.2: pacote de imagens substituído).
-- Como o pacote de vídeo (0022), o pacote de imagens antigo fica marcado como substituído quando todos os itens dele
-- estão desatualizados (o prompt de imagem mudou: ficha, aparência ou decisão sobre a imagem) ou foram levados, com o
-- texto atual, por um pacote mais novo. Nada é apagado: o pacote antigo continua no histórico e para download.

ALTER TABLE asset_exports ADD COLUMN superseded_by TEXT REFERENCES asset_exports (id);
ALTER TABLE asset_exports ADD COLUMN superseded_at TEXT;
