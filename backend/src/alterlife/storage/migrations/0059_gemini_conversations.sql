-- X02: fichas e suas variações compartilham a conversa do personagem.
ALTER TABLE gemini_web_sheets ADD COLUMN conversation_key TEXT;
UPDATE gemini_web_sheets SET conversation_key = id;
ALTER TABLE gemini_web_sheets ADD COLUMN conversation_url TEXT;
ALTER TABLE gemini_web_sheets ADD COLUMN conversation_images INTEGER NOT NULL DEFAULT 0;
ALTER TABLE gemini_web_requests ADD COLUMN policy_refusal INTEGER NOT NULL DEFAULT 0 CHECK (policy_refusal IN (0, 1));
ALTER TABLE gemini_web_requests ADD COLUMN refusal_text TEXT;
ALTER TABLE gemini_web_requests ADD COLUMN prompt_history_json TEXT NOT NULL DEFAULT '[]';
CREATE INDEX gemini_web_conversation ON gemini_web_sheets (conversation_key);
ALTER TABLE gemini_web_requests ADD COLUMN recover_identity INTEGER NOT NULL DEFAULT 0 CHECK (recover_identity IN (0, 1));
ALTER TABLE gemini_web_requests ADD COLUMN conversation_url TEXT;
