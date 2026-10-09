-- Módulo Influencer, MVP1 (F2-26, 08/10/2026). Proposta: entrega-claude/frentes/codex-pesquisa/resultados/R01/
-- PROPOSTA-MODULO-INFLUENCER.md (seções 2–4 e 6). Tabelas próprias AO LADO da Biblioteca: não alteram itens,
-- aparências, imagens, aprovações, prompts, pacotes nem a fila do Flow. Nada aqui gera, envia ou publica.

-- Ficha do influencer: ligada a um personagem (CHARACTER) da Biblioteca. Cada gravação é uma revisão nova
-- (rascunho → aprovada/recusada). A aparência não é copiada: look_json aponta a aparência (variante) e as imagens
-- da Biblioteca escolhidas (mestra e vistas); sources_json guarda a revisão, o estado e a decisão de cada uma no
-- momento da gravação. Se alguma mudar, a ficha precisa de revisão (calculado na leitura) e não pode ser aprovada.
CREATE TABLE influencer_profiles (
    entity_id TEXT NOT NULL REFERENCES library_entities (id),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    project_id TEXT NOT NULL REFERENCES projects (id),
    fields_json TEXT NOT NULL,          -- persona, nicho, bordões, voz, dança-assinatura, pessoa (rosto, cabelo...)
    look_json TEXT NOT NULL,            -- {"variant_id", "master_reference_id", "views": [{"reference_id", "view"}]}
    sources_json TEXT NOT NULL,         -- [{"kind", "ref_id", "revision", "label", "state", "decision_id"}]
    author TEXT NOT NULL,
    author_kind TEXT NOT NULL CHECK (author_kind IN ('human', 'agent')),
    note TEXT,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft', 'approved', 'rejected')),
    decided_by TEXT,
    decided_kind TEXT CHECK (decided_kind IN ('human', 'agent')),
    decided_at TEXT,
    decision_note TEXT,
    PRIMARY KEY (entity_id, revision),
    CHECK ((status = 'draft') = (decided_at IS NULL))
);
CREATE INDEX influencer_profiles_by_project ON influencer_profiles (project_id);

-- Banco de movimentos (drivers): vídeo curto local de dança ou gesto, guardado como chegou (SHA-256), com o trecho
-- escolhido e os derivados (trecho, miniatura e folha de quadros) feitos a partir do original. Direitos:
-- gravado por nós (own), licenciado (licensed) ou só pesquisa (research_only) — este nunca entra num post.
-- Conferências visuais: NULL = não conferido; 1 = sim; 0 = não.
CREATE TABLE influencer_motions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    title TEXT NOT NULL CHECK (length (trim (title)) > 0),
    kind TEXT NOT NULL CHECK (kind IN ('danca', 'gesto')),
    original_relative_path TEXT NOT NULL,
    original_name TEXT,
    original_sha256 TEXT NOT NULL,
    original_bytes INTEGER NOT NULL CHECK (original_bytes > 0),
    duration_us INTEGER NOT NULL CHECK (duration_us > 0),
    width INTEGER,
    height INTEGER,
    fps TEXT,
    has_audio INTEGER NOT NULL CHECK (has_audio IN (0, 1)),
    origin TEXT NOT NULL,
    performer TEXT NOT NULL,
    rights TEXT NOT NULL CHECK (rights IN ('own', 'licensed', 'research_only')),
    rights_note TEXT NOT NULL,
    keep_audio INTEGER NOT NULL CHECK (keep_audio IN (0, 1)),
    trim_start_us INTEGER NOT NULL CHECK (trim_start_us >= 0),
    trim_end_us INTEGER NOT NULL,
    check_full_body INTEGER CHECK (check_full_body IN (0, 1)),
    check_single_person INTEGER CHECK (check_single_person IN (0, 1)),
    check_no_cuts INTEGER CHECK (check_no_cuts IN (0, 1)),
    notes TEXT NOT NULL,
    derived_json TEXT,                  -- trecho/miniatura/folha da revisão atual (NULL se o FFmpeg falhou)
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK (trim_end_us > trim_start_us AND trim_end_us <= duration_us),
    CHECK (keep_audio = 0 OR has_audio = 1)
);
CREATE INDEX influencer_motions_by_project ON influencer_motions (project_id, created_at);

CREATE TABLE influencer_motion_revisions (
    motion_id TEXT NOT NULL REFERENCES influencer_motions (id),
    revision INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (motion_id, revision)
);

-- Rascunho de post: influencer (revisão exata da ficha aprovada), rota, movimento (revisão exata) quando a rota é
-- guiada, gancho de 0–2 s, legenda e rótulo de IA. Só rascunho: sem envio, sem fila.
CREATE TABLE influencer_posts (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    entity_id TEXT NOT NULL REFERENCES library_entities (id),
    profile_revision INTEGER NOT NULL,
    title TEXT NOT NULL,
    route TEXT NOT NULL CHECK (route IN ('image_to_video', 'guided_motion')),
    motion_id TEXT REFERENCES influencer_motions (id),
    motion_revision INTEGER,
    hook TEXT NOT NULL,
    caption TEXT NOT NULL,
    ai_label TEXT NOT NULL CHECK (length (trim (ai_label)) > 0),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (entity_id, profile_revision) REFERENCES influencer_profiles (entity_id, revision),
    CHECK ((route = 'guided_motion') = (motion_id IS NOT NULL)),
    CHECK ((motion_id IS NULL) = (motion_revision IS NULL))
);
CREATE INDEX influencer_posts_by_project ON influencer_posts (project_id, updated_at);

CREATE TABLE influencer_post_revisions (
    post_id TEXT NOT NULL REFERENCES influencer_posts (id),
    revision INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (post_id, revision)
);

-- “Só pesquisa” nunca vai para um post, nem por gravação direta no banco. Um movimento que muda para “só pesquisa”
-- depois continua ligado aos posts antigos (histórico), que deixam de estar prontos; não pode ser escolhido de novo.
CREATE TRIGGER influencer_posts_no_research_insert BEFORE INSERT ON influencer_posts
WHEN NEW.motion_id IS NOT NULL
    AND (SELECT rights FROM influencer_motions WHERE id = NEW.motion_id) = 'research_only'
BEGIN
    SELECT RAISE (ABORT, 'movimento só de pesquisa não entra em post');
END;
CREATE TRIGGER influencer_posts_no_research_update BEFORE UPDATE OF motion_id, motion_revision ON influencer_posts
WHEN NEW.motion_id IS NOT NULL
    AND (NEW.motion_id IS NOT OLD.motion_id OR NEW.motion_revision IS NOT OLD.motion_revision)
    AND (SELECT rights FROM influencer_motions WHERE id = NEW.motion_id) = 'research_only'
BEGIN
    SELECT RAISE (ABORT, 'movimento só de pesquisa não entra em post');
END;
