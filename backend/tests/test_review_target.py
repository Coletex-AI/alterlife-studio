"""R1d — alvo exato da revisão (regra pura `select_review_target`), com envelopes sintéticos (sem banco nem HTTP)."""

from __future__ import annotations

from alterlife.domain.asset_queue import AssetRunView
from alterlife.domain.production import GenerationResultView
from alterlife.production.review_target import ReviewRefusal, ReviewTarget, ReviewTask, select_review_target

SHA1, SHA2, SHA3 = "1" * 64, "2" * 64, "3" * 64


def _task(**extra) -> ReviewTask:
    base = dict(task_id="t1", project_id="p1", run_id="run1", export_id="exp1", export_code="abc123", item_code="B07",
                block_id="blk7", attempt_id="att1")  # fmt: skip
    return ReviewTask(**{**base, **extra})


def _attempt(
    aid: str, state: str = "done", options: list[tuple[str | None, str | None]] | None = None
) -> dict:
    return {"id": aid, "number": 1, "state": state, "state_label": state, "may_have_spent": True, "message": None,
            "stage": None, "settings_seen": None, "updated_at": "t",
            "results": [{"file_name": f"f{i}.mp4", "result_id": rid, "edit_id": None, "file_id": None, "sha256": sha,
                         "width": 720, "height": 1280, "mime": "video/mp4", "history_check": "confere"}
                        for i, (rid, sha) in enumerate(options if options is not None else [("r1", SHA1)])]}  # fmt: skip


def _run(attempts: list[dict] | None = None, items: list[dict] | None = None, **extra) -> AssetRunView:
    item = {"id": "it1", "item_code": "B07", "file_prefix": "AL-abc123-B07", "label": "x", "entity_name": "x",
            "variant_name": None, "block_id": "blk7", "block_position": 7, "references": 4, "state": "finished",
            "status_label": "x", "blocked_reason": None, "attempts": attempts or [_attempt("att1")], "actions": [],
            "recovery": None}  # fmt: skip
    base = {"id": "run1", "project_id": "p1", "export_id": "exp1", "export_code": "abc123", "source": "scene_video",
            "status": "done", "status_label": "x", "pause_reason": None, "max_attempts": 1,
            "expected": {"mode": "Vídeo", "aspect": "9:16", "count": 1, "model": "Omni 1.1 Flash", "duration_s": 10},
            "flow_project": "f", "revision": 3, "items": items if items is not None else [item], "created_at": "t",
            "updated_at": "t"}  # fmt: skip
    return AssetRunView.model_validate({**base, **extra})


def _result(
    rid: str = "r1", sha: str = SHA1, created: str = "2026-10-07T10:00:00Z", **extra
) -> GenerationResultView:
    base = {"id": rid, "project_id": "p1", "media_kind": "video", "original_name": f"{rid}.mp4", "mime_type": "video/mp4",
            "sha256": sha, "size_bytes": 1000, "duration_us": 10_000_000, "width": 720, "height": 1280,
            "has_audio": True, "media_check": "ok", "media_problem": None, "export_id": "exp1",
            "export_code": "abc123", "item_code": "B07", "block_id": "blk7", "block_position": 7, "prompt_id": "pr",
            "prompt_revision": 1, "planned_duration_us": 10_000_000, "duration_delta_us": 0, "association": "matched",
            "association_note": None, "status": "needs_review", "status_label": "a revisar", "stale": False,
            "stale_reason": None, "competing": 1, "revision": 1, "decided_by": None, "decided_at": None,
            "decision_note": None, "created_at": created}  # fmt: skip
    return GenerationResultView.model_validate({**base, **extra})


def _code(out) -> str:
    assert isinstance(out, ReviewRefusal), out
    return out.code


def test_positivo_alvo_exato() -> None:
    out = select_review_target(_task(), _run(), [_result()])
    assert isinstance(out, ReviewTarget) and (out.result_id, out.sha256, out.size_bytes) == ("r1", SHA1, 1000)


def test_resultado_mais_recente_de_outra_tentativa_nao_substitui() -> None:
    attempts = [_attempt("att1", options=[("r1", SHA1)]), _attempt("att2", options=[("r2", SHA2)])]
    results = [_result("r1", SHA1, created="2026-10-07T10:00:00Z"),
               _result("r2", SHA2, created="2026-10-07T11:00:00Z", export_code="abc123")]  # fmt: skip
    newest = max(results, key=lambda r: r.created_at)  # a regra antiga ("mais recente da cena") escolheria r2
    out = select_review_target(_task(attempt_id="att1"), _run(attempts=attempts), results)
    assert newest.id == "r2" and isinstance(out, ReviewTarget) and out.result_id == "r1"


def test_envelope_divergente() -> None:
    assert _code(select_review_target(_task(run_id="outra"), _run(), [_result()])) == "run_divergente"
    assert _code(select_review_target(_task(project_id="p2"), _run(), [_result()])) == "run_divergente"
    assert _code(select_review_target(_task(export_id="exp2"), _run(), [_result()])) == "run_divergente"
    assert _code(select_review_target(_task(export_code="zzz999"), _run(), [_result()])) == "run_divergente"
    assert _code(select_review_target(_task(item_code="B08"), _run(), [_result()])) == "item_ausente"
    assert _code(select_review_target(_task(block_id="blk8"), _run(), [_result()])) == "vinculo_divergente"
    assert _code(select_review_target(_task(), _run(), [_result(media_kind="image")])) == "vinculo_divergente"
    assert _code(select_review_target(_task(), _run(), [_result(item_code="B08")])) == "vinculo_divergente"
    assert _code(select_review_target(_task(), _run(), [_result(export_id="exp9")])) == "vinculo_divergente"


def test_ausencia_ambiguidade_duplicidade() -> None:
    assert (
        _code(select_review_target(_task(), _run(attempts=[_attempt("att1", options=[])]), []))
        == "sem_resultado"
    )
    assert (
        _code(select_review_target(_task(), _run(attempts=[_attempt("att1", options=[(None, SHA1)])]), []))
        == "opcoes_incompletas"
    )
    two = _run(attempts=[_attempt("att1", options=[("r1", SHA1), ("r3", SHA3)])])
    assert _code(select_review_target(_task(), two, [_result(), _result("r3", SHA3)])) == "ambiguo"
    ok = select_review_target(_task(expected_result_id="r3"), two, [_result(), _result("r3", SHA3)])
    assert isinstance(ok, ReviewTarget) and ok.result_id == "r3"
    assert (
        _code(select_review_target(_task(expected_result_id="r9"), two, [_result()])) == "vinculo_divergente"
    )
    half = _run(attempts=[_attempt("att1", options=[("r1", SHA1), (None, None)])])
    assert _code(select_review_target(_task(), half, [_result()])) == "opcoes_incompletas"
    contra = _run(attempts=[_attempt("att1", options=[("r1", SHA1), ("r1", SHA2)])])
    assert _code(select_review_target(_task(), contra, [_result()])) == "resultado_duplicado"
    assert _code(select_review_target(_task(), _run(), [])) == "resultado_ausente"
    assert _code(select_review_target(_task(), _run(), [_result(), _result()])) == "resultado_duplicado"
    dup_att = _run(attempts=[_attempt("att1"), _attempt("att1")])
    assert _code(select_review_target(_task(), dup_att, [_result()])) == "tentativa_duplicada"
    assert _code(select_review_target(_task(attempt_id="att9"), _run(), [_result()])) == "tentativa_ausente"
    assert (
        _code(select_review_target(_task(), _run(attempts=[_attempt("att1", "uncertain")]), [_result()]))
        == "tentativa_nao_concluida"
    )


def test_hashes() -> None:
    assert _code(select_review_target(_task(), _run(), [_result(sha=SHA2)])) == "hash_divergente"
    assert _code(select_review_target(_task(expected_sha256=SHA2), _run(), [_result()])) == "hash_divergente"
    assert _code(select_review_target(_task(expected_sha256="x"), _run(), [_result()])) == "hash_invalido"
    bad = _run(attempts=[_attempt("att1", options=[("r1", "abc")])])
    assert _code(select_review_target(_task(), bad, [_result()])) == "opcoes_incompletas"


def test_fora_de_escopo() -> None:
    assert _code(select_review_target(_task(), _run(source="asset"), [_result()])) == "fora_de_escopo"
    assert _code(select_review_target(_task(), _run(source="scene_image"), [_result()])) == "fora_de_escopo"
    assert _code(select_review_target(_task(mode="conjunto"), _run(), [_result()])) == "fora_de_escopo"
    assert (
        _code(select_review_target(_task(contract_version="r1d/0"), _run(), [_result()])) == "fora_de_escopo"
    )
