"""Painel global: não perde filas/contas antigas no limite de vinte filas por projeto."""
import json
import uuid

from alterlife.domain.models import ProjectCreate
from alterlife.production.asset_queue import flow_dashboard
from alterlife.projects.service import create_project
from alterlife.storage.database import utc_now


def test_dashboard_includes_old_open_queue_and_historical_accounts(db):
    now = utc_now()
    project = create_project(db, ProjectCreate(name="Histórico longo", language="pt", aspect_ratio="9:16"))
    other = create_project(db, ProjectCreate(name="Aguardando", language="pt", aspect_ratio="9:16"))
    with db.transaction() as conn:
        export_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO asset_exports (id, project_id, code, manifest_json, package_relative_path, "
            "package_sha256, actor, created_at) VALUES (?, ?, 'abcdef', '{}', 'fixture.zip', ?, 'teste', ?)",
            (export_id, project.id, "a" * 64, now),
        )
        other_export_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO asset_exports (id, project_id, code, manifest_json, package_relative_path, "
            "package_sha256, actor, created_at) VALUES (?, ?, 'ghijkl', '{}', 'fixture.zip', ?, 'teste', ?)",
            (other_export_id, other.id, "d" * 64, now),
        )
        for n in range(25):
            status = "paused" if n == 0 else "done"
            conn.execute(
                "INSERT INTO asset_runs (id, project_id, export_id, status, max_attempts, expected_settings_json, "
                "actor, created_at, updated_at, turn_json) VALUES (?, ?, ?, ?, 1, '{}', 'teste', ?, ?, ?)",
                (f"run-{n}", project.id, export_id, status, now, now,
                 json.dumps({"conta_flow": {"indice": 1, "email_mascarado": "a***@gmail.com"}})),
            )
        conn.execute(
            "INSERT INTO asset_runs (id, project_id, export_id, status, max_attempts, expected_settings_json, "
            "actor, created_at, updated_at, turn_requested_at, turn_json) "
            "VALUES ('waiting', ?, ?, 'queued', 1, '{}', 'teste', ?, ?, ?, '{}')",
            (other.id, other_export_id, now, now, now),
        )
        conn.execute("INSERT INTO asset_run_items (id, run_id, item_code, position, state, recovery_json) "
                     "VALUES ('item', 'run-1', 'R01', 1, 'finished', ?)",
                     (json.dumps({"conta_flow": {"indice": 3, "email_mascarado": None}}),))
        conn.execute(
            "INSERT INTO asset_attempts (id, run_item_id, number, state, text_sha256, references_json, "
            "settings_seen_json, created_at, updated_at) VALUES ('attempt', 'item', 1, 'done', ?, '[]', ?, ?, ?)",
            ("b" * 64, json.dumps({"conta_flow": {"indice": 2, "email_mascarado": "b***@gmail.com"}}), now, now),
        )
        conn.execute(
            "INSERT INTO bridge_links (id, origin, token_sha256, label, created_at, status_json) "
            "VALUES ('link', ?, ?, 'fixture', ?, ?)",
            ("chrome-extension://" + "a" * 32, "c" * 64, now,
             json.dumps({"conta_flow": {"indice": 4, "email_mascarado": "c***@gmail.com"}})),
        )
    dashboard = flow_dashboard(db)
    assert {(q.run_id, q.status) for q in dashboard.queues} == {("run-0", "paused"), ("waiting", "queued")}
    assert dashboard.queues[0].project_name == other.name
    assert dashboard.queues[0].position == 1
    assert [(a.indice, a.email_mascarado) for a in dashboard.accounts] == [
        (1, "a***@gmail.com"), (2, "b***@gmail.com"), (3, None), (4, "c***@gmail.com"),
    ]
