-- X03: uma tentativa de recuperação por identidade e refação de uma vista, sem gerar a frente.
ALTER TABLE gemini_web_requests ADD COLUMN identity_retry INTEGER NOT NULL DEFAULT 0 CHECK (identity_retry IN (0, 1));
ALTER TABLE gemini_web_requests ADD COLUMN identity_scores_json TEXT NOT NULL DEFAULT '{}';
ALTER TABLE gemini_web_sheets ADD COLUMN redo_view TEXT;
