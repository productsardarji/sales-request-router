"""Rebuild the simulated pilot and compute the success metrics.

    python metrics/run_metrics.py            # sample data -> router -> pilot sim -> metrics

Writes data/requests.csv, data/accounts.csv, data/reps.csv (sim/make_sample_data.py), data/pilot/*.csv
(sim/simulate.py), then metrics/results.json and metrics/scorecard.csv from metrics/metrics.sql. The demo page
re-runs metrics.sql on the same files and checks it gets the same numbers as results.json.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "router"))
sys.path.insert(0, os.path.join(ROOT, "sim"))
import duckdb                 # noqa: E402
import run as router          # noqa: E402
import make_sample_data       # noqa: E402
import simulate               # noqa: E402


def compute():
    con = duckdb.connect()
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        for f in ("metrics/load.sql", "metrics/metrics.sql"):
            for s in router.statements(f):
                con.execute(s)
    finally:
        os.chdir(cwd)
    card = con.execute("SELECT * FROM scorecard_final").df()
    weekly = con.execute("SELECT * FROM weekly").df()
    reps = con.execute("SELECT * FROM rep_use").df()
    cols = con.execute("SELECT * FROM m_cols ORDER BY col").df()
    return con, card, weekly, reps, cols


def r(x, n=6):
    return None if x is None or x != x else round(float(x), n)


def main():
    make_sample_data.write()
    a, q = simulate.simulate()
    simulate.write(a, q)
    con, card, weekly, reps, cols = compute()
    res = {
        "scorecard": {row.metric_id: {k: r(getattr(row, k)) for k in ("before", "pilot_v1", "pilot_v2", "replay_v1", "replay_v2", "result", "target")}
                      | {"met": bool(row.met), "metric": row.metric, "role": row.role, "judged_on": row.judged_on}
                      for row in card.itertuples()},
        "weekly": [{k: (r(v) if not isinstance(v, str) else v) for k, v in w.items()} for w in weekly.to_dict("records")],
        "columns": {row["col"]: {k: r(v) for k, v in row.items() if k != "col"} for row in cols.to_dict("records")},
        "met": int(card.met.sum()), "of": int(len(card)),
    }
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(res, f, indent=1)
    card.to_csv(os.path.join(HERE, "scorecard.csv"), index=False)
    print(f"{res['met']} of {res['of']} targets met")
    for row in card.itertuples():
        print(f"  {row.metric_id} {row.metric[:60]:<60} {r(row.result, 3)} vs {row.target}  {'met' if row.met else 'NOT met'}")


if __name__ == "__main__":
    main()
