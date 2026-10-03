-- AlterLife Studio — migração 0018 (contexto da história aceito por mudança, não por troca inteira).
-- Antes, aceitar o contexto de uma leitura trocava o contexto aceito inteiro: um campo que a leitura não informava
-- (ou uma leitura de poucas cenas) apagava ou estreitava o contexto da história. Agora cada aceite grava o contexto
-- RESULTANTE (o anterior + as mudanças escolhidas) e quais mudanças foram aplicadas ou recusadas. Linhas antigas
-- (sem context_json) continuam valendo como antes: o contexto é o documento da leitura aceita. Nada é apagado.

ALTER TABLE narrative_acceptances ADD COLUMN context_json TEXT;          -- contexto resultante (só na linha do contexto)
ALTER TABLE narrative_acceptances ADD COLUMN context_changes_json TEXT;  -- mudanças aplicadas/recusadas nesse aceite
ALTER TABLE narrative_proposals ADD COLUMN context_decision_json TEXT;   -- decisão sobre o contexto desta leitura
