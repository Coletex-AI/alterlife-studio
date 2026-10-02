-- AlterLife Studio — migração 0011 (fila do Flow presa a um transporte e a um projeto do Flow escolhidos).
-- Só acrescenta colunas; nenhum dado existente é apagado. Datas em ISO 8601 UTC.
--
-- Iniciar a fila passa a exigir a escolha explícita de quem envia (a extensão ou o Chrome por CDP) e de qual projeto
-- do Flow recebe os pedidos. Só um consumidor desse transporte, com esse projeto aberto, recebe envios; ninguém
-- depende da ordem das abas. Uma fila que estava em andamento sem essa escolha fica pausada até a pessoa escolher.
-- O que já foi enviado continua com quem enviou e só é procurado de novo; nada é reenviado.

ALTER TABLE flow_runs ADD COLUMN transport TEXT CHECK (transport IS NULL OR transport IN ('extension', 'cdp'));
ALTER TABLE flow_runs ADD COLUMN flow_project TEXT;

UPDATE flow_runs
SET status = 'paused',
    pause_reason = 'Escolha quem envia (extensão ou Chrome por CDP) e o projeto do Flow, e inicie de novo.',
    revision = revision + 1,
    updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
WHERE status = 'running';
