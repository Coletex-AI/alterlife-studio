-- F2-37: USD e créditos são unidades distintas. Preserva pedidos/configurações v43.
ALTER TABLE influencer_swap_config ADD COLUMN flow_ceiling_credits INTEGER NOT NULL DEFAULT 0 CHECK(flow_ceiling_credits >= 0);
ALTER TABLE influencer_swap_config ADD COLUMN flow_chunk_credits INTEGER NOT NULL DEFAULT 20 CHECK(flow_chunk_credits >= 0);
ALTER TABLE influencer_swap_config ADD COLUMN flow_price_confirmed INTEGER NOT NULL DEFAULT 0 CHECK(flow_price_confirmed IN (0,1));
DROP TRIGGER influencer_swaps_no_research;
DROP INDEX influencer_swaps_project;
ALTER TABLE influencer_swaps RENAME TO influencer_swaps_v43;
CREATE TABLE influencer_swaps (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    post_id TEXT NOT NULL REFERENCES influencer_posts(id),
    intent_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    engine TEXT NOT NULL CHECK(engine IN ('simulado','genjutsu','flow_omni')),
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
    updated_at TEXT NOT NULL,
    estimate_credits INTEGER NOT NULL DEFAULT 0 CHECK(estimate_credits >= 0),
    reserved_credits INTEGER NOT NULL DEFAULT 0 CHECK(reserved_credits >= 0),
    flow_link_id TEXT REFERENCES bridge_links(id)
);
INSERT INTO influencer_swaps (id,project_id,post_id,intent_json,snapshot_json,engine,estimate_cents,reserved_cents,state,submission_json,remote_id,job_id,error,review,author,author_kind,confirmed_by,reviewed_by,created_at,updated_at)
SELECT id,project_id,post_id,intent_json,snapshot_json,engine,estimate_cents,reserved_cents,state,submission_json,remote_id,job_id,error,review,author,author_kind,confirmed_by,reviewed_by,created_at,updated_at FROM influencer_swaps_v43;
DROP TABLE influencer_swaps_v43;
CREATE INDEX influencer_swaps_project ON influencer_swaps(project_id,created_at);
CREATE TRIGGER influencer_swaps_no_research BEFORE INSERT ON influencer_swaps
WHEN (SELECT rights FROM influencer_motions WHERE id=json_extract(NEW.intent_json,'$.motion_id'))='research_only'
BEGIN SELECT RAISE(ABORT,'movimento só de pesquisa não entra em troca'); END;
CREATE TABLE influencer_swap_segments (
    id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL REFERENCES influencer_swaps(id),
    position INTEGER NOT NULL CHECK(position >= 0),
    start_us INTEGER NOT NULL,
    duration_us INTEGER NOT NULL CHECK(duration_us > 0 AND duration_us <= 10000000),
    state TEXT NOT NULL CHECK(state IN ('waiting','ready','sending','done','refused','failed')),
    package_json TEXT NOT NULL,
    baseline_json TEXT,
    attached_json TEXT,
    flow_project TEXT,
    cost_credits INTEGER CHECK(cost_credits >= 0),
    result_key TEXT,
    result_sha256 TEXT,
    UNIQUE(request_id,position)
);
