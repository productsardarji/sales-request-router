"""The two Claude API steps of the workflow: sort a request into asks, and draft a first answer from the knowledge base.

The n8n workflow makes the same two calls over HTTP (n8n/sales-request-router.json); this file is the Python
version, used by `router/run.py --live` and `evals/run_evals.py --live`.

Model: claude-opus-5-6 by default (set SRR_MODEL to try another). Effort is low, because sorting is a small,
well-defined job; measure before raising it. Note: claude-opus-5-6 needs an account with 30-day data retention;
under zero data retention use claude-opus-5-5.

Server-side fallbacks are on ("default"), so if the model declines a request the API retries it on a fallback model.
If the call still fails, or the reply doesn't match the schema, the request goes to sales ops unsorted: it is never
dropped and never guessed.

NOT run for the numbers in this repo (no API key in the build). Tested with a fake client in tests/test_claude.py.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get("SRR_MODEL", "claude-opus-5-6")
CATEGORIES = ["pricing", "deal_desk", "security", "technical", "demo", "other"]

SORT_SCHEMA = {
    "type": "object",
    "properties": {
        "asks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "enum": CATEGORIES},
                    "ask_text": {"type": "string"},
                },
                "required": ["category", "ask_text"],
                "additionalProperties": False,
            },
        },
        "account_mention": {"type": "string"},
    },
    "required": ["asks", "account_mention"],
    "additionalProperties": False,
}

DRAFT_SCHEMA = {
    "type": "object",
    "properties": {
        "draft": {"type": "string"},
        "cited": {"type": "array", "items": {"type": "string"}},
        "answered": {"type": "boolean"},
    },
    "required": ["draft", "cited", "answered"],
    "additionalProperties": False,
}


def prompt(name):
    with open(os.path.join(HERE, "prompts", f"{name}.md")) as f:
        return f.read().strip()


def _call(client, system, user, schema, max_tokens):
    msg = client.beta.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    usage = {"tokens_in": msg.usage.input_tokens, "tokens_out": msg.usage.output_tokens, "model": msg.model}
    if msg.stop_reason != "end_turn":          # refusal, schema_enforcement_failed, max_tokens ...
        return None, dict(usage, stop_reason=msg.stop_reason)
    text = "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")
    try:
        return json.loads(text), dict(usage, stop_reason=msg.stop_reason)
    except json.JSONDecodeError:
        return None, dict(usage, stop_reason="bad_json")


class ClaudeSorter:
    def __init__(self, client=None):
        if client is None:
            import anthropic  # only needed for --live
            client = anthropic.Anthropic()
        self.client = client
        self.system = prompt("sort")
        self.log = []

    def sort(self, text):
        """Returns (asks, usage). asks: list of {category, ask_text}; one 'other' ask if the call failed."""
        out, usage = _call(self.client, self.system, f"<request>\n{text}\n</request>", SORT_SCHEMA, 1000)
        self.log.append(usage)
        if not out or not out.get("asks"):
            return [{"category": "other", "ask_text": text, "failed": True}], usage
        asks = [a for a in out["asks"] if a.get("category") in CATEGORIES and a.get("ask_text", "").strip()]
        merged = {}
        for a in asks:                          # one ask per team, as the prompt asks
            merged.setdefault(a["category"], []).append(a["ask_text"].strip())
        return [{"category": c, "ask_text": " / ".join(t)} for c, t in merged.items()] or \
            [{"category": "other", "ask_text": text, "failed": True}], usage

    def sort_all(self, rows, version="v2"):
        """Rows from router/run.py. Returns live_asks rows for router.sql (version v2 only: v1 kept one ask)."""
        out = []
        for r in rows:
            asks, _ = self.sort(r["text"])
            if version == "v1":
                asks = asks[:1]
            for i, a in enumerate(asks, 1):
                out.append(dict(version=version, request_id=r["request_id"], ask_no=i, category=a["category"],
                                score=0, ask_text=a["ask_text"]))
        return out


class ClaudeDrafter:
    def __init__(self, client=None, articles=None):
        if client is None:
            import anthropic
            client = anthropic.Anthropic()
        self.client = client
        self.articles = articles or []
        kb = "\n\n".join(f"[{a['article_id']}] {a['title']}\n{a['body']}" for a in self.articles)
        # The knowledge base goes in the system prompt so it can be cached across calls.
        self.system = [{"type": "text", "text": prompt("draft") + "\n\nKNOWLEDGE BASE\n" + kb,
                        "cache_control": {"type": "ephemeral"}}]

    def draft(self, ask_text, category):
        out, usage = _call(self.client, self.system, f"<ask category=\"{category}\">\n{ask_text}\n</ask>", DRAFT_SCHEMA, 800)
        if not out:
            return {"draft": "", "cited": [], "answered": False, "failed": True}, usage
        return out, usage
