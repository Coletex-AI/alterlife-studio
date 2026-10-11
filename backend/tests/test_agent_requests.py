import pytest

from alterlife import agent_requests as requests
from alterlife.domain.errors import InvalidOperation
from alterlife.influencer import profiles
from influencer_apoio import approved_influencer, character, decide, reference, save
from test_mcp_edicao_influencer import call, err, ok


def create(db, entity_id, **extra):
    return requests.create_request(db, requests.RequestCreate(target_id=entity_id, **extra), "Coletex")


def test_cycle_requires_new_draft_and_never_approves(db, store):
    _, eid = character(db, store)
    save(db, store, eid, {})
    request = create(db, eid, instruction="Humor de academia")
    assert request["state"] == "aberto" and request["requested_by"] == "Coletex"
    assert create(db, eid)["id"] == request["id"]
    claimed = requests.claim_request(db, request["id"], "Claude")
    assert claimed["state"] == "em_andamento" and claimed["claimed_by"] == "Claude"
    with pytest.raises(InvalidOperation):
        requests.claim_request(db, request["id"], "Gemini")
    for result in (f"{eid}:1", f"{eid}:99", "outro:1"):
        with pytest.raises(InvalidOperation):
            requests.complete_request(db, request["id"], result, "Claude")
    new = save(db, store, eid, {})
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, request["id"], f"{eid}:2", "Gemini")
    result = requests.complete_request(db, request["id"], f"{eid}:2", "Claude")
    assert result["state"] == "respondido" and result["result_ref"] == f"{eid}:2"
    view = profiles.profile_view(db, store, eid)
    assert view.current == new.current and view.current.status == "draft" and view.approved is None
    assert view.current.decided_by is None


def test_approved_revision_cannot_complete_request(db, store):
    _, eid, refs = approved_influencer(db, store)
    request = create(db, eid)
    requests.claim_request(db, request["id"], "Claude")
    save(db, store, eid, {"master_reference_id": refs["mestra"]})
    decide(db, store, eid, 2)
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, request["id"], f"{eid}:2", "Claude")


@pytest.mark.parametrize("claimed", [False, True])
def test_cancel_and_queue_order(db, store, claimed):
    _, eid = character(db, store)
    first = create(db, eid)
    if claimed:
        requests.claim_request(db, first["id"], "Claude")
    cancelled = requests.cancel_request(db, first["id"])
    assert cancelled["state"] == "cancelado" and cancelled["result_ref"] is None
    with pytest.raises(InvalidOperation):
        requests.claim_request(db, first["id"], "Claude")
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, first["id"], f"{eid}:1", "Claude")
    second = create(db, eid)
    assert [r["id"] for r in requests.list_requests(db, eid)] == [second["id"], first["id"]]


def test_image_request_requires_approved_target_image_and_linked_draft(db, store):
    pid, eid = character(db, store)
    unapproved = reference(db, store, pid, eid, "rascunho", (1, 2, 3), approve=False)
    with pytest.raises(InvalidOperation):
        create(db, eid, type="influencer_appearance", reference_id=unapproved)
    ref = reference(db, store, pid, eid, "aprovada", (3, 2, 1))
    request = create(db, eid, type="influencer_appearance", reference_id=ref)
    assert create(db, eid, type="influencer_appearance", reference_id=ref)["id"] == request["id"]
    requests.claim_request(db, request["id"], "Gemini")
    save(db, store, eid, {})
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, request["id"], f"{eid}:1", "Gemini")
    save(db, store, eid, {"master_reference_id": ref})
    assert requests.complete_request(db, request["id"], f"{eid}:2", "Gemini")["state"] == "respondido"


def test_mcp_claim_propose_complete(settings, db, store):
    _, eid = character(db, store)
    request = create(db, eid)
    def tool(name, **args):
        return call(settings, db, store, name, args)
    ok(tool("claim_agent_request", request_id=request["id"], agent="Claude"))
    assert "request_result_invalid" in err(tool("complete_agent_request", request_id=request["id"], result_ref=f"{eid}:1", agent="Claude"))
    view = profiles.profile_view(db, store, eid)
    proposed = ok(tool("propose_influencer_profile", entity_id=eid, agent="Claude", expected_revision=0,
                       fields={"adult_age": "30 anos", "persona": "Professor"},
                       look={"variant_id": None, "master_reference_id": None, "views": []},
                       sources_read=[
                           {"kind": "identidade", "ref_id": eid, "revision": view.options.entity_revision,
                            "state": view.options.entity_state, "decision_id": view.options.entity_decision_id}]))
    assert proposed["status"] == "draft"
    completed = ok(tool("complete_agent_request", request_id=request["id"], result_ref=f"{eid}:1", agent="Claude"))
    assert completed["state"] == "respondido"
    assert profiles.profile_view(db, store, eid).approved is None
