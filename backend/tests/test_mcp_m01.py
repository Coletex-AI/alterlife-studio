"""M01: consumidor MCP em processo, mídias locais; não usa Flow/modelo/banco real."""

from __future__ import annotations

import asyncio
import base64
import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.jobs.worker import Worker
from alterlife.library import asset_prompts
from alterlife.mcp.server import build_server
from alterlife.production import flow
from alterlife.timeline.jobs import AssemblyHandlers
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import blocos, clipe, importar, obra
from obra_autoral_apoio import cena
from test_biblioteca import png
from test_mcp_edicao_influencer import err, ok

pytestmark = needs_ffmpeg
AGENT = "Codex ensaio M01"


def mundo(settings, db, store, tmp_path):
    client = TestClient(create_app(settings), base_url="http://127.0.0.1:18841")
    e = obra(
        db, store, lambda e: [cena(e, "A", 3, [("Oi.", 0.5, 1.5)]), cena(e, "B", 4, [("Tchau.", 0.5, 1.5)])]
    )
    b = blocos(db, e.project_id)
    a = importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "a", 3, [(0.5, 1.5)]))
    z = importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "b", 3, "ruido"))
    return client, e, b, a, z


def _delegar(client, project_id, agent=AGENT, types=("montagem",)):
    r = client.post("/api/autonomia", json={
        "project_id": project_id, "scope_kind": "project", "agent": agent, "decision_types": list(types),
        "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
    })  # fmt: skip
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_jornada_mcp_corte_previa_aprovacao_humana_final(settings, db, store, tmp_path):
    client, e, b, _a, _z = mundo(settings, db, store, tmp_path)
    worker = Worker(db, AssemblyHandlers(db, store, settings).as_dict(), lease_s=60)
    delegation = _delegar(client, e.project_id)

    async def go():
        async with Client(build_server(settings, db, store)) as mcp:

            async def call(name, **args):
                return await mcp.call_tool(name, args)

            async def read():
                return ok(await call("get_assembly", project_id=e.project_id))["timeline"]

            t = await read()
            # Um snapshot inexistente e um argumento de aprovação não liberam exportação.
            body = {"expected_snapshot_sha256": t["snapshots"]["adaptation"]}
            denied = await call(
                "start_assembly_final_mp4", project_id=e.project_id, agent=AGENT, request=body
            )
            assert denied.is_error
            extra = await call(
                "start_assembly_preview",
                project_id=e.project_id,
                agent=AGENT,
                request={"audio_mode": "adaptation", "approve": True},
            )
            assert "approve" in err(extra)
            # Conferência de corte + ganho, depois gravação com a impressão exata.
            bid = b["c01"]["id"]
            check = ok(
                await call(
                    "check_clip_edit",
                    project_id=e.project_id,
                    block_id=bid,
                    source_in_us=100_000,
                    source_out_us=2_900_000,
                    gain_db=-3,
                )
            )["check"]
            assert check["ok"]
            edit = {
                "source_in_us": 100_000,
                "source_out_us": 2_900_000,
                "gain_db": -3,
                "expected_timeline_sha256": check["timeline_sha256"],
                "expected_proposal_sha256": check["proposal_sha256"],
                "base_edit_id": check["base_edit_id"],
                "acknowledged_risks": [r["key"] for r in check["risks"]],
                "note": "Corte conferido no ensaio.",
            }
            edited = ok(
                await call(
                    "propose_clip_edit", project_id=e.project_id, block_id=bid, agent=AGENT, request=edit,
                    delegation_id=delegation,
                )
            )
            first = next(c for c in edited["clips"] if c["block_id"] == bid)
            assert first["edit"]["actor_kind"] == "agent" and first["gain_db"] == -3
            assert "[revision_conflict]" in err(
                await call(
                    "propose_clip_edit", project_id=e.project_id, block_id=bid, agent=AGENT, request=edit,
                    delegation_id=delegation,
                )
            )
            for kind in ("fill_freeze", "speech_checked"):
                t = await read()
                ok(
                    await call(
                        "propose_assembly_block",
                        project_id=e.project_id,
                        block_id=b["c02"]["id"],
                        agent=AGENT,
                        delegation_id=delegation,
                        request={
                            "kind": kind,
                            "note": "Ouvido no ensaio local.",
                            "expected_timeline_sha256": t["timeline_sha256"],
                        },
                    )
                )
            preview = ok(
                await call(
                    "start_assembly_preview",
                    project_id=e.project_id,
                    agent=AGENT,
                    request={"audio_mode": "adaptation", "normalize_audio": False},
                )
            )
            assert worker.run_once() == preview["job_id"]
            job = ok(await call("get_job", job_id=preview["job_id"]))
            assert job["status"] == "succeeded", job["message"]
            t = await read()
            previews = [o for o in t["outputs"] if o["kind"] == "preview"]
            assert previews[0]["current"]
            # Uma marcação feita por agente na REST não substitui a decisão humana exigida pelo MCP.
            from alterlife.domain.assembly import FinalizeRequest
            from alterlife.timeline.outputs import finalize

            finalize(
                db,
                store,
                e.project_id,
                FinalizeRequest(
                    expected_timeline_sha256=t["timeline_sha256"],
                    audio_mode="adaptation",
                    acknowledged_junctions=[j["key"] for j in t["new_junctions"]],
                ),
                AGENT,
                "agent",
            )
            refused = await call(
                "start_assembly_final_mp4",
                project_id=e.project_id,
                agent=AGENT,
                request={
                    "expected_snapshot_sha256": t["snapshots"]["adaptation"],
                    "audio_mode": "adaptation",
                },
            )
            assert "[human_final_required]" in err(refused)
            # Única ação humana; não existe ferramenta MCP de marcação final.
            r = client.post(
                f"/api/projects/{e.project_id}/assembly/final",
                json={
                    "expected_timeline_sha256": t["timeline_sha256"],
                    "acknowledged_junctions": [j["key"] for j in t["new_junctions"]],
                    "audio_mode": "adaptation",
                },
            )
            assert r.status_code == 201, r.text
            final = ok(
                await call(
                    "start_assembly_final_mp4",
                    project_id=e.project_id,
                    agent=AGENT,
                    request={
                        "expected_snapshot_sha256": t["snapshots"]["adaptation"],
                        "audio_mode": "adaptation",
                        "normalize_audio": False,
                    },
                )
            )
            assert worker.run_once() == final["job_id"]
            job = ok(await call("get_job", job_id=final["job_id"]))
            assert job["status"] == "succeeded"
            t = await read()
            out = next(o for o in t["outputs"] if o["kind"] == "final_mp4")
            assert out["current"] and out["actor_kind"] == "agent"
            assert out["measured"]["video_us"] == pytest.approx(6_800_000, abs=100_000)

    asyncio.run(go())


def test_decisao_de_montagem_pelo_mcp_exige_delegacao_de_montagem(settings, db, store, tmp_path):
    client, e, b, _a, _z = mundo(settings, db, store, tmp_path)
    pid, bid = e.project_id, b["c01"]["id"]
    revoked = _delegar(client, pid)
    assert client.post(f"/api/autonomia/{revoked}/revogar").status_code == 200
    denied = {
        "sem delegação": None,
        "outro tipo": _delegar(client, pid, types=("prompt_cena",)),
        "outro agente": _delegar(client, pid, agent="Outro agente"),
        "revogada": revoked,
    }

    async def go():
        async with Client(build_server(settings, db, store)) as mcp:
            t = ok(await mcp.call_tool("get_assembly", {"project_id": pid}))["timeline"]
            check = ok(await mcp.call_tool("check_clip_edit", {"project_id": pid, "block_id": bid, "gain_db": -3}))["check"]
            edit = {"gain_db": -3, "expected_timeline_sha256": check["timeline_sha256"],
                    "expected_proposal_sha256": check["proposal_sha256"], "base_edit_id": check["base_edit_id"],
                    "acknowledged_risks": [r["key"] for r in check["risks"]], "note": "Ganho conferido."}  # fmt: skip
            block = {"kind": "speech_checked", "note": "Ouvido.", "expected_timeline_sha256": t["timeline_sha256"]}
            for why, key in denied.items():
                extra = {"delegation_id": key} if key else {}
                for tool, request in (("propose_clip_edit", edit), ("propose_assembly_block", block)):
                    args = {"project_id": pid, "block_id": bid, "agent": AGENT, "request": request, **extra}
                    assert "[delegation_denied]" in err(await mcp.call_tool(tool, args)), (why, tool)
            after = ok(await mcp.call_tool("get_assembly", {"project_id": pid}))["timeline"]
            assert after["timeline_sha256"] == t["timeline_sha256"]
            assert next(c for c in after["clips"] if c["block_id"] == bid)["edit"] is None
            # Com a delegação certa, o mesmo ajuste grava; o resumo do dia separa recusas e o corte do agente.
            granted = _delegar(client, pid)
            done = ok(await mcp.call_tool("propose_clip_edit", {"project_id": pid, "block_id": bid, "agent": AGENT,
                                                               "request": edit, "delegation_id": granted}))  # fmt: skip
            assert next(c for c in done["clips"] if c["block_id"] == bid)["edit"]["actor_kind"] == "agent"

    asyncio.run(go())
    summary = client.get("/api/autonomia/resumo").json()
    kinds = [(i["decision_type"], i["outcome"]) for i in summary["items"]]
    assert kinds.count(("montagem_corte", "approved")) == 1
    assert summary["counts"]["refused"] == 6  # duas ferramentas × três delegações existentes recusadas
    cut = next(i for i in summary["items"] if i["outcome"] == "approved")
    undo = client.post(f"/api/autonomia/decisoes/{cut['id']}/desfazer")
    assert undo.status_code == 422 and undo.json()["detail"]["code"] == "undo_in_assembly", undo.text



def test_resultado_quadros_proposta_sem_decisao_e_evidencia_local(settings, db, store, tmp_path):
    _client, e, b, a, z = mundo(settings, db, store, tmp_path)
    server = build_server(settings, db, store)

    async def go():
        async with Client(server) as mcp:
            listed = ok(
                await mcp.call_tool(
                    "list_flow_results", {"project_id": e.project_id, "block_id": b["c01"]["id"]}
                )
            )
            assert {r["id"] for r in listed["results"] if r["media_kind"] == "video"} == {a["id"]}
            bad = await mcp.call_tool(
                "get_flow_result_frame", {"result_id": a["id"], "time_us": a["duration_us"]}
            )
            assert "[frame_out_of_range]" in err(bad)
            frame = await mcp.call_tool("get_flow_result_frame", {"result_id": a["id"], "time_us": 1_000_000})
            assert not frame.is_error
            assert base64.b64decode(frame.content[0].data).startswith(b"\x89PNG")
            evidence = json.loads(frame.content[1].text)
            request = {
                "expected_revision": a["revision"],
                "recommendation": "accept",
                "rationale": "Quadro local conferido.",
                "frames_viewed": [evidence["evidence_id"]],
            }
            proposal = ok(
                await mcp.call_tool(
                    "propose_flow_result_review", {"result_id": a["id"], "agent": AGENT, "request": request}
                )
            )
            assert proposal["frames_viewed"][0]["result_sha256"] == a["sha256"]
            assert flow.get_result(db, a["id"]).revision == a["revision"]
            assert flow.get_result(db, a["id"]).status == a["status"]
            other = {**request, "expected_revision": z["revision"]}
            assert "[frame_not_received]" in err(
                await mcp.call_tool(
                    "propose_flow_result_review", {"result_id": z["id"], "agent": AGENT, "request": other}
                )
            )
            request["expected_revision"] += 1
            assert "[revision_conflict]" in err(
                await mcp.call_tool(
                    "propose_flow_result_review", {"result_id": a["id"], "agent": AGENT, "request": request}
                )
            )
            request["expected_revision"] -= 1
            async with Client(build_server(settings, db, store)) as another:
                assert "[frame_not_received]" in err(
                    await another.call_tool(
                        "propose_flow_result_review",
                        {"result_id": a["id"], "agent": AGENT, "request": request},
                    )
                )
            listed = ok(
                await mcp.call_tool(
                    "list_flow_results", {"project_id": e.project_id, "block_id": b["c01"]["id"]}
                )
            )
            assert next(r for r in listed["results"] if r["id"] == a["id"])["proposals"][0]["current"] is True
            changed = _client.post(
                f"/api/flow-results/{a['id']}/decision",
                json={"expected_revision": a["revision"], "decision": "rejected", "note": "Teste."},
            )
            assert changed.status_code == 200, changed.text
            request["expected_revision"] = changed.json()["revision"]
            assert "[stale_evidence]" in err(
                await mcp.call_tool(
                    "propose_flow_result_review", {"result_id": a["id"], "agent": AGENT, "request": request}
                )
            )
            stale = ok(await mcp.call_tool("list_flow_results", {"project_id": e.project_id}))
            assert next(r for r in stale["results"] if r["id"] == a["id"])["proposals"][0]["current"] is False
            path, _ = flow.result_file(db, store, a["id"])
            path.write_bytes(b"alterado")
            assert "[file_changed]" in err(
                await mcp.call_tool("get_flow_result_frame", {"result_id": a["id"]})
            )

    asyncio.run(go())


def test_pacotes_mcp_e_imagens_da_biblioteca_sem_aprovacao_ou_fila(settings, db, store, tmp_path):
    _client, e, b, _a, _z = mundo(settings, db, store, tmp_path)

    async def go():
        async with Client(build_server(settings, db, store)) as mcp:
            scene = ok(
                await mcp.call_tool(
                    "create_flow_package",
                    {
                        "project_id": e.project_id,
                        "agent": AGENT,
                        "request": {"media_kind": "image", "frame": "inicio", "block_ids": [b["c01"]["id"]]},
                    },
                )
            )
            assert [i["block_id"] for i in scene["items"]] == [b["c01"]["id"]]
            pack = ok(
                await mcp.call_tool(
                    "create_flow_asset_package",
                    {
                        "project_id": e.project_id,
                        "agent": AGENT,
                        "request": {
                            "art_direction": "Animação 3D cinematográfica.",
                            "items": [{"entity_id": e.ids["melancia"]}],
                        },
                    },
                )
            )
            image = png(768, 1376, (100, 200, 30))
            imported = asset_prompts.import_asset_result(
                db, store, e.project_id, image, pack["items"][0]["file_prefix"] + "_tentativa1.png", "Ensaio"
            )
            result = asset_prompts.get_asset_result(db, store, imported.result_id)
            got = await mcp.call_tool("get_flow_result_frame", {"result_id": result.id, "source": "library"})
            assert not got.is_error
            assert base64.b64decode(got.content[0].data) == image
            evidence = json.loads(got.content[1].text)
            ok(
                await mcp.call_tool(
                    "propose_flow_result_review",
                    {
                        "result_id": result.id,
                        "agent": AGENT,
                        "source": "library",
                        "request": {
                            "expected_revision": result.reference_revision,
                            "recommendation": "redo",
                            "rationale": "Cor divergente; só parecer de ensaio.",
                            "frames_viewed": [evidence["evidence_id"]],
                        },
                    },
                )
            )
            after = asset_prompts.get_asset_result(db, store, result.id)
            assert (
                after.stages.review.status == "pendente"
                and after.reference_revision == result.reference_revision
            )
            listed = ok(await mcp.call_tool("list_flow_results", {"project_id": e.project_id}))
            assert listed["asset_results"][0]["proposals"][0]["recommendation"] == "redo"
            assert ok(await mcp.call_tool("list_flow_packages", {"project_id": e.project_id}))["runs"] == []

    asyncio.run(go())
