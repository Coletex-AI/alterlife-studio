-- Biblioteca de vozes (V05): vozes de todos os projetos, testes gravados com motor/parâmetros/hash, voz do
-- personagem (só a pessoa liga) e propostas do agente. Chave do ElevenLabs nunca fica no banco.
CREATE TABLE voices (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    engine TEXT NOT NULL CHECK (engine IN ('chatterbox-local', 'elevenlabs', 'edge')),
    gender TEXT NOT NULL DEFAULT '',
    apparent_age TEXT NOT NULL DEFAULT '',
    tone TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT 'pt-BR',
    tags_json TEXT NOT NULL DEFAULT '[]',
    origin TEXT NOT NULL,
    license TEXT NOT NULL,
    -- ID da voz no ElevenLabs ou nome curto da voz do Edge; vazio no Chatterbox (a referência é o WAV).
    engine_ref TEXT NOT NULL DEFAULT '',
    reference_path TEXT,
    reference_sha256 TEXT,
    reference_bytes INTEGER,
    -- Amostra para ouvir: a referência (Chatterbox), a prévia baixada (ElevenLabs) ou o último teste.
    sample_path TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK ((engine = 'chatterbox-local') = (reference_path IS NOT NULL)),
    CHECK (engine = 'chatterbox-local' OR engine_ref <> '')
);
CREATE UNIQUE INDEX voices_engine_ref ON voices(engine, engine_ref) WHERE engine_ref <> '';
CREATE UNIQUE INDEX voices_reference ON voices(reference_sha256) WHERE reference_sha256 IS NOT NULL;

CREATE TABLE voice_takes (
    id TEXT PRIMARY KEY,
    voice_id TEXT NOT NULL REFERENCES voices(id),
    engine TEXT NOT NULL,
    text TEXT NOT NULL,
    characters INTEGER NOT NULL,
    params_json TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    mime TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    bytes INTEGER NOT NULL,
    elapsed_ms INTEGER NOT NULL,
    project_id TEXT REFERENCES projects(id),
    entity_id TEXT REFERENCES library_entities(id),
    line_ref TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX voice_takes_voice ON voice_takes(voice_id, created_at);
CREATE INDEX voice_takes_engine_month ON voice_takes(engine, created_at);

CREATE TABLE character_voices (
    entity_id TEXT PRIMARY KEY REFERENCES library_entities(id),
    voice_id TEXT NOT NULL REFERENCES voices(id),
    decided_by TEXT NOT NULL,
    decided_at TEXT NOT NULL
);

CREATE TABLE character_voice_proposals (
    id TEXT PRIMARY KEY,
    entity_id TEXT NOT NULL REFERENCES library_entities(id),
    voice_id TEXT NOT NULL REFERENCES voices(id),
    reason TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('pending', 'approved', 'rejected')),
    proposed_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    decided_by TEXT,
    decided_at TEXT
);
CREATE UNIQUE INDEX character_voice_proposals_pending ON character_voice_proposals(entity_id) WHERE state = 'pending';

-- Ajustes da biblioteca de vozes (teto mensal de caracteres do ElevenLabs). Nasce vazia: sem linha vale o padrão do
-- código (2.000 caracteres); 0 desliga a geração pelo ElevenLabs.
CREATE TABLE voice_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
