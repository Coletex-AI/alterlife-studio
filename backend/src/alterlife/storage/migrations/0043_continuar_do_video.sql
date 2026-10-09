-- AlterLife Studio — migração 0043 (F2-34: “continuar deste vídeo”).
-- Uma cena B continua do último quadro nítido do vídeo aprovado da cena A. O quadro é gravado como QUADRO INICIAL
-- APROVADO de B pelo caminho de sempre (pacote de quadro da cena + resultado aprovado; sem cadastro paralelo): esta
-- tabela guarda a proveniência (vídeo de origem, instante e sha256 do quadro, como ele foi escolhido) e a emenda na
-- montagem (corte seco ou fusão de 2 a 4 quadros). Só acrescenta; nenhuma tabela existente muda.

CREATE TABLE scene_continuations (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),              -- a cena que continua (B)
    source_block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),       -- a cena de origem (A)
    source_result_id TEXT NOT NULL REFERENCES generation_results (id),     -- o vídeo de A
    source_sha256 TEXT NOT NULL,
    frame_result_id TEXT NOT NULL REFERENCES generation_results (id),      -- o quadro inicial aprovado de B
    frame_sha256 TEXT NOT NULL,
    frame_time_us INTEGER NOT NULL CHECK (frame_time_us >= 0),             -- instante do quadro no vídeo de A
    selection_json TEXT NOT NULL CHECK (json_valid(selection_json)),       -- janela, candidatos e nitidez medida
    created_scene INTEGER NOT NULL CHECK (created_scene IN (0, 1)),        -- 1 = a ação criou a cena B
    join_mode TEXT NOT NULL DEFAULT 'cut' CHECK (join_mode IN ('cut', 'dissolve')),
    join_frames INTEGER CHECK (join_frames IS NULL OR join_frames BETWEEN 2 AND 4),
    join_actor TEXT,
    join_at TEXT,
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL,
    CHECK (block_id <> source_block_id),
    CHECK ((join_mode = 'dissolve') = (join_frames IS NOT NULL))
);
CREATE INDEX scene_continuations_by_block ON scene_continuations (project_id, block_id, created_at);
CREATE UNIQUE INDEX scene_continuations_by_frame ON scene_continuations (frame_result_id);
