"""Builds the sample CRM (accounts, reps) and ten weeks of sales requests for the invented company Tidewell Software.

Everything here is invented. The requests are written from templates with slots, then roughed up the way real
Slack and email messages are (lower case, shorthand, a nickname for the account, two asks in one message).
Each request keeps the answer key it was built from (gold_asks, gold_account, gold_articles), so the router's
output can be graded by code.

    python sim/make_sample_data.py        # writes data/accounts.csv, data/reps.csv, data/requests.csv

The output is the same on every run (no clock, no unseeded randomness).
"""
import csv
import datetime as dt
import hashlib
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

BEFORE_START = dt.date(2026, 9, 8)    # Sep 7 is Labour Day
PILOT_START = dt.date(2026, 10, 5)
PILOT_END = dt.date(2026, 11, 13)
HOLIDAYS = {dt.date(2026, 9, 7), dt.date(2026, 9, 30), dt.date(2026, 10, 12), dt.date(2026, 11, 11)}


def u(*parts):
    """A number in [0, 1) that is the same every run for the same inputs."""
    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:12], 16) / 16 ** 12


def pick(seq, *key):
    return seq[int(u(*key) * len(seq))]


REPS = [  # rep_id, name, region, team
    ("R01", "Maya R.", "East", "Mid-market"), ("R02", "Jonah P.", "East", "Mid-market"),
    ("R03", "Keisha W.", "East", "Mid-market"), ("R04", "Luis M.", "East", "Mid-market"),
    ("R05", "Hana S.", "Central", "Mid-market"), ("R06", "Owen T.", "Central", "Mid-market"),
    ("R07", "Farah N.", "Central", "Mid-market"), ("R08", "Ben K.", "Central", "Mid-market"),
    ("R09", "Ines D.", "West", "Mid-market"), ("R10", "Marco L.", "West", "Mid-market"),
    ("R11", "Tessa J.", "West", "Mid-market"), ("R12", "Dev A.", "West", "Mid-market"),
    ("R13", "Ruth O.", "East", "Enterprise"), ("R14", "Caleb F.", "West", "Enterprise"),
]

# account_id, name, short_name, segment, region, vehicles, owner_rep, opp_stage, close (days after Sep 8), nickname
ACCOUNTS = [
    ("A01", "Harbor Lane Logistics", "Harbor Lane", "Mid-market", "East", 180, "R01", "Negotiation", 40, "HLL"),
    ("A02", "Copperline Transit", "Copperline", "Enterprise", "East", 1400, "R13", "Proposal", 55, "CLT"),
    ("A03", "Redfern Haulage", "Redfern", "Mid-market", "East", 95, "R02", "Demo", 70, ""),
    ("A04", "Bluegate Couriers", "Bluegate", "Mid-market", "East", 260, "R03", "Proposal", 30, ""),
    ("A05", "Pinecrest Utilities", "Pinecrest", "Enterprise", "Central", 2100, "R13", "Discovery", 120, ""),
    ("A06", "Marlow Waste Services", "Marlow", "Mid-market", "East", 140, "R04", "Negotiation", 24, ""),
    ("A07", "Stonebridge Rentals", "Stonebridge", "Mid-market", "Central", 75, "R05", "Demo", 60, ""),
    ("A08", "Aspen Valley Transit", "Aspen Valley", "Mid-market", "West", 210, "R09", "Proposal", 45, "AVT"),
    ("A09", "Kestrel Field Services", "Kestrel", "Mid-market", "Central", 120, "R06", "Negotiation", 33, ""),
    ("A10", "Driftwood Movers", "Driftwood", "Mid-market", "West", 60, "R10", "Discovery", 90, ""),
    ("A11", "Ironwood Construction", "Ironwood", "Enterprise", "West", 950, "R14", "Proposal", 50, ""),
    ("A12", "Silverfin Foods", "Silverfin", "Mid-market", "West", 170, "R11", "Demo", 65, ""),
    ("A13", "Maple Ridge School Bus", "Maple Ridge", "Mid-market", "Central", 230, "R07", "Proposal", 38, "MRSB"),
    ("A14", "Lakeshore Plumbing Co", "Lakeshore", "Mid-market", "East", 45, "R01", "Closed won", None, ""),
    ("A15", "Granite Peak Towing", "Granite Peak", "Mid-market", "West", 80, "R12", "Negotiation", 28, ""),
    ("A16", "Cedar Point Delivery", "Cedar Point", "Mid-market", "Central", 310, "R08", "Proposal", 42, ""),
    ("A17", "Foxglove Landscaping", "Foxglove", "Mid-market", "East", 55, "R02", "Discovery", 100, ""),
    ("A18", "Northgate Electrical", "Northgate", "Mid-market", "Central", 130, "R05", "Negotiation", 20, ""),
    ("A19", "Oakhurst Ambulance", "Oakhurst", "Enterprise", "East", 600, "R13", "Negotiation", 35, ""),
    ("A20", "Brightwell Linen", "Brightwell", "Mid-market", "West", 90, "R09", "Closed won", None, ""),
    ("A21", "Saltmarsh Fisheries Supply", "Saltmarsh", "Mid-market", "East", 70, "R03", "Demo", 75, ""),
    ("A22", "Tamarack Pest Control", "Tamarack", "Mid-market", "Central", 110, "R06", "Proposal", 48, ""),
    ("A23", "Westvale Hydro Services", "Westvale", "Enterprise", "West", 1700, "R14", "Discovery", 150, ""),
    ("A24", "Juniper Bay Freight", "Juniper Bay", "Mid-market", "West", 280, "R10", "Negotiation", 31, "JBF"),
    ("A25", "Riverbend Rentals", "Riverbend", "Mid-market", "Central", 65, "R07", "Closed won", None, ""),
    ("A26", "Highfield Paving", "Highfield", "Mid-market", "East", 150, "R04", "Proposal", 52, ""),
    ("A27", "Quarry Road Aggregates", "Quarry Road", "Mid-market", "Central", 190, "R08", "Demo", 80, ""),
    ("A28", "Summit Crest HVAC", "Summit Crest", "Mid-market", "West", 100, "R11", "Proposal", 36, ""),
    ("A29", "Willow Creek Dairy", "Willow Creek", "Mid-market", "Central", 85, "R05", "Discovery", 95, ""),
    ("A30", "Bramble and Co Cleaning", "Bramble", "Mid-market", "East", 40, "R01", "Demo", 58, ""),
    ("A31", "Thornbury Glass", "Thornbury", "Mid-market", "West", 50, "R12", "Closed won", None, ""),
    ("A32", "Elmstead Security Patrol", "Elmstead", "Mid-market", "East", 160, "R02", "Proposal", 44, ""),
    ("A33", "Larchmont Courier", "Larchmont", "Mid-market", "Central", 205, "R06", "Negotiation", 26, ""),
    ("A34", "Fairhaven Bus Lines", "Fairhaven", "Enterprise", "Central", 820, "R13", "Proposal", 62, ""),
    ("A35", "Coldstream Refrigerated", "Coldstream", "Mid-market", "West", 240, "R09", "Demo", 68, ""),
    ("A36", "Hollis Tree Care", "Hollis", "Mid-market", "East", 35, "R03", "Discovery", 110, ""),
    ("A37", "Ravenwood Rail Services", "Ravenwood", "Enterprise", "West", 1100, "R14", "Negotiation", 40, ""),
    ("A38", "Seabright Marine Supply", "Seabright", "Mid-market", "East", 60, "R04", "Proposal", 54, ""),
    ("A39", "Wexford Rentals", "Wexford", "Mid-market", "West", 95, "R10", "Demo", 72, ""),
    ("A40", "Dunmore Snow Removal", "Dunmore", "Mid-market", "Central", 125, "R08", "Negotiation", 29, ""),
]

# Templates: (category, gold article, text). {acct} is filled with how the rep names the account.
T = {
    "pricing": [
        ("K01", "what's list price for {n} vehicles at {acct}? they're asking for a quote this week"),
        ("K01", "Can I get pricing for {acct}, about {n} vehicles on Pro"),
        ("K02", "{acct} wants {p}% off to sign. can I approve that or does it need deal desk"),
        ("K02", "customer at {acct} is asking for a discount of {p}%, competitor quoted them cheaper"),
        ("K18", "how much is the parts inventory add-on per vehicle? {acct} asked"),
        ("K01", "{acct} budget is tight, what does the volume tier look like at {n} vehicles"),
        ("K19", "{acct} says they have to buy through a reseller for the RFP, what's our pricing route"),
        ("K02", "need a price match for {acct}, they have a quote from a competitor about {p}% lower"),
    ],
    "deal_desk": [
        ("K03", "{acct} wants quarterly billing instead of annual upfront, is that ok"),
        ("K03", "can {acct} go net 60? their AP team says net 30 is a problem"),
        ("K04", "{acct} legal sent redlines on the MSA, liability cap and termination clause"),
        ("K04", "customer at {acct} wants a non-standard termination for convenience clause in the contract"),
        ("K03", "{acct} needs a PO number on the invoice and monthly billing, who sets that up"),
        ("K04", "can we co-term {acct}'s add-on contract with their main renewal"),
    ],
    "security": [
        ("K05", "{acct} is asking for our SOC 2 report before they sign"),
        ("K07", "got a security questionnaire from {acct} (SIG Lite), due {d}"),
        ("K06", "where is customer data hosted? {acct}'s IT wants data residency in Canada"),
        ("K08", "does the platform encrypt data at rest? {acct} infosec is asking"),
        ("K07", "{acct} sent a vendor risk assessment, 140 questions, can security take it"),
        ("K08", "{acct} needs SSO with SAML for their admins, security team is checking"),
        ("K17", "what's our data retention policy after contract end, {acct} privacy team wants it in writing"),
    ],
    "technical": [
        ("K09", "does it support Geotab? {acct} has Geotab trackers on every truck"),
        ("K10", "{acct} runs NetSuite, do we integrate with it"),
        ("K11", "what are the API rate limits? {acct}'s developer wants to sync work orders every minute"),
        ("K12", "can the mobile app work offline? {acct} techs are in areas with no signal"),
        ("K15", "how long is implementation for {acct}, they want to go live before spring"),
        ("K11", "{acct} asked if we have webhooks for work order events"),
        ("K10", "can we integrate with SAP for {acct}? their ERP is SAP"),
        ("K16", "what's our uptime commitment? {acct} ops lead asked"),
        ("K20", "how much training is included? {acct} has 6 admins"),
    ],
    "demo": [
        ("K13", "can someone run a demo for {acct} next week? they want to see dispatch"),
        ("K14", "{acct} wants a 30 day POC before signing, {n} vehicles"),
        ("K13", "need a custom demo with {acct}'s own data, they sent a sample file"),
        ("K14", "{acct} is asking about a pilot or trial on 20 trucks"),
        ("K13", "looking for a presales walkthrough of the mobile side for {acct}"),
    ],
    "other": [
        ("", "who owns {acct} now? I think it moved territory"),
        ("", "can someone reassign {acct} to me in HubSpot"),
        ("", "my commission on {acct} looks wrong this month"),
        ("", "I don't have access to the {acct} record in the CRM"),
    ],
}
# Second asks for combined messages, written to follow a first ask.
FOLLOW = {
    "pricing": [("K01", "also what's pricing at {n} vehicles"), ("K02", "plus they want {p}% off, ok?"),
                ("K18", "and how much is the fuel card add-on")],
    "deal_desk": [("K03", "also they want quarterly billing"), ("K04", "and their legal team has redlines on the MSA"),
                  ("K03", "separately, can they do net 45")],
    "security": [("K05", "also they need our SOC 2 report"), ("K07", "and there's a security questionnaire coming, due {d}"),
                 ("K06", "one more thing: where is the data hosted")],
    "technical": [("K09", "also does it integrate with Samsara"), ("K12", "and can the mobile app work offline"),
                  ("K11", "plus their IT asked about API limits")],
    "demo": [("K13", "also can we set up a demo for their ops team"), ("K14", "and they asked about a POC")],
}
CATS = ["pricing", "deal_desk", "security", "technical", "demo", "other"]
MIX = [0.21, 0.12, 0.17, 0.27, 0.16, 0.07]    # Assumption: share of requests by kind, from what presales teams usually see


def business_days(start, end):
    d = start
    while d <= end:
        if d.weekday() < 5 and d not in HOLIDAYS:
            yield d
        d += dt.timedelta(days=1)


def weighted(key):
    x, acc = u(*key), 0
    for c, w in zip(CATS, MIX):
        acc += w
        if x < acc:
            return c
    return CATS[-1]


def account_mention(acc, key):
    """How the rep names the account. Mostly the short name, sometimes the full name, sometimes a nickname."""
    x = u("mention", *key)
    if acc[9] and x < 0.35:
        return acc[9], "nickname"
    if x < 0.55:
        return acc[1], "full"
    return acc[2], "short"


def roughen(text, channel, key):
    if channel == "slack" and u("lower", *key) < 0.6:
        text = text.lower()
    if channel == "email":
        text = "Hi team, " + text[0].lower() + text[1:] + ". Thanks"
    return text


def build():
    reps = {r[0]: r for r in REPS}
    accs = {a[0]: a for a in ACCOUNTS}
    by_rep = {}
    for a in ACCOUNTS:
        by_rep.setdefault(a[6], []).append(a)
    rows, n = [], 0
    for day in business_days(BEFORE_START, PILOT_END):
        week = (day - dt.date(2026, 9, 7)).days // 7   # weeks start on Monday
        for rep_id, *_ in REPS:
            # Assumption: each rep sends 0 to 3 requests a day, about 0.65 on average; enterprise reps a bit more.
            rate = 0.85 if reps[rep_id][3] == "Enterprise" else 0.6
            k = sum(1 for i in range(3) if u("count", rep_id, day, i) < rate / 3 * (1.15 if week >= 4 else 1))
            for i in range(k):
                n += 1
                key = (rep_id, day, i)
                acc = pick(by_rep[rep_id], "acc", *key)
                chx = u("channel", *key)
                channel = "slack" if chx < 0.55 else "email" if chx < 0.8 else "form"
                cat = weighted(("cat",) + key)
                art, tmpl = pick(T[cat], "tmpl", *key)
                mention, how = account_mention(acc, key)
                slots = dict(acct=mention, n=int(acc[5] / 10) * 10 or 20, p=pick([8, 12, 15, 18, 25], "p", *key),
                             d=(day + dt.timedelta(days=7)).strftime("%b %-d"))
                text = tmpl.format(**slots)
                asks, arts = [cat], [art]
                # Assumption: about 1 in 4 messages carry a second ask (presales teams report this in their
                # intake reviews); 1 in 30 carry a third.
                if cat != "other" and u("multi", *key) < 0.25:
                    second = pick([c for c in FOLLOW if c != cat], "second", *key)
                    a2, t2 = pick(FOLLOW[second], "f2", *key)
                    text = text.rstrip(".?") + ("? " if u("punct", *key) < 0.5 else ", ") + t2.format(**slots)
                    asks.append(second); arts.append(a2)
                    if u("third", *key) < 0.13:
                        third = pick([c for c in FOLLOW if c not in asks], "third_c", *key)
                        a3, t3 = pick(FOLLOW[third], "f3", *key)
                        text += ". " + t3.format(**slots)
                        asks.append(third); arts.append(a3)
                text = roughen(text, channel, key)
                hour = 8 + int(u("hour", *key) * 10)          # 8:00 to 17:59
                minute = int(u("minute", *key) * 60)
                ts = dt.datetime.combine(day, dt.time(hour, minute))
                rows.append(dict(request_id=f"Q{n:04d}", received_at=ts.isoformat(sep=" "), channel=channel,
                                 rep_id=rep_id, text=text, account_hint=acc[0] if channel == "form" else "",
                                 period="before" if day < PILOT_START else "pilot", week=week - 3 if day >= PILOT_START else week - 4,
                                 gold_asks="|".join(asks), gold_account=acc[0], gold_articles="|".join(arts),
                                 mention=how))
                # Assumption: 1 in 20 requests get posted again within a few hours (a nudge, or the same ask in
                # another channel). The router should treat the second one as a repeat.
                if u("dupe", *key) < 0.05 and hour < 16:
                    n += 1
                    rows.append(dict(rows[-1], request_id=f"Q{n:04d}",
                                     received_at=(ts + dt.timedelta(hours=1, minutes=10)).isoformat(sep=" "),
                                     channel="slack", account_hint="", text="bump: " + text.lower(), mention=how,
                                     gold_asks="repeat:" + rows[-1]["request_id"]))
    return rows, accs


def write():
    rows, accs = build()
    with open(os.path.join(DATA, "reps.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rep_id", "name", "region", "team"])
        w.writerows(REPS)
    with open(os.path.join(DATA, "accounts.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["account_id", "name", "short_name", "segment", "region", "vehicles", "owner_rep", "opp_stage",
                    "opp_close_date"])
        for a in ACCOUNTS:
            close = (BEFORE_START + dt.timedelta(days=a[8])).isoformat() if a[8] is not None else ""
            w.writerow(list(a[:8]) + [close])
    with open(os.path.join(DATA, "requests.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    rows = write()
    pilot = sum(r["period"] == "pilot" for r in rows)
    print(f"{len(rows)} requests ({len(rows) - pilot} before, {pilot} in the pilot), {len(ACCOUNTS)} accounts, {len(REPS)} reps")
