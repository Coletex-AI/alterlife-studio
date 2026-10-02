-- AlterLife Studio — migração 0010 (vínculo da extensão autorizado no estúdio).
-- Não altera nenhuma tabela existente: só acrescenta. Datas em ISO 8601 UTC.
--
-- Sem código digitado, a extensão só PEDE o vínculo. O pedido guarda a origem exata (chrome-extension://<id>) e o
-- hash de um segredo que só a extensão que pediu recebeu. Ele aparece no estúdio com o ID da extensão e um código
-- de conferência; o token só existe depois de a pessoa clicar em "Autorizar" na interface do estúdio, e é entregue
-- uma única vez, à mesma origem e com o mesmo segredo. Recusado, vencido ou já entregue: não vincula.

CREATE TABLE bridge_requests (
    id TEXT PRIMARY KEY,
    origin TEXT NOT NULL,
    secret_sha256 TEXT NOT NULL,
    check_code TEXT NOT NULL,             -- mostrado na extensão e no estúdio para a pessoa conferir
    label TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    approved_at TEXT,
    denied_at TEXT,
    collected_at TEXT,                    -- token entregue (uso único)
    link_id TEXT REFERENCES bridge_links (id)
);
