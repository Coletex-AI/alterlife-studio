-- AlterLife Studio — migração 0020 (conclusão da rodada de leitura narrativa).
-- Descartar uma leitura narrativa pode registrar o MOTIVO (ex.: "superada pela leitura aceita; o que faltava foi
-- incorporado na revisão das cenas 01–05"). Opcional; leituras descartadas antes ficam sem motivo.

ALTER TABLE narrative_proposals ADD COLUMN resolution_note TEXT;
