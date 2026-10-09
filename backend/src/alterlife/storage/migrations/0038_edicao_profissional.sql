-- Edição profissional dentro do Estúdio (F2-27, 08/10/2026): o PLANO de edição do método
-- skills-dramatika/dramatika-edicao-profissional (antes executado por producao/edicao/editor_pro.py) e o MP4 editado
-- para o TikTok, feito a partir do MP4 final do projeto. Tabelas próprias: não alteram a montagem, as saídas
-- (assembly_outputs), as aprovações nem os arquivos do projeto; o MP4 editado é uma cópia nova, nunca publicada.

-- Plano de edição: cada gravação é uma revisão nova (só acrescenta). plan_json guarda o PLANO como foi escrito
-- (inclusive "tempo": "master"); a fonte é a saída MP4 final escolhida (fonte_id dentro do plano) e a trilha, um
-- arquivo local do projeto (edit_tracks).
CREATE TABLE edit_plans (
    project_id TEXT NOT NULL REFERENCES projects (id),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    plan_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    note TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (project_id, revision)
);

-- Trilha: só arquivo local enviado pelo usuário, guardado como chegou (SHA-256). series_original = 1 marca a trilha
-- original da série (padrão do rascunho automático); sem trilha, sem música.
CREATE TABLE edit_tracks (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    name TEXT NOT NULL CHECK (length (trim (name)) > 0),
    original_name TEXT,
    relative_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL CHECK (size_bytes > 0),
    duration_us INTEGER NOT NULL CHECK (duration_us > 0),
    series_original INTEGER NOT NULL CHECK (series_original IN (0, 1)),
    origin_note TEXT NOT NULL CHECK (length (trim (origin_note)) > 0),
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX edit_tracks_by_project ON edit_tracks (project_id, created_at);

-- MP4 editado: uma linha por tarefa (registro idempotente pelo job_id), com o plano congelado no tempo da edição,
-- a fonte e a trilha pelo hash, as medidas (LUFS e pico) e a revisão dos 7 itens da skill (seção 6). “Pronto para
-- postar” só com os 7 itens conferidos (regra no serviço); nada é publicado.
CREATE TABLE edit_renders (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    job_id TEXT NOT NULL UNIQUE,
    plan_revision INTEGER NOT NULL,
    plan_json TEXT NOT NULL,
    source_output_id TEXT NOT NULL,
    source_sha256 TEXT NOT NULL,
    track_id TEXT REFERENCES edit_tracks (id),
    track_sha256 TEXT,
    relative_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL CHECK (size_bytes > 0),
    duration_us INTEGER NOT NULL CHECK (duration_us > 0),
    details_json TEXT NOT NULL,         -- medidas (I_LUFS, LRA, pico_dBTP), duração do master, arquivos da pasta
    review_json TEXT,
    status TEXT NOT NULL DEFAULT 'gerado' CHECK (status IN ('gerado', 'pronto_para_postar')),
    reviewed_by TEXT,
    reviewed_kind TEXT CHECK (reviewed_kind IN ('human', 'agent')),
    reviewed_at TEXT,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id, plan_revision) REFERENCES edit_plans (project_id, revision),
    CHECK ((track_id IS NULL) = (track_sha256 IS NULL)),
    CHECK (status <> 'pronto_para_postar' OR reviewed_at IS NOT NULL)
);
CREATE INDEX edit_renders_by_project ON edit_renders (project_id, created_at);
