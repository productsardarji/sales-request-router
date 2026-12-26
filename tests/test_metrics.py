import json
import os
import run_metrics
import simulate
from conftest import ROOT


def test_results_json_matches_a_fresh_run():
    with open(os.path.join(ROOT, "metrics", "results.json")) as f:
        saved = json.load(f)
    _, card, weekly, _, _ = run_metrics.compute()
    for row in card.itertuples():
        assert round(row.result, 6) == saved["scorecard"][row.metric_id]["result"], row.metric_id
        assert bool(row.met) == saved["scorecard"][row.metric_id]["met"]
    assert len(weekly) == 6


def test_simulation_is_deterministic():
    a1, r1 = simulate.simulate()
    a2, r2 = simulate.simulate()
    assert a1 == a2 and r1 == r2


def test_replays_differ_only_where_the_router_differs():
    a, _ = simulate.simulate()
    v1 = {(o["request_id"], o["ask_no"]): o for o in a if o["scenario"] == "replay_v1"}
    v2 = {(o["request_id"], o["ask_no"]): o for o in a if o["scenario"] == "replay_v2"}
    assert v1.keys() == v2.keys()
    same = [k for k in v1 if v1[k]["found"] == v2[k]["found"] and v1[k]["article_id"] == v2[k]["article_id"]
            and v1[k]["path"] == v2[k]["path"]]
    assert same and all(v1[k]["hours"] == v2[k]["hours"] for k in same)


def test_business_hours():
    import datetime as dt
    mon9 = simulate.to_bh(dt.datetime(2026, 10, 5, 9, 0))
    assert simulate.to_bh(dt.datetime(2026, 10, 5, 8, 0)) == mon9                     # before 9 counts as 9
    assert simulate.to_bh(dt.datetime(2026, 10, 13, 9, 0)) - mon9 == 8 * 5           # Oct 12 is Thanksgiving
    assert simulate.triage_wait(0.5, [10, 15]) == 0.5 and simulate.triage_wait(7.5, [10, 15]) == 1.5


def test_v2_beats_v1_on_the_main_metric_in_the_replay():
    with open(os.path.join(ROOT, "metrics", "results.json")) as f:
        m1 = json.load(f)["scorecard"]["M1"]
    assert m1["replay_v2"] < m1["replay_v1"] < m1["before"]
