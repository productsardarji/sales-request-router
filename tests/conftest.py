import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in ("router", "sim", "evals", "metrics", "tools"):
    sys.path.insert(0, os.path.join(ROOT, p))

import run as router  # noqa: E402


def route_rows(rows):
    con = router.connect()
    router.load_requests(con, rows)
    return con, router.run_router(con)


def one(text, rep="R01", account="", when="2026-10-07 10:00:00"):
    return [dict(request_id="T1", received_at=when, channel="slack", rep_id=rep, text=text, account_hint=account)]


@pytest.fixture(scope="session")
def golden():
    rows = router.read_csv(os.path.join(ROOT, "evals", "golden_requests.csv"))
    for r in rows:
        r["request_id"] = r.pop("id")
    con, df = route_rows(rows)
    return rows, df


def run_js(node, input=None, others=None, append=None):
    msg = json.dumps({"node": node, "input": input or [], "others": others or {}, "append": append})
    r = subprocess.run(["node", os.path.join(ROOT, "tests", "n8n", "run_code.js")], input=msg,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)
