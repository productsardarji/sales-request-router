"""The grounding check on a draft: before an owner sees a draft, every number in it must appear in an article it cites,
and every cited article must exist. A draft that fails is shown to the owner as "no draft" with the reason, so a
made-up price or date never reaches a rep.

It can't catch a wrong number that does appear in the cited article (a standard demo's 2 days quoted for a custom
demo). evals/drafts.csv keeps one such case (D12) so that limit stays visible.

The same check runs in the n8n workflow (n8n/code/grounding.js). tests/test_grounding.py runs both on the same
cases and checks they agree.
"""
import re

NUM = re.compile(r"\$?\d[\d,]*(?:\.\d+)?\s?%?")


def numbers(text):
    """'$38', '15%', '1,000', '30' -> normalised strings ('38', '15%', '1000', '30')."""
    out = set()
    for m in NUM.findall(text or ""):
        n = m.replace("$", "").replace(",", "").replace(" ", "")
        out.add(n.rstrip("."))
    return out


def check(draft, cited, articles, ask_text=""):
    """articles: {article_id: body}. Numbers the rep wrote in the ask (300 vehicles, 15% off) may be repeated.
    Returns (ok, reasons)."""
    reasons = []
    cited = list(dict.fromkeys(cited or []))
    missing = [c for c in cited if c not in articles]
    if missing:
        reasons.append("cites an article that doesn't exist: " + ", ".join(missing))
    for c in re.findall(r"\[(K\d\d)\]", draft or ""):
        if c not in cited:
            cited.append(c)
            if c not in articles:
                reasons.append(f"cites an article that doesn't exist: {c}")
    source = " ".join(articles.get(c, "") for c in cited)
    have = numbers(source) | numbers(ask_text)
    have_plain = {h.rstrip("%") for h in have}
    for n in sorted(numbers(re.sub(r"\[K\d\d\]", "", draft or ""))):
        if n in have or (not n.endswith("%") and n in have_plain):
            continue
        reasons.append(f"'{n}' isn't in the cited articles")
    if draft and not cited:
        reasons.append("cites no article")
    return not reasons, reasons
