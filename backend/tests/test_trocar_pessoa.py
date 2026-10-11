"""F2-35: dados sintéticos, FFmpeg local e HTTP simulado; nenhum provedor real."""

import json
import uuid

import pytest

from alterlife.domain.errors import InvalidOperation
from alterlife.domain.influencer import MotionChecks, MotionPatch, PostWrite
from alterlife.domain.swaps import SwapConfig, SwapPropose
from alterlife.influencer import motions, posts, swaps
from alterlife.influencer.swap_engines import API, ENDPOINT
from alterlife.storage.database import Database, available_migrations
from influencer_apoio import FFMPEG, approved_influencer, make_clip

pytestmark = pytest.mark.skipif(not FFMPEG, reason="FFmpeg necessário")


@pytest.fixture
def context(db, store, settings, tmp_path):
    project, entity, _ = approved_influencer(db, store)
    clip = make_clip(tmp_path / "source.mp4", 6)
    motion = motions.import_motion(
        db,
        store,
        settings,
        project,
        clip,
        original_name="source.mp4",
        title="Giro",
        kind="danca",
        rights="own",
        origin="teste",
        performer="Adulto sintético",
        rights_note="",
        actor="Humano",
    )
    motion = motions.update_motion(
        db,
        store,
        settings,
        motion.id,
        MotionPatch(
            expected_revision=1, checks=MotionChecks(full_body=True, single_person=True, no_cuts=True)
        ),
        "Humano",
    )
    post = posts.save_post(
        db,
        store,
        project,
        None,
        PostWrite(
            entity_id=entity,
            profile_revision=1,
            route="guided_motion",
            motion_id=motion.id,
            motion_revision=motion.revision,
            hook="Giro",
        ),
        "Humano",
    )

    def intent(engine="simulado", **patch):
        return SwapPropose.model_validate(
            {
                "id": str(uuid.uuid4()),
                "post_id": post.id,
                "motion_id": motion.id,
                "motion_revision": motion.revision,
                "people": [{"entity_id": entity, "profile_revision": 1, "replace": "o adulto no centro"}],
                "engine": engine,
                **patch,
            }
        )

    return project, entity, motion, post, intent


def test_migration_41_42_preserves_data(tmp_path):
    db = Database(tmp_path / "migration.db", available_migrations()[:41])
    db.migrate(tmp_path / "backups")
    # Seed v41 direto; create_project atual exige o schema atual.
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO projects (id,name,language,aspect_ratio,revision,storyboard_revision,"
            "transcript_revision,created_at,updated_at) VALUES (?,'Preservado','pt-BR','9:16',1,0,0,'t','t')",
            ("11111111-1111-4111-8111-111111111111",),
        )
    db = Database(db.path, available_migrations()[:42])  # só a 0042; a sequência v41 → v43 está em test_publicacao_agenda
    report = db.migrate(tmp_path / "backups")
    assert (report.from_version, report.to_version) == (41, 42)
    assert report.backup_path.is_file()
    with db.read() as conn:
        assert conn.execute("SELECT name FROM projects").fetchone()[0] == "Preservado"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert db.migrate(tmp_path / "backups").applied == []


def test_simulated_states_candidate_audio_idempotency(db, store, settings, context):
    project, entity, motion, post, intent = context
    data = intent(keep_audio=True)
    proposal = swaps.propose(db, store, settings, project, data, "MCP", "agent")
    assert proposal["state"] == "awaiting_confirmation"
    assert proposal["estimate_cents"] == 0
    assert swaps.propose(db, store, settings, project, data, "MCP", "agent")["id"] == proposal["id"]
    first = swaps.send(db, store, settings, data.id, "Humano", "human")
    assert first["state"] == "sent"
    assert swaps.send(db, store, settings, data.id, "Humano", "human")["job_id"] == first["job_id"]
    ready = swaps.process(Database(db.path), store, settings, data.id)
    assert ready["state"] == "ready", ready
    assert ready["review"] == "candidate"
    from alterlife.media.probe import probe_media

    media = probe_media(swaps.result_file(db, store, data.id, "video"), settings)
    assert abs(media.duration_us - 5_000_000) < 100_000
    assert media.audio_tracks
    assert media.height == 480
    candidates = posts.get_post(db, store, post.id).video_candidates
    assert candidates[0].request_id == data.id and candidates[0].review == "candidate"
    with pytest.raises(InvalidOperation, match="humanas"):
        swaps.review(db, data.id, "approved", "identidade", "MCP", "agent")
    assert swaps.review(db, data.id, "approved", "conferido", "Coletex", "human")["reviewed_by"] == "Coletex"
    with db.read() as conn:
        events = conn.execute(
            "SELECT event_kind,actor FROM history WHERE subject_id=?", (data.id,)
        ).fetchall()
        assert {(r["event_kind"], r["actor"]) for r in events} == {
            ("influencer_swap_draft", "MCP"),
            ("influencer_swap_awaiting_confirmation", "MCP"),
            ("influencer_swap_sent", "Humano"),
            ("influencer_swap_resume_requested", "Humano"),
            ("influencer_swap_ready_candidate", "Humano"),
            ("influencer_swap_review_approved", "Coletex"),
        }


@pytest.mark.parametrize(
    "rights,seconds,code", [("research_only", 6, "motion_research_only"), ("own", 3.9, "swap_duration")]
)
def test_rejects_research_and_short(db, store, settings, context, rights, seconds, code):
    project, _, motion, _, intent = context
    with db.transaction() as conn:
        conn.execute(
            "UPDATE influencer_motions SET rights=?,trim_end_us=? WHERE id=?",
            (rights, int(seconds * 1e6), motion.id),
        )
    with pytest.raises(InvalidOperation) as exc:
        swaps.propose(db, store, settings, project, intent(), "MCP", "agent")
    assert exc.value.code == code


def test_paid_confirmation_ceiling_and_no_key_leak(db, store, settings, context, monkeypatch):
    project, _, _, _, intent = context
    monkeypatch.setenv("HIGGSFIELD_API_KEY", "test-id:NEVER-LEAK-SECRET")
    swaps.configure(db, project, SwapConfig(ceiling_cents=159), "Coletex")
    data = intent("genjutsu")
    proposal = swaps.propose(db, store, settings, project, data, "MCP", "agent")
    assert proposal["estimate_cents"] == 159
    for actor, amount, code in [("agent", "1.59", "swap_human_only"), ("human", "1.58", "swap_confirmation")]:
        with pytest.raises(InvalidOperation) as exc:
            swaps.send(db, store, settings, data.id, "Autor", actor, amount)
        assert exc.value.code == code
    sent = swaps.send(db, store, settings, data.id, "Coletex", "human", "1.59")
    assert sent["reserved_cents"] == 159
    second = intent("genjutsu")
    swaps.propose(db, store, settings, project, second, "MCP", "agent")
    with pytest.raises(InvalidOperation) as exc:
        swaps.send(db, store, settings, second.id, "Coletex", "human", "1.59")
    assert exc.value.code == "swap_ceiling"
    assert swaps.overview(db, project)["reserved_cents"] == 159
    monkeypatch.delenv("HIGGSFIELD_API_KEY")
    assert not swaps.overview(db, project)["engines"][1]["enabled"]
    assert "NEVER-LEAK-SECRET" not in json.dumps(swaps.overview(db, project))
    with pytest.raises(InvalidOperation) as exc:
        swaps.send(db, store, settings, second.id, "Coletex", "human", "1.59")
    assert exc.value.code == "swap_key_missing"


class FakeHTTP:
    def __init__(self, output, lose_receipt=False, failed=False):
        self.output = output
        self.lose_receipt = lose_receipt
        self.failed = failed
        self.submissions = []
        self.uploads = []
        self.counter = 0

    def json(self, method, url, headers, body=None):
        assert headers["Authorization"] == "Key test-id:NEVER-LEAK-SECRET"
        if url.endswith("generate-upload-url"):
            self.counter += 1
            return {
                "upload_url": f"https://storage.test/{self.counter}",
                "public_url": f"https://cdn.test/{self.counter}",
                "upload_headers": {"Content-Type": body["content_type"], "x-tag": "required"},
            }
        if url == API + ENDPOINT:
            self.submissions.append((headers["Idempotency-Key"], body))
            if self.lose_receipt:
                self.lose_receipt = False
                raise TimeoutError("NEVER-LEAK-SECRET from provider")
            return {"request_id": "remote-1", "status": "queued"}
        assert url == API + "/requests/remote-1/status"
        if self.failed:
            return {"status": "failed", "message": "NEVER-LEAK-SECRET from provider"}
        return {"status": "completed", "video": {"url": "https://cdn.test/result.mp4"}}

    def upload(self, url, headers, path):
        assert "Authorization" not in headers
        assert headers["x-tag"] == "required"
        self.uploads.append(path.name)

    def download(self, url, path):
        import shutil

        assert url == "https://cdn.test/result.mp4"
        shutil.copyfile(self.output, path)


def test_genjutsu_http_restart_same_body_no_secret(
    db, store, settings, context, monkeypatch, tmp_path, caplog
):
    project, _, _, _, intent = context
    monkeypatch.setenv("HIGGSFIELD_API_KEY", "test-id:NEVER-LEAK-SECRET")
    swaps.configure(db, project, SwapConfig(ceiling_cents=1000), "Coletex")
    data = intent("genjutsu")
    swaps.propose(db, store, settings, project, data, "MCP", "agent")
    swaps.send(db, store, settings, data.id, "Coletex", "human", "1.59")
    http = FakeHTTP(make_clip(tmp_path / "paid-output.mp4", 5), lose_receipt=True)
    with pytest.raises(InvalidOperation):
        swaps.process(db, store, settings, data.id, http)
    assert swaps.get(db, data.id)["state"] == "sent"
    ready = swaps.process(Database(db.path), store, settings, data.id, http)
    assert ready["state"] == "ready" and ready["review"] == "candidate"
    assert len(http.uploads) == 4
    assert http.submissions[0] == http.submissions[1]
    body = http.submissions[0][1]
    assert body["resolution"] == "480p"
    assert body["image_urls"] == ["https://cdn.test/2", "https://cdn.test/3", "https://cdn.test/4"]
    assert "o adulto no centro" in body["prompt"]
    from alterlife.media.probe import probe_media

    assert not probe_media(swaps.result_file(db, store, data.id, "video"), settings).audio_tracks
    with db.read() as conn:
        persisted = "\n".join(conn.iterdump())
    assert "NEVER-LEAK-SECRET" not in persisted
    assert "NEVER-LEAK-SECRET" not in json.dumps(swaps.get(db, data.id))
    assert "NEVER-LEAK-SECRET" not in caplog.text


def test_three_people_and_total_image_limit(db, store, settings, context):
    from alterlife.domain.library import EntityCreate, EntityKind
    from alterlife.library.service import create_entity
    from influencer_apoio import approve_entity, decide, reference, save

    project, entity, _, _, intent = context
    extra = []
    for name in ("Segunda", "Terceira"):
        person = create_entity(
            db,
            store,
            project,
            EntityCreate(kind=EntityKind.CHARACTER, name=name, identity_spec="Adulto fictício"),
            "Humano",
        )
        approve_entity(db, store, person.id)
        refs = [
            reference(db, store, project, person.id, f"vista-{i}", (40 + i * 20, 80, 120)) for i in range(3)
        ]
        save(
            db,
            store,
            person.id,
            {
                "master_reference_id": refs[0],
                "views": [{"reference_id": r, "view": "outra"} for r in refs[1:]],
            },
        )
        decide(db, store, person.id, 1)
        extra.append((person.id, refs))
    people = [{"entity_id": entity, "profile_revision": 1, "replace": "pessoa central"}]
    people += [
        {"entity_id": p, "profile_revision": 1, "replace": f"pessoa {i + 2}"}
        for i, (p, _) in enumerate(extra)
    ]
    two = intent(people=people[:2])
    assert len(swaps.propose(db, store, settings, project, two, "Humano", "human")["people"]) == 2
    with pytest.raises(InvalidOperation) as exc:
        swaps.propose(db, store, settings, project, intent(people=people), "Humano", "human")
    assert exc.value.code == "swap_images"
    for index, (person, refs) in enumerate(extra, 1):
        save(db, store, person, {"master_reference_id": refs[0], "views": []})
        decide(db, store, person, 2)
        people[index]["profile_revision"] = 2
    three = intent(people=people)
    swaps.propose(db, store, settings, project, three, "Humano", "human")
    swaps.send(db, store, settings, three.id, "Humano", "human")
    assert swaps.process(db, store, settings, three.id)["state"] == "ready"


def test_four_seconds_extend_to_ten_720_silent_deterministic(db, store, settings, context):
    from alterlife.media.probe import probe_media
    from alterlife.storage.media import sha256_file

    project, _, motion, _, intent = context
    with db.transaction() as conn:
        conn.execute("UPDATE influencer_motions SET trim_end_us=4000000 WHERE id=?", (motion.id,))
    hashes = []
    for _ in range(2):
        data = intent(duration=10, resolution="720p")
        swaps.propose(db, store, settings, project, data, "Humano", "human")
        swaps.send(db, store, settings, data.id, "Humano", "human")
        assert swaps.process(db, store, settings, data.id)["state"] == "ready"
        path = swaps.result_file(db, store, data.id, "video")
        probe = probe_media(path, settings)
        assert abs(probe.duration_us - 10_000_000) < 100_000 and probe.height == 720
        assert not probe.audio_tracks
        hashes.append(sha256_file(path)[0])
    assert hashes[0] == hashes[1]


def test_rest_agent_cannot_confirm_paid_or_change_budget(db, store, settings, context, monkeypatch):
    from fastapi.testclient import TestClient

    from alterlife.api.app import create_app

    monkeypatch.setenv("HIGGSFIELD_API_KEY", "test-id:NEVER-LEAK-SECRET")
    project, _, _, _, intent = context
    swaps.configure(db, project, SwapConfig(ceiling_cents=1000), "Coletex")
    data = intent("genjutsu")
    swaps.propose(db, store, settings, project, data, "MCP", "agent")
    client = TestClient(
        create_app(settings), base_url="http://127.0.0.1"
    )  # sem lifespan: não inicia worker/rede
    headers = {"X-Alterlife-Agente": "MCP"}
    response = client.post(f"/api/influencer-swaps/{data.id}/send", json={"amount": "1.59"}, headers=headers)
    assert response.status_code == 422 and response.json()["detail"]["code"] == "swap_human_only"
    assert swaps.get(db, data.id)["state"] == "awaiting_confirmation"
    assert "NEVER-LEAK-SECRET" not in response.text
    response = client.put(
        f"/api/projects/{project}/influencer-swaps/config", json={"ceiling_cents": 10000}, headers=headers
    )
    assert response.status_code == 422
    assert swaps.overview(db, project)["config"]["ceiling_cents"] == 1000


def test_mcp_proposes_but_has_no_spend_confirmation(db, store, settings, context):
    import asyncio

    from mcp import Client

    from alterlife.mcp.server import build_server

    project, _, _, _, intent = context
    data = intent("genjutsu")

    async def scenario():
        async with Client(build_server(settings, db=db, store=store)) as client:
            tools = (await client.list_tools()).tools
            assert not any(
                any(word in t.name for word in ("confirm", "send_person", "review_person")) for t in tools
            )
            proposed = await client.call_tool(
                "propose_person_swap",
                {"project_id": project, "agent": "Operador", "request": data.model_dump(mode="json")},
            )
            assert not proposed.is_error
            queried = await client.call_tool("get_person_swap", {"request_id": data.id})
            assert not queried.is_error
            return queried.structured_content

    result = asyncio.run(scenario())
    assert result["state"] == "awaiting_confirmation" and result["confirmed_by"] is None
    assert result["author_kind"] == "agent"
    assert swaps.overview(db, project)["reserved_cents"] == 0


def test_provider_failure_never_approves_or_releases_reservation(
    db, store, settings, context, monkeypatch, caplog
):
    monkeypatch.setenv("HIGGSFIELD_API_KEY", "test-id:NEVER-LEAK-SECRET")
    project, _, _, post, intent = context
    swaps.configure(db, project, SwapConfig(ceiling_cents=1000), "Coletex")
    data = intent("genjutsu")
    swaps.propose(db, store, settings, project, data, "MCP", "agent")
    swaps.send(db, store, settings, data.id, "Coletex", "human", "1.59")
    result = swaps.process(db, store, settings, data.id, FakeHTTP(None, failed=True))
    assert result["state"] == "failed" and result["review"] == "candidate"
    assert result["video_url"] is None and result["reserved_cents"] == 159
    assert posts.get_post(db, store, post.id).video_candidates == []
    assert "NEVER-LEAK-SECRET" not in json.dumps(result) + caplog.text


def test_changed_profile_between_proposal_and_send_is_rejected(db, store, settings, context):
    from alterlife.influencer.profiles import profile_view
    from influencer_apoio import save

    project, entity, _, _, intent = context
    data = intent()
    swaps.propose(db, store, settings, project, data, "MCP", "agent")
    current = profile_view(db, store, entity).shown
    save(db, store, entity, current.look.model_dump())
    with pytest.raises(InvalidOperation) as exc:
        swaps.send(db, store, settings, data.id, "Humano", "human")
    assert exc.value.code == "swap_profile"
    assert swaps.get(db, data.id)["state"] == "awaiting_confirmation"
