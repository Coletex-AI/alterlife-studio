-- AlterLife Studio — migração 0021 (esteira por cena: História → Biblioteca → Prompts → Produção).
-- Cada execução em lote da esteira fica registrada: quem executou (usuário ou agente), as escolhas feitas no próprio
-- percurso (Biblioteca, campos, dúvidas, duração), o que foi aplicado e o que falhou. As decisões em si continuam
-- gravadas pelos mecanismos de sempre (aprovações, revisão em conjunto, aplicação da Biblioteca, exportação).

CREATE TABLE pipeline_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    request_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX pipeline_runs_by_project ON pipeline_runs (project_id, created_at);
