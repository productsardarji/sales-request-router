# Metrics

How we'd know the sales request router works, what each number means, where it comes from, and what we decided from it. Every number here is computed by [metrics/metrics.sql](metrics/metrics.sql) from the simulated pilot in `data/pilot/` and saved in [metrics/results.json](metrics/results.json). The demo re-runs the same SQL in your browser.

**Read this first:** the pilot is simulated. What the router does with each message is the real routing code run on the message text. How long people take, and whether a rep uses the router or messages someone directly, comes from the rates in [data/sim_rates.csv](data/sim_rates.csv). Those rates are assumptions, written down so they can be argued with.

## 1. The main metric

**M1: median business hours from a rep's message to a first useful answer, over every ask the team sent.**

- **Business hours:** 9 to 5 Eastern, weekdays, holidays off (Labour Day, Truth and Reconciliation Day, Thanksgiving, Remembrance Day). A message sent at 4:30 on Friday and answered at 9:30 on Monday took one hour.
- **Per ask, not per message.** A message with a pricing ask and a security ask counts twice. The security ask is often the slow one, and counting per message would hide it.
- **First useful answer:** the owner's first reply that answers the ask. A "looking into it" doesn't count.
- **Every ask, including the ones that skipped the router.** A router nobody uses helps nobody, so the main metric includes DMs and emails reps sent the old way.
- **Why the median:** a few security questionnaires take days and would swamp a mean. S1 covers the slow tail.

**Target:** half of the before median. **Result:** 6.3 h before, 3.8 h in weeks 4 to 6. 40% faster. **Not met.**

| | Before | Weeks 1-3 (v1) | Weeks 4-6 (v2) |
|---|---:|---:|---:|
| Every ask | 6.3 h | 4.8 h | 3.8 h |
| Through the router | – | 3.7 h | 3.0 h |
| The old way (DM, email, shared channel) | 6.3 h | 5.9 h | 5.6 h |

The router on its own beats the target (3.0 against 3.1). The team-wide number misses because about a fifth of requests still went the old way.

## 2. Drivers, guardrails, adoption

| Id | Metric | How it's counted | Target | Judged on | Result | Met? |
|---|---|---|---|---|---:|---|
| S1 | Asks answered within their answer-by time | Answer time ≤ the ask's answer-by time from data/sla.csv (halved for deals closing within 21 days) | ≥ 85% | weeks 4-6 | 89.8% | Met |
| S2 | Asks that reach the right owner first time | Router asks with no re-ask, no forward and no re-route | ≥ 95% | weeks 4-6 | 97.3% | Met |
| S3 | Drafts the owner uses | Router asks where the owner used the draft | ≥ 50% | weeks 4-6 | 72.7% | Met |
| G1 | Extra asks | Asks the router made that aren't in the message's answer key | ≤ 5% | weeks 4-6 | 2.7% | Met |
| G2 | Security asks that reach security without a re-ask | Every security ask, router or not | ≥ 98% | weeks 4-6 | 93.1% | **Not met** |
| G3 | Owner hours spent writing answers per week | v2 over v1 on the same requests | ≤ 110% | replay | 83% | Met |
| G4 | Claude API cost per request | Token estimates × list prices | ≤ $0.05 | replay v2 | $0.014 | Met |
| A1 | Requests through the router | Share of week 6 requests | ≥ 80% | week 6 | 78.9% | **Not met** |
| A2 | Active reps | Reps with at least one router request in week 6, of 14 | ≥ 12 | week 6 | 12 | Met |
| A3 | Retention | Reps active in weeks 1-2 who are still active in weeks 5-6 | ≥ 90% | weeks 1-2 to 5-6 | 92.3% | Met |
| A4 | Onboarding | Median business days from the kickoff to a rep's first router request | ≤ 2 | pilot | 1.9 | Met |
| A5 | Engagement | Thumbs up on answered router requests | ≥ 75% | weeks 4-6 | 79.2% | Met |

**10 of 13 targets met.** The three misses (M1, G2, A1) all come from requests that skipped the router: they take the old path, and on the old path a security ask hidden at the end of a pricing question is still missed 3 times in 10.

**Counter-metric:** owner hours (G3). A router that finds more asks gives owners more to answer. v2 got 31% more asks to the right owner first time than v1 on the same requests (357 against 272), and owner writing hours still fell 17%, because more answers started from a usable draft.

## 3. Why these targets

| Id | Why |
|---|---|
| M1 | Half is the change a rep would notice and mention without being asked. Less than that and reps won't change habits |
| S1 | 85% is what owners said they could hold (proposed); the other 15% are mostly security questionnaires and contract redlines that need other people |
| S2 | A missed ask is the slowest path (a re-ask takes about 10 business hours to happen); a wrong owner costs about 3 |
| S3 | Below half, drafts are noise and owners stop reading them |
| G1 | Splitting must not make work that isn't there |
| G2 | A security review found late can stall a deal that's already agreed |
| G4 | Under 5 cents a request keeps a year for the whole team under a few hundred dollars |
| A1 to A5 | A tool the team doesn't use can't move M1, so adoption has its own targets |

## 4. The v1 to v2 replay

The pilot ran v1 in weeks 1 to 3 and v2 in weeks 4 to 6, but those weeks had different requests and different adoption. To isolate the change, every pilot request is also replayed through each version with nobody skipping the router, using the same random draws for people's timing. Only the router's output differs.

| Same 277 requests, 365 asks | v1 | v2 |
|---|---:|---:|
| M1 median to first useful answer | 3.7 h | 2.7 h |
| S1 within answer-by time | 82.5% | 91.2% |
| S2 right owner first time | 74.5% | 97.8% |
| S3 drafts used | 50.4% | 69.3% |
| G1 extra asks | 1.8% | 2.2% |
| G2 security asks reaching security without a re-ask | 81.7% | 100% |
| Owner writing hours per week | 45.6 h | 38.0 h |
| Reps who had to ask again | 62 | 0 |

What happened to each ask:

| Path | v1 | v2 |
|---|---:|---:|
| Straight to the right owner | 261 | 339 |
| Rep was asked which account first | 11 | 18 |
| Sent to the wrong team, re-routed | 5 | 8 |
| Hidden inside another team's ask, spotted and forwarded | 26 | 0 |
| Hidden inside another team's ask, rep asked again | 62 | 0 |

"Asked which account" goes up in v2 because v2 finds more asks, and each ask in a message with an unknown account waits for the rep's reply.

## 5. Decision rules

Written before the pilot. The call isn't made by feel.

| If | Then |
|---|---|
| Router asks beat the M1 target but team-wide M1 doesn't | Keep the router; next work is adoption (getting requests out of DMs), not routing |
| S2 under 90% | Fix the sort before anything else |
| G1 over 10% | Roll back the split; owners will mute an over-eager router |
| G2 under 95% on router asks | Stop: security asks go to a person by hand until fixed |
| S3 under 30% for two weeks | Turn drafts off, keep routing |
| A3 under 75% | Interview the reps who stopped before changing anything |

**This pilot:** router asks beat M1 (3.0 h against 3.1 h), team-wide misses (3.8 h). S2, G1, G2 on router asks (100% in the replay, and all 16 security asks that went through the router in weeks 4-6) and S3 are fine. So: keep v2, roll out to the whole team, make the next bet about adoption.

## 6. The simulation's assumptions

All in [data/sim_rates.csv](data/sim_rates.csv). The ones that move the result most:

| Assumption | Value | What happens if it's wrong |
|---|---|---|
| Owner pickup time (presales, deal desk, security, sales ops) | 3, 2.5, 7 and 2 business hours on average | Scales every time number; the v1/v2 difference stays |
| A rep notices a missed ask and asks again after | 10 business hours on average | Drives most of v1's loss |
| The owner who got a hidden ask spots and forwards it | 30% of the time | Higher means v1 looks better |
| Owners pick up high-priority asks twice as fast | Factor 0.5 | Only matters for S1 |
| A draft that cites the right article cuts writing time | 1.1 h → 0.4 h, used 75% of the time | Drives S3 and G3 |
| A rep's chance of using the router again | +10 points after an on-time answer, −15 after a lost ask, +3 a week from teammates | Drives A1 to A3 and the team-wide M1 |
| Before the router, sales ops sorts at 10:00 and 15:00, sends 10% to the wrong owner, spots 70% of second asks | | Sets the baseline |
| A request that skips the router takes the old path | | Probably a little pessimistic: a DM to the right person can be fast |

**Run it with other numbers:** edit the CSV and run `python metrics/run_metrics.py`.

## 7. How a real pilot would measure these (proposed)

| Metric | Source |
|---|---|
| M1, S1 | n8n execution log (when the ask was routed) and the Slack thread (when the owner first replied). The owner marks the reply as an answer with a ✅ reaction |
| M1 before | Four weeks of #ask-presales and DMs to presales, timestamped from Slack's export |
| S2 | Re-route button and "Not mine" in Slack; re-asks spotted by the repeat check |
| S3 | Owner presses "Use the draft" in Slack |
| G1 | Owners press "Not a real ask" |
| A1 | Router requests against messages in #ask-presales plus DMs to presales (a count, not the content) |
| A5 | 👍 / 👎 buttons on the answer |
| Control | Half the reps start in week 1, half in week 4, picked at random within each region |

## 8. The test set behind the sort

The pilot numbers use the keyword stand-in for the Claude sort, on template-built messages where it does well (97.7% of asks found). On 60 hand-written messages it finds 76.4%. Both are in [evals/RESULTS.md](evals/RESULTS.md). Until the Claude sort is scored on the hand-written set, read every pilot number as "if the sort is about this good".
