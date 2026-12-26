import os
from conftest import router, run_js, ROOT
import grounding

ARTS = {r["article_id"]: r["body"] for r in router.read_csv(os.path.join(ROOT, "data", "kb_articles.csv"))}
DRAFTS = router.read_csv(os.path.join(ROOT, "evals", "drafts.csv"))


def test_python_check_matches_expectations():
    for d in DRAFTS:
        ok, why = grounding.check(d["draft"], [c for c in d["cited"].split("|") if c], ARTS, d["ask_text"])
        expected = {"yes": True, "no": False, "known_miss": True}[d["expect_ok"]]
        assert ok == expected, (d["draft_id"], why)


def test_js_check_in_the_workflow_agrees_with_python():
    cases = [[d["draft"], [c for c in d["cited"].split("|") if c], d["ask_text"]] for d in DRAFTS]
    js = run_js("Check the draft", append="return CASES.map(c => check(c[0], c[1], ARTICLES, c[2]));".replace(
        "CASES", __import__("json").dumps(cases)))
    for d, (ok, why) in zip(DRAFTS, js):
        py_ok, py_why = grounding.check(d["draft"], [c for c in d["cited"].split("|") if c], ARTS, d["ask_text"])
        assert (ok, why) == (py_ok, py_why), d["draft_id"]


def test_numbers():
    assert grounding.numbers("Core is $38, 8% off from 1,000 vehicles.") == {"38", "8%", "1000"}
