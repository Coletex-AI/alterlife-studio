-- Correção 1: trilha de cada pedido, inclusive falhas antes do envio, preservada entre tentativas.
ALTER TABLE gemini_web_requests ADD COLUMN steps_json TEXT NOT NULL DEFAULT '[]';
