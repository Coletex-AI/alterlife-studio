-- A01: histórico global, independente de projeto. Falas legadas ficam preservadas no evento original.
CREATE TABLE page_conversation (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_key TEXT NOT NULL,
    turn_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX page_conversation_history ON page_conversation(page_key, id);
