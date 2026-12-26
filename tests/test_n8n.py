import json
import os
import claude
import build_n8n
from conftest import run_js, ROOT

WF = json.load(open(os.path.join(ROOT, "n8n", "sales-request-router.json")))


def test_workflow_file_is_up_to_date():
    assert WF == json.loads(json.dumps(build_n8n.build(), ensure_ascii=False)), "run python tools/build_n8n.py"


def test_every_connection_points_at_a_node_and_nothing_is_left_hanging():
    names = {n["name"] for n in WF["nodes"]}
    targets = {c["node"] for v in WF["connections"].values() for out in v["main"] for c in out}
    assert targets <= names and set(WF["connections"]) <= names
    assert names - targets == {"Request in", "Try it by hand"}        # only the two triggers have no input


def test_no_secrets_or_credential_ids_in_the_export():
    text = json.dumps(WF)
    assert "credentials" not in text and "sk-ant" not in text


def test_prompts_match_the_python_ones():
    code = {n["name"]: n["parameters"].get("jsCode", "") for n in WF["nodes"]}
    assert json.dumps(claude.prompt("sort"), ensure_ascii=False) in code["Normalize"]
    assert json.dumps(claude.prompt("draft"), ensure_ascii=False) in code["Route"]


def test_claude_nodes_send_the_documented_request():
    for name in ("Sort with Claude", "Draft with Claude"):
        n = next(x for x in WF["nodes"] if x["name"] == name)
        heads = {h["name"]: h["value"] for h in n["parameters"]["headerParameters"]["parameters"]}
        assert heads["anthropic-version"] == "2023-06-01" and n["onError"] == "continueRegularOutput"


def test_read_sort_merges_and_falls_back():
    req = {"request_id": "X", "text": "hi", "rep_id": "R01", "sort_body": {}}
    good = {"stop_reason": "end_turn", "content": [{"type": "text", "text": json.dumps({"asks": [
        {"category": "technical", "ask_text": "api limits"}, {"category": "technical", "ask_text": "webhooks"},
        {"category": "nonsense", "ask_text": "x"}], "account_mention": ""})}]}
    out = run_js("Read the sort", input=[good], others={"Normalize": [req]})
    assert [(o["category"], o["ask_text"]) for o in out] == [("technical", "api limits / webhooks")]
    for bad in ({"error": {"message": "timeout"}}, {"stop_reason": "refusal", "content": []}):
        out = run_js("Read the sort", input=[bad], others={"Normalize": [req]})
        assert [(o["category"], o["sorted_by"]) for o in out] == [("other", "fallback")]


def test_route_in_n8n_matches_router_sql(golden):
    rows, df = golden
    v2 = df[df.version == "v2"].sort_values(["request_id", "ask_no"])
    reqs = {r["request_id"]: r for r in rows}
    items = [dict(request_id=r.request_id, received_at=reqs[r.request_id]["received_at"], rep_id=r.rep_id,
                  text=reqs[r.request_id]["text"], account_hint=reqs[r.request_id]["account_hint"],
                  ask_no=int(r.ask_no), category=r.category, ask_text=r.ask_text, _settings={"model": "m"})
             for r in v2.itertuples()]
    out = run_js("Route", input=items)
    assert len(out) == len(items)
    for o, r in zip(out, v2.itertuples()):
        assert (o["queue"], o["priority"], o["sla_hours"], o["account_id"], o["needs_account"]) == \
               (r.queue, r.priority, int(r.sla_hours), r.account_id if isinstance(r.account_id, str) else None,
                bool(r.needs_account)), r.request_id
