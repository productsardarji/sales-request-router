"""The simulated pilot: what happens to every ask in data/requests.csv, before the router and with it.

This is a simulation, not a record of real use. Read it as "if owners and reps behave the way data/sim_rates.csv
says, here is what the router changes." What the router does to each message (which asks it finds, which owner
it picks, whether it finds the account, which article it drafts from) comes from running the real router SQL on
the message text. How long people take comes from the stated rates. The same random draws are used for every
version (keyed on the request and the ask, not on the version), so v1 and v2 differ only where the router's
output differs.

Scenarios written to data/pilot/ask_outcomes.csv:
  before     Sep 8 to Oct 2: requests go to a shared Slack channel; sales ops sorts them at 10:00 and 15:00.
  pilot      Oct 5 to Nov 13: the router is live (v1 in weeks 1 to 3, v2 in weeks 4 to 6). A rep can still skip it
             and DM someone; those requests take the old path.
  replay_v1  Every pilot request through v1, nobody skipping. Isolates the router from adoption.
  replay_v2  The same requests through v2.

    python sim/simulate.py
"""
import csv
import datetime as dt
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "router"))
sys.path.insert(0, HERE)
import run as router                      # noqa: E402
from make_sample_data import u, HOLIDAYS  # noqa: E402

DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "pilot")
DAY_START, DAY_END = 9, 17                # business hours, Eastern time
EPOCH = dt.date(2026, 9, 7)
KICKOFF = dt.datetime(2026, 10, 5, 9, 0)   # 30-minute kickoff for reps, Monday of pilot week 1


def rates():
    with open(os.path.join(DATA, "sim_rates.csv"), newline="") as f:
        return {r["setting"]: r["value"] for r in csv.DictReader(f)}


def is_bday(d):
    return d.weekday() < 5 and d not in HOLIDAYS


def to_bh(ts):
    """Business hours from EPOCH to ts. Time outside business hours doesn't count."""
    total, d = 0.0, EPOCH
    while d < ts.date():
        if is_bday(d):
            total += DAY_END - DAY_START
        d += dt.timedelta(days=1)
    if is_bday(ts.date()):
        h = ts.hour + ts.minute / 60
        total += min(max(h - DAY_START, 0), DAY_END - DAY_START)
    return total


def expo(mean, *key):
    return -mean * math.log(1 - u(*key) * 0.999)


def triage_wait(arrival_bh, slots):
    """Business hours until the next sales ops sorting slot (slots are clock hours, e.g. 10 and 15)."""
    day_len = DAY_END - DAY_START
    pos = arrival_bh % day_len
    offs = sorted(s - DAY_START for s in slots)
    for o in offs:
        if pos <= o:
            return o - pos
    return day_len - pos + offs[0]


def correct_queue(rules, acc, cat):
    best, spec = None, -1
    for r in rules:
        if r["category"] == cat and r["segment"] in (acc["segment"], "*") and r["region"] in (acc["region"], "*"):
            s = (r["segment"] != "*") + (r["region"] != "*")
            if s > spec:
                best, spec = r["queue"], s
    return best


def sla_for(sla, acc, cat, received):
    high = False
    if acc["opp_stage"] in ("Proposal", "Negotiation") and acc["opp_close_date"]:
        days = (dt.date.fromisoformat(acc["opp_close_date"]) - received.date()).days
        high = 0 <= days <= 21
    s = sla[cat]
    return ("high", int(s["high_hours"])) if high else ("normal", int(s["normal_hours"]))


def pickup_mean(R, queue):
    if queue.startswith("se_"):
        return float(R["pickup_mean_se"])
    return float(R[f"pickup_mean_{queue}"])


def ask_outcome(R, req, gold_i, cat, gold_art, routed, correct_q, priority, mode):
    """One gold ask through one path. mode: 'before' or 'router'. routed: this request's rows for one version."""
    rid = req["request_id"]
    key = (rid, gold_i, cat)
    t = {"wait_triage": 0.0, "wait_account": 0.0, "pickup": 0.0, "reroute": 0.0, "missed": 0.0, "write": 0.0}
    found, right_first, path, draft_used, art = True, True, "direct", False, ""
    pick_q = correct_q
    if mode == "before":
        t["wait_triage"] = triage_wait(to_bh(req["ts"]), [int(x) for x in R["triage_slots"].split(",")])
        if gold_i > 0 and u("catch", *key) >= float(R["triage_catch_extra_ask"]):
            found = False
        elif u("misroute", *key) < float(R["triage_misroute"]):
            right_first, path = False, "rerouted"
            t["reroute"] = expo(float(R["reroute_hours"]), "reroute", *key)
        if not found:
            path = _missed_path(R, t, key, extra_ask=False)
        mult = 1.0
    else:
        hit = [r for r in routed if r["category"] == cat]
        gold_cats = req["gold_cats"]
        extra = [r for r in routed if r["category"] not in gold_cats]
        if hit:
            r = hit[0]
            if r["needs_account"]:
                t["wait_account"] = expo(float(R["account_reply_hours"]), "acct", rid)
                path = "asked which account"
            art = r["article_id"] or ""
        else:
            found = False
            right_first = False
            path = _missed_path(R, t, key, extra_ask=bool(extra) and gold_i == 0)
        mult = float(R["high_priority_pickup_factor"]) if priority == "high" else 1.0
    t["pickup"] = expo(pickup_mean(R, pick_q) * mult, "pickup", *key)
    right_art = bool(art) and art in gold_art.split("+")
    if art and u("use_draft", *key) < float(R["use_draft_right_article" if right_art else "use_draft_wrong_article"]):
        draft_used = True
    t["write"] = expo(float(R["write_mean_with_draft" if draft_used and right_art else "write_mean_no_draft"]), "write", *key)
    hours = sum(t.values())
    return dict(found=found, right_owner_first=right_first, path=path, article_id=art, right_article=right_art,
                draft_used=draft_used, hours=round(hours, 2), **{k: round(v, 2) for k, v in t.items()})


def _missed_path(R, t, key, extra_ask):
    """A gold ask the first owner didn't get. If it sits alone in a wrong ask, that owner sends it on. If it hides
    inside another team's ask, that owner sometimes spots it; otherwise the rep asks again later."""
    if extra_ask:
        t["reroute"] = expo(float(R["reroute_hours"]), "reroute", *key)
        return "rerouted"
    if u("notice", *key) < float(R["notice_missed_ask"]):
        t["missed"] = expo(float(R["forward_hours"]), "forward", *key)
        return "forwarded by another owner"
    t["missed"] = expo(float(R["reask_hours"]), "reask", *key)
    return "rep asked again"


def load():
    reqs = router.read_csv(os.path.join(DATA, "requests.csv"))
    accs = {a["account_id"]: a for a in router.read_csv(os.path.join(DATA, "accounts.csv"))}
    rules = router.read_csv(os.path.join(DATA, "routing_rules.csv"))
    sla = {s["category"]: s for s in router.read_csv(os.path.join(DATA, "sla.csv"))}
    kick = {k["rep_id"]: k["came_to_kickoff"] == "yes" for k in router.read_csv(os.path.join(DATA, "kickoff.csv"))}
    con = router.connect()
    router.load_requests(con, reqs)
    df = router.run_router(con)
    df = df[df.version.isin(["v1", "v2"])]
    routed = {}
    for r in df.to_dict("records"):
        routed.setdefault((r["version"], r["request_id"]), []).append(r)
    for q in reqs:
        q["ts"] = dt.datetime.fromisoformat(q["received_at"])
        q["week"] = int(q["week"])
        q["gold_cats"] = [] if q["gold_asks"].startswith("repeat") else q["gold_asks"].split("|")
    return reqs, accs, rules, sla, kick, routed


def simulate():
    R = rates()
    reqs, accs, rules, sla, kick, routed = load()
    asks_out, req_out = [], []

    def run_request(q, scenario, mode, version):
        acc = accs[q["gold_account"]]
        rows = routed.get((version, q["request_id"]), []) if version else []
        res = []
        for i, (cat, art) in enumerate(zip(q["gold_cats"], q["gold_articles"].split("|"))):
            prio, sla_h = sla_for(sla, acc, cat, q["ts"])
            o = ask_outcome(R, q, i, cat, art, rows, correct_queue(rules, acc, cat), prio, mode)
            o.update(scenario=scenario, request_id=q["request_id"], ask_no=i + 1, category=cat, rep_id=q["rep_id"],
                     week=q["week"], version=version or "", via=mode, priority=prio, sla_hours=sla_h,
                     within_sla=o["hours"] <= sla_h, n_gold_asks=len(q["gold_cats"]))
            res.append(o)
        return res

    # Repeats ("bump: ...") are a nudge on an earlier request, not new asks. The router links them (repeats table).
    real = [q for q in reqs if q["gold_cats"]]
    for q in real:
        if q["period"] == "before":
            asks_out += run_request(q, "before", "before", None)
    for v in ("v1", "v2"):
        for q in real:
            if q["period"] == "pilot":
                asks_out += run_request(q, f"replay_{v}", "router", v)

    # The live pilot: each rep chooses the router or a DM, and that choice moves with how the router treats them.
    p = {rep: float(R["start_kickoff" if k else "start_no_kickoff"]) for rep, k in kick.items()}
    for week in range(1, 7):
        version = "v1" if week <= 3 else "v2"
        week_reqs = [q for q in real if q["period"] == "pilot" and q["week"] == week]
        tally = {rep: [0, 0] for rep in p}
        for q in week_reqs:
            via_router = u("adopt", q["request_id"]) < p[q["rep_id"]]
            res = run_request(q, "pilot", "router" if via_router else "before", version if via_router else None)
            asks_out += res
            good = all(o["within_sla"] and o["found"] for o in res)
            thumbs = ""
            if via_router:
                tally[q["rep_id"]][0 if good else 1] += 1
                if u("thumbs_reply", q["request_id"]) < float(R["thumbs_reply_rate"]):
                    up = u("thumbs", q["request_id"]) < float(R["thumbs_up_good" if good else "thumbs_up_bad"])
                    thumbs = "up" if up else "down"
            req_out.append(dict(request_id=q["request_id"], rep_id=q["rep_id"], week=week, version=version,
                                via="router" if via_router else "dm", fully_answered_in_time=good, thumbs=thumbs,
                                received_at=q["received_at"], adopt_chance=round(p[q["rep_id"]], 3),
                                bh_since_kickoff=round(to_bh(q["ts"]) - to_bh(KICKOFF), 2)))
        for rep, (g, b) in tally.items():
            p[rep] = min(0.95, max(0.05, p[rep] + g * float(R["good_bump"]) - b * float(R["bad_drop"])
                                   + float(R["weekly_peer_bump"])))
    return asks_out, req_out


def router_asks():
    """Per pilot request and version: how many asks the router made, and how many of those aren't in the answer key."""
    reqs, _, _, _, _, routed = load()
    out = []
    for q in reqs:
        if q["period"] != "pilot" or not q["gold_cats"]:
            continue
        for v in ("v1", "v2"):
            rows = routed[(v, q["request_id"])]
            out.append(dict(request_id=q["request_id"], version=v, n_gold=len(q["gold_cats"]), n_routed=len(rows),
                            n_extra=sum(r["category"] not in q["gold_cats"] for r in rows),
                            n_needs_account=int(any(r["needs_account"] for r in rows))))
    return out


def write(asks_out, req_out):
    os.makedirs(OUT, exist_ok=True)
    ra = router_asks()
    with open(os.path.join(OUT, "router_asks.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ra[0]))
        w.writeheader()
        w.writerows(ra)
    cols = ["scenario", "request_id", "ask_no", "category", "rep_id", "week", "version", "via", "priority",
            "sla_hours", "hours", "within_sla", "found", "right_owner_first", "path", "article_id", "right_article",
            "draft_used", "wait_triage", "wait_account", "pickup", "reroute", "missed", "write", "n_gold_asks"]
    with open(os.path.join(OUT, "ask_outcomes.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for o in asks_out:
            w.writerow({c: o[c] for c in cols})
    with open(os.path.join(OUT, "pilot_requests.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(req_out[0]))
        w.writeheader()
        w.writerows(req_out)


if __name__ == "__main__":
    a, r = simulate()
    write(a, r)
    print(f"{len(a)} ask outcomes, {len(r)} pilot requests -> data/pilot/")
