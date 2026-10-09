-- F2-35: orçamento em centavos USD; reserva nunca é liberada automaticamente após falha ambígua.
CREATE TABLE influencer_swap_config (
    project_id TEXT PRIMARY KEY REFERENCES projects(id),
    ceiling_cents INTEGER NOT NULL DEFAULT 0 CHECK(ceiling_cents >= 0),
    rate_480 TEXT NOT NULL DEFAULT '0.318',
    rate_720 TEXT NOT NULL DEFAULT '0.681',
    price_confirmed INTEGER NOT NULL DEFAULT 0 CHECK(price_confirmed IN (0,1))
);
CREATE TABLE influencer_swaps (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    post_id TEXT NOT NULL REFERENCES influencer_posts(id),
    intent_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    engine TEXT NOT NULL CHECK(engine IN ('simulado','genjutsu')),
    estimate_cents INTEGER NOT NULL CHECK(estimate_cents >= 0),
    reserved_cents INTEGER NOT NULL DEFAULT 0 CHECK(reserved_cents >= 0),
    state TEXT NOT NULL CHECK(state IN ('draft','awaiting_confirmation','sent','ready','failed')),
    submission_json TEXT,
    remote_id TEXT,
    job_id TEXT REFERENCES jobs(id),
    error TEXT,
    review TEXT NOT NULL DEFAULT 'candidate' CHECK(review IN ('candidate','approved','redo')),
    author TEXT NOT NULL,
    author_kind TEXT NOT NULL CHECK(author_kind IN ('human','agent')),
    confirmed_by TEXT,
    reviewed_by TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX influencer_swaps_project ON influencer_swaps(project_id,created_at);
CREATE TRIGGER influencer_swaps_no_research BEFORE INSERT ON influencer_swaps
WHEN (SELECT rights FROM influencer_motions WHERE id=json_extract(NEW.intent_json,'$.motion_id'))='research_only'
BEGIN SELECT RAISE(ABORT,'movimento só de pesquisa não entra em troca'); END;
