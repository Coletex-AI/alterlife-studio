import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from alterlife.agents import pool, router
from alterlife.agents.omp import ModeloFalhou, ModeloOmp
from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.storage.database import Database


def simulated(db, task, outcomes):
    calls, sleeps = [], []
    def factory(model, effort):
        def respond(system, context, images):
            calls.append(model)
            outcome = outcomes[model]
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        return SimpleNamespace(responder_imagens=respond)
    return router.RoutedModel(db, task, actor="teste", request_id="pedido-1", factory=factory, sleep=sleeps.append), calls, sleeps


def test_task_choice_changes_persist_across_instances_without_changing_other_tasks(db):
    router.save_route(db, "voice_conversation", router.RouteSave(chain=[router.CLAUDE, router.GEMINI]))
    reopened = Database(db.path)
    model, calls, sleeps = simulated(reopened, "voice_conversation", {router.CLAUDE: '{"ok":true}'})
    assert model.responder("system", "context", None) == '{"ok":true}'
    assert calls == [router.CLAUDE] and sleeps == []
    script, script_calls, _ = simulated(reopened, "episode_script", {router.CLAUDE: "roteiro"})
    router.save_route(reopened, "episode_script", router.RouteSave(chain=[router.CLAUDE, router.GEMINI]))
    assert script.responder("system", "context", None) == "roteiro"
    fields, field_calls, _ = simulated(reopened, "entity_from_image", {router.GEMINI: "campos"})
    assert fields.responder("system", "context", None) == "campos"
    assert script_calls == [router.CLAUDE] and field_calls == [router.GEMINI]


def test_quota_advances_once_pauses_and_records_actual_success(db):
    router.save_route(db, "video_review", router.RouteSave(chain=[router.GEMINI, router.CODEX, router.CLAUDE]))
    model, calls, sleeps = simulated(db, "video_review", {router.GEMINI: ModeloFalhou("429", quota=True), router.CODEX: "parecer"})
    assert model.responder_imagens("system", "context", [(b"image", "image/png")]) == "parecer"
    assert calls == [router.GEMINI, router.CODEX] and sleeps == [router.PAUSE_SECONDS]
    assert model.nome == router.CODEX
    history = router.recent(db)
    assert [(row["model"], row["outcome"], row["next_model"]) for row in reversed(history)] == [
        (router.GEMINI, "quota", router.CODEX), (router.CODEX, "success", None)]
    assert {row["request_id"] for row in history} == {"pedido-1"}
    assert len({row["run_id"] for row in history}) == 1
    assert model.responder_imagens("system", "lote seguinte", [(b"image-2", "image/png")]) == "parecer"
    assert calls == [router.GEMINI, router.CODEX, router.CODEX]
    assert sleeps == [router.PAUSE_SECONDS]


def test_all_exhausted_terminates_no_wraparound(db):
    router.save_route(db, "voice_conversation", router.RouteSave(chain=[router.GEMINI, router.CODEX, router.CLAUDE]))
    model, calls, sleeps = simulated(db, "voice_conversation", {m: ModeloFalhou("usage_limit_reached", quota=True) for m in (router.GEMINI, router.CODEX, router.CLAUDE)})
    with pytest.raises(ModeloFalhou):
        model.responder("system", "context", None)
    with pytest.raises(ModeloFalhou):
        model.responder("system", "segunda tentativa no mesmo pedido", None)
    assert calls == [router.GEMINI, router.CODEX, router.CLAUDE]
    assert sleeps == [router.PAUSE_SECONDS, router.PAUSE_SECONDS]
    assert router.recent(db)[0]["next_model"] is None


def test_non_quota_error_never_changes_provider(db):
    model, calls, sleeps = simulated(db, "entity_from_image", {router.GEMINI: ModeloFalhou("403 oauth_not_allowed_for_organization")})
    with pytest.raises(ModeloFalhou):
        model.responder("system", "context", None)
    assert calls == [router.GEMINI] and sleeps == []
    assert router.recent(db)[0]["outcome"] == "error"


def test_invalid_chains_and_text_only_visual_models_do_not_replace_saved_choice(db):
    for chain in ([], [router.GEMINI, router.GEMINI], ["paid/model"]):
        with pytest.raises(ValidationError):
            router.RouteSave(chain=chain)
    with pytest.raises(InvalidOperation):
        router.save_route(db, "video_review", router.RouteSave(chain=[router.SHARED_GPT]))
    assert router.chain_for(db, "video_review")[0] == router.GEMINI
    with pytest.raises(InvalidOperation):
        router.save_route(db, "unknown", router.RouteSave(chain=[router.GEMINI]))


def test_shared_opus_only_analysis_reserve_and_quota_reaches_it_before_main_claude(db):
    for task, chain in (
        ("video_review", [router.SHARED_OPUS, router.CLAUDE]),
        ("voice_conversation", [router.GEMINI, router.SHARED_OPUS]),
    ):
        before = router.chain_for(db, task)
        with pytest.raises(InvalidOperation) as error:
            router.save_route(db, task, router.RouteSave(chain=chain))
        assert error.value.code == "agent_analysis_reserve_only"
        assert router.chain_for(db, task) == before
    model, calls, sleeps = simulated(db, "video_review", {
        router.GEMINI: ModeloFalhou("429", quota=True),
        router.CODEX: ModeloFalhou("429", quota=True),
        router.SHARED_OPUS: "parecer independente",
        router.CLAUDE: "não deve ser chamado",
    })
    assert model.responder_imagens("system", "context", [(b"image", "image/png")]) == "parecer independente"
    assert calls == [router.GEMINI, router.CODEX, router.SHARED_OPUS]
    assert sleeps == [router.PAUSE_SECONDS, router.PAUSE_SECONDS]
    assert router.recent(db)[0]["model"] == router.SHARED_OPUS


@pytest.mark.parametrize("error", ["HTTP 429", "usage_limit_reached", "RESOURCE_EXHAUSTED"])
def test_transport_classifies_full_final_error_not_truncated_tail(monkeypatch, error):
    message = {"role": "assistant", "stopReason": "error", "errorMessage": error + " x" * 600, "content": []}
    output = json.dumps({"type": "message_end", "message": message}).encode()
    monkeypatch.setattr("alterlife.agents.omp.comando_omp", lambda: ["fake-omp"])
    monkeypatch.setattr("alterlife.agents.omp.subprocess.run", lambda *a, **k: SimpleNamespace(returncode=1, stdout=output, stderr=b""))
    with pytest.raises(ModeloFalhou) as caught:
        ModeloOmp(router.GEMINI).responder("system", "context", None)
    assert caught.value.quota is True


def test_pool_shared_bucket_not_summed_unknown_not_zero():
    raw = {"generatedAt": 10, "reports": [{"provider": "google-antigravity", "fetchedAt": 5, "metadata": {"email": "a*"}, "limits": [
        {"id": "claude", "label": "shared", "scope": {"sharedGroup": "third-party"}, "window": {"id": "5h", "resetsAt": 20}, "amount": {"remaining": 25, "limit": 50}},
        {"id": "gpt", "label": "shared", "scope": {"sharedGroup": "third-party"}, "window": {"id": "5h", "resetsAt": 20}, "amount": {"remaining": 25, "limit": 50}},
        {"id": "unknown", "amount": {}}]}]}
    account = pool.project_usage(raw)["accounts"][0]
    assert [(b["remaining_percent"], b["resets_at"]) for b in account["buckets"]] == [(50, 20), (None, None)]
    assert account["fetched_at"] == 5


def test_http_configuration_persists_and_agent_cannot_change_it(settings):
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        url = "/api/agents/routes/episode_script"
        denied = client.put(url, json={"chain": [router.CODEX, router.CLAUDE]}, headers={"X-Alterlife-Agente": "Claude"})
        assert denied.status_code == 422 and denied.json()["detail"]["code"] == "agent_route_human_required"
        assert client.put(url, json={"chain": [router.CODEX, router.CLAUDE]}).status_code == 200
        assert client.put(url, json={"chain": [router.GEMINI, router.GEMINI]}).status_code == 422
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        tasks = {t["task"]: t["chain"] for t in client.get("/api/agents/routes").json()["tasks"]}
        assert tasks["episode_script"] == [router.CODEX, router.CLAUDE]
        assert tasks["video_review"][0] == router.GEMINI


def test_migration_from_54_preserves_project_and_backups(settings):
    from alterlife.domain.models import ProjectCreate
    from alterlife.projects.service import create_project
    from alterlife.storage.database import available_migrations

    old = Database(settings.db_path, migrations=available_migrations()[:54])
    old.migrate(settings.backups_dir)
    project = create_project(old, ProjectCreate(name="Preservar"), "teste")
    with old.read() as conn:
        before = dict(conn.execute("SELECT * FROM projects WHERE id=?", (project.id,)).fetchone())
        history_before = [dict(row) for row in conn.execute("SELECT * FROM history")]
    current = Database(settings.db_path)
    report = current.migrate(settings.backups_dir)
    assert report.backup_path.is_file()
    with current.read() as conn:
        assert dict(conn.execute("SELECT * FROM projects WHERE id=?", (project.id,)).fetchone()) == before
        assert [dict(row) for row in conn.execute("SELECT * FROM history")] == history_before
    router.save_route(current, "episode_script", router.RouteSave(chain=[router.CODEX]))
    assert router.chain_for(Database(settings.db_path), "episode_script") == [router.CODEX]


def test_voice_uses_persisted_choice_and_attributes_quota_reserve(settings, db, store, monkeypatch):
    from alterlife import voice_conversation as voice
    from influencer_apoio import character

    pid, _ = character(db, store, "Ensaio")
    router.save_route(db, "voice_conversation", router.RouteSave(chain=[router.CLAUDE, router.CODEX]))
    monkeypatch.setattr(voice, "transcribe", lambda *args: "Quem está aqui?")
    monkeypatch.setattr(router, "PAUSE_SECONDS", 0)
    calls = []
    def respond(model, system, context, images):
        calls.append(model.nome)
        if model.nome == router.CLAUDE:
            raise ModeloFalhou("usage_limit_reached", quota=True)
        return '{"resposta":"O personagem é Ensaio.","pedido":null}'
    monkeypatch.setattr(ModeloOmp, "responder_imagens", respond)
    turn = voice.converse(settings, db, voice.Place(project_id=pid), b"simulado")
    assert turn["agent"] == "codex" and turn["model"] == router.CODEX and turn["request_id"] is None
    assert calls == [router.CLAUDE, router.CODEX]
    assert voice.history(db, voice.Place(project_id=pid)) == [turn]
    with db.read() as conn:
        assert conn.execute("SELECT count(*) FROM approvals").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM agent_requests").fetchone()[0] == 0
