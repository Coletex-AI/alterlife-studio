-- T43: teto só deste pedido, na unidade do motor (créditos do Flow ou centavos USD), gravado quando a pessoa confirma
-- o valor e o teto do projeto não cobre. NULL = coberto pelo teto do projeto (todos os pedidos anteriores).
ALTER TABLE influencer_swaps ADD COLUMN request_ceiling INTEGER CHECK (request_ceiling IS NULL OR request_ceiling >= 0);
