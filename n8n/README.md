# The n8n workflow

`sales-request-router.json` is built by `python tools/build_n8n.py` from the CSVs in `data/` and the prompts in `router/prompts/`. Edit those (or `n8n/code/*.js`) and rebuild; don't edit the JSON by hand. `tests/test_n8n.py` fails if the JSON is out of date or its routing stops matching `router/router.sql`.

## Import and try it

1. In n8n: **Workflows → Import from file** and pick `sales-request-router.json`. (Tested on n8n 2.50.20.)
2. Create a credential of type **Header Auth**: name `x-api-key`, value your Anthropic API key. Pick it in the two nodes **Sort with Claude** and **Draft with Claude**.
3. Open **Settings** if you want another model. It's `claude-opus-5-6`, which needs an account with 30-day data retention; under zero data retention use `claude-opus-5-5`.
4. Press **Test workflow**. It runs from **Try it by hand** on a sample message and ends at **What the rep sees** with two asks: pricing for deal desk, security for the security lead.

Without a key the workflow still runs: both Claude calls fail, and the message goes to sales ops as one "other" ask. That's the designed fallback.

## Connect it for real

| Step | What to set |
|---|---|
| Requests in | Point a Slack app's shortcut, a form or an email rule at the webhook: `POST /webhook/sales-request` with JSON `{"text": ..., "rep_id": ..., "channel": "slack", "account_id": optional}` |
| Tell the owner | Set `slack_webhook_url` in **Settings** (a Slack incoming webhook), then turn the node on |
| Log it in the CRM | Add a Header Auth credential `Authorization: Bearer <HubSpot private app token>`, turn the node on. To attach the note to the deal, add an association call (proposed) |
| Accounts | The **Route** node has the sample accounts built in. Replace `findAccount` with a HubSpot or Salesforce search node for real accounts |
| Who owns what | Edit `data/routing_rules.csv`, `owners.csv`, `sla.csv` and rebuild |

## Tested

`tests/n8n/run_e2e.py` imports the workflow into a throwaway n8n, points the two Claude nodes at a stand-in API (`tests/n8n/mock_claude.py`), runs it, and checks 8 things: it finishes; it makes one sort call and one draft call per ask; every call carries the key, the API version and structured output; the pricing ask goes to deal desk with high priority; the security ask goes to the security lead; the pricing draft passes the grounding check; the security draft (which the stand-in gives a wrong year) is held back; and with the API out of reach the message still reaches sales ops. The output of the first run is in `sample_run.json`.

```bash
npm install n8n          # wants Node 24 or newer
N8N="npx n8n" python tests/n8n/run_e2e.py
```

Not tested: the Slack and HubSpot nodes, and a real Claude API call.
