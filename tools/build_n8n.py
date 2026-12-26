"""Build the importable n8n workflow, n8n/sales-request-router.json, from the code in n8n/code/ and the same data
files the Python router uses (routing rules, owners, answer-by times, accounts, knowledge base, prompts).

    python tools/build_n8n.py

Edit the CSVs or n8n/code/*.js, then rebuild; don't edit the JSON by hand. tests/test_n8n.py checks the JSON is
up to date and that its routing matches router/router.sql.
"""
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "router"))
import claude  # noqa: E402  (prompts and schemas)

DATA = os.path.join(ROOT, "data")
CODE = os.path.join(ROOT, "n8n", "code")
OUT = os.path.join(ROOT, "n8n", "sales-request-router.json")


def rows(name):
    with open(os.path.join(DATA, name), newline="") as f:
        return list(csv.DictReader(f))


def consts():
    s = {r["setting"]: float(r["value"]) for r in rows("settings.csv")}
    return {
        "SORT_PROMPT": claude.prompt("sort"), "SORT_SCHEMA": claude.SORT_SCHEMA,
        "DRAFT_PROMPT": claude.prompt("draft"), "DRAFT_SCHEMA": claude.DRAFT_SCHEMA,
        "ACCOUNTS": [{k: a[k] for k in ("account_id", "name", "short_name", "segment", "region", "opp_stage", "opp_close_date")} for a in rows("accounts.csv")],
        "REPS": [{k: r[k] for k in ("rep_id", "region", "team")} for r in rows("reps.csv")],
        "RULES": rows("routing_rules.csv"), "OWNERS": rows("owners.csv"), "SLA": rows("sla.csv"),
        "SETTINGS_DATA": {"close_window_days": int(s["close_window_days"]), "dedupe_hours": int(s["dedupe_hours"])},
        "KB": [{k: a[k] for k in ("article_id", "title", "body")} for a in rows("kb_articles.csv")],
    }


NEEDS = {  # which constants each Code node gets, written as JS at the top of the node
    "normalize": ["SORT_PROMPT", "SORT_SCHEMA"],
    "route": ["ACCOUNTS", "REPS", "RULES", "OWNERS", "SLA", "SETTINGS_DATA", "KB", "DRAFT_PROMPT", "DRAFT_SCHEMA"],
    "check_draft": ["KB"],
}


def js(name):
    with open(os.path.join(CODE, f"{name}.js")) as f:
        body = f.read()
    c = consts()
    head = "".join(f"const {k} = {json.dumps(c[k], ensure_ascii=False)};\n" for k in NEEDS.get(name, []))
    if head:
        head = "// Data below is built from data/*.csv and router/prompts/ by tools/build_n8n.py.\n" + head + "\n"
    return head + body


def code_node(name, title, x, y):
    return {"parameters": {"jsCode": js(name)}, "id": f"srr-{name}", "name": title,
            "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [x, y]}


def claude_node(name, title, body_field, x, y, notes):
    return {"parameters": {
                "method": "POST", "url": "={{ $json._settings.claude_url }}",
                "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
                "sendHeaders": True,
                "headerParameters": {"parameters": [{"name": "anthropic-version", "value": "2023-06-01"},
                                                    {"name": "anthropic-beta", "value": "server-side-fallback-2026-07-01"}]},
                "sendBody": True, "specifyBody": "json",
                "jsonBody": "={{ JSON.stringify($json." + body_field + ") }}",
                "options": {"timeout": 60000}},
            "id": f"srr-{name}", "name": title, "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2,
            "position": [x, y], "onError": "continueRegularOutput", "notes": notes, "notesInFlow": True}


def build():
    nodes = [
        {"parameters": {"httpMethod": "POST", "path": "sales-request", "responseMode": "responseNode", "options": {}},
         "id": "srr-webhook", "name": "Request in", "type": "n8n-nodes-base.webhook", "typeVersion": 2,
         "position": [0, 0], "webhookId": "sales-request-router",
         "notes": "POST JSON: text, rep_id, channel, optional account_id. A Slack app or an email rule can post here too.",
         "notesInFlow": True},
        {"parameters": {}, "id": "srr-manual", "name": "Try it by hand", "type": "n8n-nodes-base.manualTrigger",
         "typeVersion": 1, "position": [0, 220]},
        code_node("sample_request", "Sample request", 220, 220),
        code_node("settings", "Settings", 440, 0),
        code_node("normalize", "Normalize", 660, 0),
        claude_node("sort", "Sort with Claude", "sort_body", 880, 0, "Splits the message into asks and names a category for each"),
        code_node("read_sort", "Read the sort", 1100, 0),
        code_node("route", "Route", 1320, 0),
        claude_node("draft", "Draft with Claude", "draft_body", 1540, 0, "First answer from the knowledge base, for the owner only"),
        code_node("check_draft", "Check the draft", 1760, 0),
        {"parameters": {"method": "POST", "url": "={{ $json._settings.slack_webhook_url }}", "sendBody": True,
                        "specifyBody": "json", "jsonBody": "={{ JSON.stringify({ text: $json.slack_text }) }}", "options": {}},
         "id": "srr-slack", "name": "Tell the owner", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2,
         "position": [1980, 0], "disabled": True, "onError": "continueRegularOutput",
         "notes": "Turn on after setting slack_webhook_url in Settings", "notesInFlow": True},
        {"parameters": {"method": "POST", "url": "={{ $json._settings.hubspot_notes_url }}",
                        "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
                        "sendBody": True, "specifyBody": "json",
                        "jsonBody": "={{ JSON.stringify({ properties: { hs_timestamp: new Date().toISOString(), hs_note_body: $json.slack_text } }) }}",
                        "options": {}},
         "id": "srr-crm", "name": "Log it in the CRM", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2,
         "position": [2200, 0], "disabled": True, "onError": "continueRegularOutput",
         "notes": "Turn on after adding a HubSpot private app token (Authorization: Bearer ...)", "notesInFlow": True},
        code_node("reply", "What the rep sees", 2420, 0),
        {"parameters": {"respondWith": "allIncomingItems", "options": {}}, "id": "srr-respond", "name": "Answer the form",
         "type": "n8n-nodes-base.respondToWebhook", "typeVersion": 1.1, "position": [2640, 0]},
    ]
    chain = ["Settings", "Normalize", "Sort with Claude", "Read the sort", "Route", "Draft with Claude",
             "Check the draft", "Tell the owner", "Log it in the CRM", "What the rep sees", "Answer the form"]
    conn = {a: {"main": [[{"node": b, "type": "main", "index": 0}]]} for a, b in zip(chain, chain[1:])}
    conn["Request in"] = {"main": [[{"node": "Settings", "type": "main", "index": 0}]]}
    conn["Try it by hand"] = {"main": [[{"node": "Sample request", "type": "main", "index": 0}]]}
    conn["Sample request"] = {"main": [[{"node": "Settings", "type": "main", "index": 0}]]}
    return {"name": "Sales request router", "nodes": nodes, "connections": conn, "active": False,
            "settings": {"executionOrder": "v1"}, "pinData": {},
            "meta": {"templateCredsSetupCompleted": False}, "tags": []}


def main():
    wf = build()
    with open(OUT, "w") as f:
        json.dump(wf, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({len(wf['nodes'])} nodes)")


if __name__ == "__main__":
    main()
