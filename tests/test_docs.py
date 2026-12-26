"""The numbers in the docs come from the code. If a re-run changes them, these tests say which doc to update."""
import csv
import json
import os
from conftest import ROOT

R = json.load(open(os.path.join(ROOT, "metrics", "results.json")))
SC, COL = R["scorecard"], R["columns"]
EV = {(r["part"], r["version"], r["metric"]): float(r["value"]) for r in csv.DictReader(open(os.path.join(ROOT, "evals", "results.csv")))}
DOCS = {n: open(os.path.join(ROOT, n)).read() for n in ("README.md", "METRICS.md", "ROADMAP.md", "CHANGELOG.md")}


def p1(x):
    return f"{100 * x:.1f}%"


def h(x):
    return f"{x:.1f} h"


def has(doc, *texts):
    for t in texts:
        assert t in DOCS[doc], f"{doc} should say {t!r}"


def test_main_metric():
    for d in ("README.md", "METRICS.md"):
        has(d, h(SC["M1"]["before"]), h(SC["M1"]["pilot_v2"]), f"{100 - 100 * SC['M1']['result']:.0f}%")
    has("METRICS.md", h(COL["pilot_v2"]["m1_router_hours"]), h(COL["pilot_v2"]["m1_old_path_hours"]))
    assert not SC["M1"]["met"] and "**Not met**" in DOCS["README.md"]


def test_targets_met_count():
    met = sum(v["met"] for v in SC.values())
    has("README.md", f"{met} of {len(SC)}")
    has("METRICS.md", f"**{met} of {len(SC)} targets met.**")


def test_scorecard_rows():
    for k in ("S1", "S2", "S3", "G1", "G2", "A1", "A5"):
        has("README.md", p1(SC[k]["pilot_v2"]))
        has("METRICS.md", p1(SC[k]["result"]))
    has("METRICS.md", f"${SC['G4']['result']:.3f}", f"{100 * SC['G3']['result']:.0f}%", p1(SC["A3"]["result"]))


def test_replay():
    for d in ("README.md", "METRICS.md", "ROADMAP.md"):
        has(d, h(COL["replay_v1"]["m1_hours"]), h(COL["replay_v2"]["m1_hours"]), p1(COL["replay_v1"]["s2"]), p1(COL["replay_v2"]["s2"]))
    assert COL["replay_v1"]["reasks"] == 62 and COL["replay_v2"]["reasks"] == 0


def test_golden_set_numbers():
    for v in ("v1", "v2", "v3_trial"):
        has("README.md", p1(EV[("sort_golden", v, "asks found")]), p1(EV[("sort_golden", v, "messages sorted exactly right")]))
    has("ROADMAP.md", p1(EV[("sort_golden", "v3_trial", "asks found")]), p1(EV[("sort_golden", "v3_trial", "extra asks")]))
    has("README.md", p1(EV[("sort_pilot_log", "v2", "asks found")]))
