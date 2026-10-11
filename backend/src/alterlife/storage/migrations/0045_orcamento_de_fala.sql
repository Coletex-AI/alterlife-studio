-- F2-39: estimativa editorial configurável, sem alterar roteiros/aprovações existentes.
ALTER TABLE projects ADD COLUMN speech_rate REAL NOT NULL DEFAULT 2.5
    CHECK (speech_rate > 0 AND speech_rate <= 10);
