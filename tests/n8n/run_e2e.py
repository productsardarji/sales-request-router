"""Run the real n8n workflow end to end, against a mock Claude API, in a throwaway n8n home folder.

    N8N="node /path/to/node_modules/n8n/bin/n8n" python tests/n8n/run_e2e.py

Needs n8n installed (npm install n8n; it wants Node 24 or newer). Not part of `pytest`, because n8n is a big
install. What it checks: the workflow imports, runs from "Try it by hand", sends both Claude calls in the expected
shape, splits the sample message into a pricing ask for deal desk and a security ask for the security team,
holds back the security draft (the mock puts a wrong year in it), and, with the API out of reach,
still hands the message to sales ops.
"""
import json
import os
import shlex
import sqlite3
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
N8N = shlex.split(os.environ.get("N8N", "n8n"))
PORT = 8787


def unflat(text):
    """Decode n8n's execution data (the 'flatted' format: a list where strings in objects point at other entries)."""
    items = json.loads(text)
    memo = {}

    def rev(i):
        if i in memo:
            return memo[i]
        v = items[i]
        if isinstance(v, list):
            out = []
            memo[i] = out
            out.extend(rev(int(x)) if isinstance(x, str) else x for x in v)
            return out
        if isinstance(v, dict):
            out = {}
            memo[i] = out
            for k, x in v.items():
                out[k] = rev(int(x)) if isinstance(x, str) else x
            return out
        return v
    return rev(0)


def n8n(home, *args):
    env = dict(os.environ, N8N_USER_FOLDER=home, N8N_RUNNERS_ENABLED="true", N8N_LOG_LEVEL="warn")
    return subprocess.run(N8N + list(args), env=env, capture_output=True, text=True, timeout=600)


def execute(home, wf_id):
    r = n8n(home, "execute", f"--id={wf_id}")
    db = sqlite3.connect(os.path.join(home, ".n8n", "database.sqlite"))
    status = db.execute("SELECT status FROM execution_entity WHERE workflowId = ? ORDER BY id DESC LIMIT 1", (wf_id,)).fetchone()
    data = unflat(db.execute("SELECT d.data FROM execution_data d JOIN execution_entity e ON e.id = d.executionId "
                             "WHERE e.workflowId = ? ORDER BY e.id DESC LIMIT 1", (wf_id,)).fetchone()[0])
    try:
        rep = data["resultData"]["runData"]["What the rep sees"][0]["data"]["main"][0][0]["json"]
    except (KeyError, IndexError, TypeError):
        rep = {}
    return status[0] if status else None, rep, r


def main():
    home = tempfile.mkdtemp(prefix="srr_n8n_")
    log = os.path.join(home, "mock.log")
    mock = subprocess.Popen([sys.executable, os.path.join(HERE, "mock_claude.py"), str(PORT), log])
    try:
        time.sleep(1)
        cred = [{"id": "srrTestKey000001", "name": "Claude API key (test)", "type": "httpHeaderAuth",
                 "data": {"name": "x-api-key", "value": "test-key"}}]
        with open(os.path.join(home, "cred.json"), "w") as f:
            json.dump(cred, f)
        with open(os.path.join(ROOT, "n8n", "sales-request-router.json")) as f:
            wf = json.load(f)
        wf["id"] = "srrE2eTest000001"
        for node in wf["nodes"]:
            if node["name"] == "Settings":
                node["parameters"]["jsCode"] = node["parameters"]["jsCode"].replace(
                    "https://api.anthropic.com/v1/messages", f"http://127.0.0.1:{PORT}/v1/messages")
            if node["name"] in ("Sort with Claude", "Draft with Claude"):
                node["credentials"] = {"httpHeaderAuth": {"id": cred[0]["id"], "name": cred[0]["name"]}}
        with open(os.path.join(home, "wf.json"), "w") as f:
            json.dump(wf, f)
        for args in (("import:credentials", f"--input={home}/cred.json"), ("import:workflow", f"--input={home}/wf.json")):
            r = n8n(home, *args)
            assert r.returncode == 0, r.stdout + r.stderr
        status, rep, r = execute(home, wf["id"])
        out = json.dumps(rep, indent=1)
        with open(os.path.join(ROOT, "n8n", "sample_run.json"), "w") as f:
            f.write(out + "\n")
        checks = []
        calls = [json.loads(l) for l in open(log)] if os.path.exists(log) else []
        checks.append(("workflow ran to the end", status == "success", f"status {status}"))
        checks.append(("one sort call and one draft call per ask", [c["kind"] for c in calls] == ["sort", "draft:pricing", "draft:security"], str([c['kind'] for c in calls])))
        checks.append(("every call had the key, the API version and structured output", all(not c["problems"] for c in calls), str([c['problems'] for c in calls])))
        checks.append(("pricing ask goes to deal desk (Ana G.), high priority", '"owner": "Ana G."' in out and '"priority": "high"' in out, ""))
        checks.append(("security ask goes to the security team (Lena Q.)", '"owner": "Lena Q."' in out, ""))
        checks.append(("the pricing draft passes the grounding check", '"draft_for_owner": "yes"' in out, ""))
        checks.append(("the security draft with the wrong year is held back", out.count('"draft_for_owner": "no"') == 1, ""))
        # Same workflow with the Claude API out of reach: the message must still reach someone (sales ops).
        down = json.loads(json.dumps(wf))
        down["id"] = "srrE2eTestDown01"
        down["name"] = "Sales request router (API down)"
        for node in down["nodes"]:
            if node["name"] == "Settings":
                node["parameters"]["jsCode"] = node["parameters"]["jsCode"].replace(f":{PORT}/", ":8799/")
        with open(os.path.join(home, "wf_down.json"), "w") as f:
            json.dump(down, f)
        n8n(home, "import:workflow", f"--input={home}/wf_down.json")
        s2, rep2, _ = execute(home, down["id"])
        asks2 = rep2.get("asks", [])
        checks.append(("with the API down, the message still goes to sales ops as one ask, no draft",
                       s2 == "success" and len(asks2) == 1 and asks2[0]["owner"] == "Dana K." and asks2[0]["draft_for_owner"] == "no",
                       json.dumps(asks2)))
        bad = 0
        for name, ok, detail in checks:
            print(("pass  " if ok else "FAIL  ") + name + (f"  ({detail})" if detail and not ok else ""))
            bad += not ok
        if bad:
            print(out[-3000:], r.stderr[-3000:])
        else:
            print(out)
        print(f"{len(checks) - bad}/{len(checks)} n8n end-to-end checks pass")
        return 1 if bad else 0
    finally:
        mock.terminate()


if __name__ == "__main__":
    sys.exit(main())
