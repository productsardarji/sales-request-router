"""A stand-in for the Claude Messages API, for running the n8n workflow end to end with no key and no cost.
It checks each request has the shape the workflow promises (model, structured output, the right prompt), logs it,
and answers with a fixed reply. Run by tests/n8n/run_e2e.py."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

LOG = sys.argv[2] if len(sys.argv) > 2 else "/tmp/mock_claude.log"
SORT = {"asks": [{"category": "pricing", "ask_text": "Copperline wants 15% off to sign this month"},
                 {"category": "security", "ask_text": "their IT needs our SOC 2 report before Friday"}],
        "account_mention": "Copperline"}
DRAFTS = {  # the security draft has a wrong year, so the workflow's grounding check should hold it back
    "pricing": {"draft": "You can give up to 10% yourself. 15% needs deal desk approval, usually the same day [K02].", "cited": ["K02"], "answered": True},
    "security": {"draft": "Our SOC 2 Type II report covers the period ending June 30, 2025 [K05].", "cited": ["K05"], "answered": True},
}


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        problems = []
        if self.headers.get("x-api-key") != "test-key":
            problems.append("missing x-api-key")
        if self.headers.get("anthropic-version") != "2023-06-01":
            problems.append("missing anthropic-version")
        if body.get("output_config", {}).get("format", {}).get("type") != "json_schema":
            problems.append("no structured output")
        system = body["system"] if isinstance(body["system"], str) else body["system"][0]["text"]
        if system.startswith("You sort requests"):
            reply, kind = SORT, "sort"
        else:
            cat = body["messages"][0]["content"].split('category="')[1].split('"')[0]
            reply, kind = DRAFTS.get(cat, {"draft": "", "cited": [], "answered": False}), "draft:" + cat
        with open(LOG, "a") as f:
            f.write(json.dumps({"kind": kind, "model": body.get("model"), "problems": problems}) + "\n")
        out = {"id": "msg_test", "type": "message", "role": "assistant", "model": body.get("model"),
               "stop_reason": "end_turn" if not problems else "refusal",
               "content": [{"type": "text", "text": json.dumps(reply)}], "usage": {"input_tokens": 10, "output_tokens": 10}}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
