-- P56: pedido vinculado aos bytes do vídeo; parecer não concede decisão.
ALTER TABLE agent_requests ADD COLUMN project_id TEXT REFERENCES projects(id);
ALTER TABLE agent_requests ADD COLUMN source TEXT;
ALTER TABLE agent_requests ADD COLUMN baseline_sha256 TEXT;
