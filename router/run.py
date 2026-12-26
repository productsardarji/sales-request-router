"""Run the sales request router on a file of requests, or on one message.

    python router/run.py --text "copperline wants 15% off and their IT needs our SOC 2"        # one message, v2
    python router/run.py --text "..." --rep R13 --version v1                                    # see what v1 did
    python router/run.py --file data/requests.csv --out /tmp/routed.csv                          # a whole file
    python router/run.py --text "..." --live                                                     # sort with the Claude API

Without --live everything runs offline: the sort step uses the keyword list in data/lexicon.csv, which stands in
for the Claude call so the evals and the demo work with no API key. With --live, the Claude API does the sort
(router/claude.py) and the same SQL does the rest: account, routing, priority, answer-by time, draft source.
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys

import duckdb

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def statements(path):
    """SQL statements in a file. Comment lines are dropped first, so a ';' never appears inside a comment."""
    with open(path) as f:
        text = "\n".join(l for l in f.read().splitlines() if not l.strip().startswith("--"))
    return [s.strip() for s in text.split(";") if s.strip()]


def connect():
    con = duckdb.connect()
    cwd = os.getcwd()
    os.chdir(ROOT)                      # load.sql uses paths relative to the repo
    try:
        for s in statements(os.path.join(HERE, "load.sql")):
            con.execute(s)
    finally:
        os.chdir(cwd)
    return con


REQ_COLS = ["request_id", "received_at", "channel", "rep_id", "text", "account_hint"]


def load_requests(con, rows):
    """rows: dicts with at least REQ_COLS (extra columns, like the answer key, are kept)."""
    con.execute("DROP TABLE IF EXISTS requests")
    cols = list(rows[0].keys())
    for c in REQ_COLS:
        if c not in cols:
            raise ValueError(f"requests need a {c} column")
    con.execute("CREATE TABLE requests (" + ", ".join(f'"{c}" VARCHAR' for c in cols) + ")")
    con.executemany("INSERT INTO requests VALUES (" + ",".join("?" * len(cols)) + ")",
                    [[r.get(c) if r.get(c) is not None else "" for c in cols] for r in rows])
    con.execute("ALTER TABLE requests ALTER received_at TYPE TIMESTAMP")


def run_router(con, live_asks=None):
    """Runs router.sql. live_asks: optional list of dicts from router/claude.py that replace the keyword sort."""
    con.execute("DELETE FROM live_asks")
    if live_asks:
        con.executemany("INSERT INTO live_asks VALUES (?, ?, ?, ?, ?, ?, ?)",
                        [[a["version"], a["request_id"], a["ask_no"], a["category"], a.get("score", 0),
                          a["ask_text"], "claude"] for a in live_asks])
    for s in statements(os.path.join(HERE, "router.sql")):
        con.execute(s)
    return con.execute("SELECT * FROM routed ORDER BY request_id, version, ask_no").df()


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def explain(df, version):
    out = []
    for _, r in df[df.version == version].iterrows():
        acct = r.account_name if r.account_name else "account not found (the rep gets asked which one)"
        line = (f"  ask {r.ask_no}: {r.category:<9} -> {r.owner} ({r.owner_role}), {r.priority} priority, "
                f"answer within {r.sla_hours} business hours. Account: {acct}.")
        if r.article_id:
            line += f" Draft from {r.article_id} ({r.article_title})."
        if r.human_only:
            line += " Security: a person answers, the draft is a starting point only."
        out.append(line)
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text")
    ap.add_argument("--rep", default="R01", help="rep_id from data/reps.csv")
    ap.add_argument("--account", default="", help="account_id, as a form would send it")
    ap.add_argument("--file")
    ap.add_argument("--version", default="v2", choices=["v1", "v2"])
    ap.add_argument("--out")
    ap.add_argument("--live", action="store_true", help="sort with the Claude API (needs ANTHROPIC_API_KEY)")
    a = ap.parse_args(argv)
    if bool(a.text) == bool(a.file):
        ap.error("give --text or --file")
    rows = read_csv(a.file) if a.file else [dict(request_id="Q_ONE", received_at=dt.datetime(2026, 11, 10, 10, 0).isoformat(sep=" "),
                                                channel="slack", rep_id=a.rep, text=a.text, account_hint=a.account)]
    con = connect()
    load_requests(con, rows)
    live = None
    if a.live:
        from claude import ClaudeSorter
        live = ClaudeSorter().sort_all(rows, version=a.version)
    df = run_router(con, live)
    if a.out:
        df[df.version == a.version].to_csv(a.out, index=False)
        print(f"wrote {a.out}")
    if a.text:
        print(f"{a.version}:")
        print(explain(df, a.version))


if __name__ == "__main__":
    sys.exit(main())
