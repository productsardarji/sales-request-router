import json
from types import SimpleNamespace as NS
import claude


class Fake:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        stop, payload = self.replies.pop(0)
        return NS(stop_reason=stop, model=kw["model"], usage=NS(input_tokens=700, output_tokens=100),
                  content=[NS(type="text", text=payload if isinstance(payload, str) else json.dumps(payload))])


def test_sort_merges_same_team_and_keeps_order():
    f = Fake([("end_turn", {"asks": [{"category": "pricing", "ask_text": "15% off"}, {"category": "security", "ask_text": "SOC 2"},
                                     {"category": "pricing", "ask_text": "and list price"}], "account_mention": "Copperline"})])
    asks, usage = claude.ClaudeSorter(f).sort("...")
    assert [a["category"] for a in asks] == ["pricing", "security"] and asks[0]["ask_text"] == "15% off / and list price"
    kw = f.calls[0]
    assert kw["model"] == claude.MODEL and kw["output_config"]["format"]["type"] == "json_schema"
    assert kw["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in kw["betas"]
    assert "<request>" in kw["messages"][0]["content"]


def test_sort_failures_go_to_sales_ops_unsorted():
    for reply in [("refusal", ""), ("end_turn", "not json"), ("schema_enforcement_failed", ""), ("end_turn", {"asks": [], "account_mention": ""})]:
        asks, _ = claude.ClaudeSorter(Fake([reply])).sort("hello")
        assert asks == [{"category": "other", "ask_text": "hello", "failed": True}]


def test_sort_all_v1_keeps_one_ask():
    f = Fake([("end_turn", {"asks": [{"category": "pricing", "ask_text": "a"}, {"category": "demo", "ask_text": "b"}], "account_mention": ""})])
    out = claude.ClaudeSorter(f).sort_all([{"request_id": "Q1", "text": "a and b"}], version="v1")
    assert [(o["request_id"], o["category"]) for o in out] == [("Q1", "pricing")]


def test_drafter_caches_the_knowledge_base():
    f = Fake([("end_turn", {"draft": "x [K01]", "cited": ["K01"], "answered": True})])
    d = claude.ClaudeDrafter(f, [{"article_id": "K01", "title": "t", "body": "b"}])
    out, _ = d.draft("price?", "pricing")
    assert out["cited"] == ["K01"]
    assert f.calls[0]["system"][0]["cache_control"] == {"type": "ephemeral"}
