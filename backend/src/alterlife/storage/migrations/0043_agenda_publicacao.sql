-- T36-R1: agenda da semana da Publicação. Uma vaga (data e hora de Brasília) por ficha, separada do estado da
-- ficha (rascunho → pronto_para_postar → postado continua igual). Tabela nova; nenhuma linha antiga muda.
-- planejado: proposta de pessoa ou agente; agendado: a PESSOA agendou no TikTok Studio; cancelado: fora da agenda.
-- channel = 'tiktok_studio' (postagem manual/agendamento nativo do TikTok Studio); nenhum envio pelo Estúdio.
CREATE TABLE publication_slots (
    project_id TEXT PRIMARY KEY REFERENCES publications (project_id),
    channel TEXT NOT NULL CHECK (channel IN ('tiktok_studio')),
    planned_date TEXT NOT NULL CHECK (planned_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    planned_time TEXT NOT NULL CHECK (planned_time GLOB '[0-2][0-9]:[0-5][0-9]'),
    state TEXT NOT NULL CHECK (state IN ('planejado', 'agendado', 'cancelado')),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    planned_by TEXT NOT NULL,
    planned_kind TEXT NOT NULL CHECK (planned_kind IN ('human', 'agent')),
    scheduled_by TEXT,
    scheduled_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK (state <> 'agendado' OR (scheduled_by IS NOT NULL AND scheduled_at IS NOT NULL))
);
-- Uma vaga ativa por dia (1 post por dia).
CREATE UNIQUE INDEX publication_slots_one_per_day ON publication_slots (planned_date) WHERE state <> 'cancelado';
