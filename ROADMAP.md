# Roadmap

What the pilot taught, the change that was built, and what comes next, ranked. Numbers come from [metrics/results.json](metrics/results.json) and [evals/RESULTS.md](evals/RESULTS.md). The pilot is simulated; see [METRICS.md](METRICS.md) for what that means.

## What v1 taught (pilot weeks 1 to 3)

| What we saw | Number | What it meant |
|---|---|---|
| Messages with more than one ask | 1 in 4 | v1 gave each message one owner, so the second ask sat with the wrong team |
| Asks hidden inside another team's ask (replay, v1) | 88 of 365 | 26 were spotted and forwarded by the owner who got them; 62 waited until the rep asked again |
| Security asks reaching the security lead without a re-ask | 74% in v1 weeks, 90% before the router | v1 was worse than the old channel here: the person sorting the channel used to catch "and they need our SOC 2" at the end of a pricing question |
| Router share, weeks 1 to 3 | 39%, 50%, 54% | Reps who lost an ask went back to DMs |
| Thumbs up, weeks 1 to 3 | 54% | |

Found before the pilot, by the evals: account names can look like asks ("Elmstead Security Patrol wants pricing" sorted as security). Both versions mask the account name before sorting (eval E03).

## The v2 change (built, live from week 4)

**Split each message into asks.** Cut at sentence ends, ", and", and words like "also", "plus", "separately", "one more thing". A part that clearly asks for something (its best category scores at least 2) becomes its own ask with its own owner and answer-by time. A part with no ask of its own stays with the ask before it, so the owner sees the context ("they have 6 admins"). In the live workflow the same rule is in the sort prompt: "one ask per thing the rep needs from a different team".

**Why this first:** it was the single biggest cause of slow answers (88 of 365 asks), it hit security asks hardest, and it was what pushed reps back to DMs.

**Before and after, same requests** (every pilot request through each version, nobody skipping the router):

| | v1 | v2 |
|---|---:|---:|
| Median business hours to a first useful answer | 3.7 h | 2.7 h |
| Asks within their answer-by time | 82.5% | 91.2% |
| Right owner first time | 74.5% | 97.8% |
| Reps who had to ask again | 62 | 0 |
| Security asks reaching security without a re-ask | 81.7% | 100% |
| Extra asks | 1.8% | 2.2% |
| Owner writing hours per week | 45.6 h | 38.0 h |

**And in the live weeks:** router share 60%, 65%, 79%; thumbs up 79%; 12 of 13 early reps still using it in weeks 5 and 6.

**What it didn't fix:** the team-wide main metric (3.8 h against a 3.1 h target), because 42 of the 130 requests in weeks 4 to 6 still went the old way.

## Next, ranked

Each bet has a signal and a point to stop, so it can be dropped without an argument.

### 1. Get the last fifth of requests into the router

**Why first:** all three missed targets (M1, G2, A1) come from requests that skipped the router. Router asks already beat the M1 target (3.0 h against 3.1 h).

**What the data says:** in weeks 4 to 6, two reps sent 20 of the 42 DMs. Both missed the kickoff, and one of them stopped using the router after losing an ask in week 2, before v2 shipped.

**The bet:** (a) a Slack message action, "Send to the router", so a presales engineer who gets a DM can pass it on in one click and the rep sees it routed; (b) a 10-minute catch-up with the two reps, showing their own wait times from the old way against the router; (c) a Monday note to each rep with their last week's answer times.

**Signal:** router share ≥ 85% for two weeks; team-wide M1 at or under 3.1 h.
**Stop if:** share is still under 80% after four weeks. Then the problem isn't awareness, and the next step is asking the reps who DM why.

### 2. Score the Claude sort on the hand-written test set

**Why:** every number in this repo uses the keyword stand-in. On 60 hand-written messages it finds 76% of asks and makes up 17% extra. It misses plain-language asks ("how long until they're up and running", "pay by credit card instead of wire") that a model reads easily, but that's an expectation, not a measurement.

**The bet:** Claude (`claude-opus-5-6`, effort low, the prompt in `router/prompts/sort.md`) clears the bar the keyword list misses: ≥ 90% of asks found, ≤ 10% extra, ≥ 85% of messages sorted exactly right.
**How:** `python evals/run_evals.py --live` (about $0.01 a request, 60 requests). Then 100 real messages from #ask-presales in shadow mode, labelled by Dana.
**Stop if:** under 80% of asks found. Then route form requests automatically and post Slack messages to Dana with a suggested sort to confirm.

### 3. Split at a bare "and" (v3_trial, measured, not shipped)

"copperline wants 15% off and their IT needs our SOC 2" has no comma, so v2 keeps it as one ask.

| Hand-written set | v2 | v3_trial |
|---|---:|---:|
| Asks found | 76.4% | 83.3% |
| Extra asks | 16.7% | 15.5% |
| Messages sorted exactly right | 71.7% | 78.3% |

On the template-built pilot messages it changes nothing (97.7% either way).

**Why not shipped:** the hand-written set is the test set, and this change was found by looking at its misses. Shipping it on that evidence would be grading our own homework. It needs a fresh set of messages first. If Claude does the sort (bet 2), this matters only for the offline fallback.
**Signal:** on 50 new hand-written messages, asks found up at least 5 points and extra asks not up.

### 4. Account nicknames

About 1 in 20 messages name the account by a nickname ("HLL", "cedar pt") or an abbreviation the router can't match. Each one waits for the rep to answer "which account?" (median 0.9 business hours in the replay).

**The bet:** an `aliases` column in the accounts table that reps can add to from the "which account?" reply. The next time, the router knows.
**Signal:** "which account?" questions down by half within a month.
**Stop if:** aliases start matching the wrong account (two accounts with the same nickname): then confirm with the rep instead of matching.

### 5. Owner load (proposed)

Presales engineers in the same region get very different loads, and the router routes by region only. A second rule that checks open asks per owner and sends overflow to the least busy engineer would spread the work. Not started: the pilot doesn't model owner load, so there's no evidence yet that it's a problem. First step is to count open asks per owner per day in a real pilot.

## Not doing (for now)

- **Answering reps or customers automatically.** Drafts go to owners. The grounding check only checks numbers, so a wrong claim without a number can get through.
- **Routing customer support tickets.** Different people, different tools, different answer-by times.
- **A web dashboard.** Dana's view in the demo shows what she needs; in production it would be a saved view in the CRM or a weekly Slack post (proposed).
