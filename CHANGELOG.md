# Changelog

All dates are in the simulated pilot (2026). Numbers from [metrics/results.json](metrics/results.json).

## v2 (live from pilot week 4, Mon, Oct 26)

- **Split each message into asks.** Each part that clearly asks for something gets its own owner and answer-by time; a part with no ask of its own stays with the ask before it. Same requests: median wait 3.7 → 2.7 business hours, re-asks 62 → 0, security asks reaching security without a re-ask 81.7% → 100%.
- The sort prompt says the same thing for the live workflow: one ask per team the rep needs.
- Measured but not shipped: v3_trial, which also splits at a bare "and". See ROADMAP.md.

## v1 (pilot week 1, Mon, Oct 5)

- n8n workflow: webhook in, Claude sort, routing table, Claude draft, grounding check, Slack to owner, note in the CRM, reply to the rep.
- One category and one owner per message.
- Answer-by times from the deal's stage and close date.
- If the Claude API fails, the whole message goes to sales ops.

Fixed before the pilot, found by the evals and tests:
- **Mask the account name before sorting.** "Elmstead Security Patrol wants pricing" read as a security ask (eval E03).
- **Link repeats when the account is unknown.** A nudge on a message whose account wasn't found was routed again as a new request (`tests/test_router.py`).
