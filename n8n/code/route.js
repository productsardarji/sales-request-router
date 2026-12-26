// Route: find the account, pick the owner from the routing rules, set priority and the answer-by time, spot
// repeats, and build the body of the draft call. Same rules as router/router.sql (tests/test_n8n.py checks they agree).
// ACCOUNTS stands in for a CRM lookup: swap it for a HubSpot or Salesforce search node when you connect yours.
const lower = s => String(s || '').toLowerCase();
const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
function findAccount(req) {
  if (req.account_hint && ACCOUNTS.some(a => a.account_id === req.account_hint))
    return [ACCOUNTS.find(a => a.account_id === req.account_hint), 'form'];
  const t = lower(req.text);
  const full = ACCOUNTS.find(a => t.includes(lower(a.name)));
  if (full) return [full, 'full name'];
  const short = ACCOUNTS.find(a => new RegExp('\\b' + esc(lower(a.short_name)) + '\\b').test(t));
  return short ? [short, 'short name'] : [null, null];
}
function route(category, segment, region) {
  let best = null, spec = -1;
  for (const r of RULES) {
    if (r.category !== category) continue;
    if (![segment, '*'].includes(r.segment) || ![region, '*'].includes(r.region)) continue;
    const s = (r.segment !== '*') + (r.region !== '*');
    if (s > spec) { best = r.queue; spec = s; }
  }
  return best;
}
function daysBetween(a, b) { return Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 86400000); }
const memory = $getWorkflowStaticData('global');
memory.recent = (memory.recent || []).filter(x => Date.now() - x.at < SETTINGS_DATA.dedupe_hours * 3600000);
const kb = KB.map(a => `[${a.article_id}] ${a.title}\n${a.body}`).join('\n\n');
return $input.all().map(item => {
  const q = item.json;
  const [acc, foundBy] = findAccount(q);
  const rep = REPS.find(r => r.rep_id === q.rep_id) || {};
  const segment = acc ? acc.segment : 'Mid-market';
  const region = acc ? acc.region : (rep.region || 'East');
  const queue = route(q.category, segment, region);
  const owner = OWNERS.find(o => o.queue === queue);
  const day = String(q.received_at).slice(0, 10);
  const days = acc && acc.opp_close_date ? daysBetween(day, acc.opp_close_date) : null;
  const high = !!acc && ['Proposal', 'Negotiation'].includes(acc.opp_stage) && days !== null && days >= 0 && days <= SETTINGS_DATA.close_window_days;
  const sla = SLA.find(s => s.category === q.category);
  const key = [q.rep_id, acc ? acc.account_id : '', q.category].join('|');
  const prior = q.ask_no === 1 ? memory.recent.find(x => x.key === key) : null;
  if (q.ask_no === 1 && !prior) memory.recent.push({ key, at: Date.now(), request_id: q.request_id });
  return { json: {
    ...q,
    account_id: acc ? acc.account_id : null, account_name: acc ? acc.name : null, account_found_by: foundBy,
    needs_account: !acc, segment, region, queue, owner: owner.owner, owner_role: owner.role, owner_slack: owner.slack,
    priority: high ? 'high' : 'normal', sla_hours: Number(high ? sla.high_hours : sla.normal_hours),
    repeat_of: prior ? prior.request_id : null, human_only: q.category === 'security',
    draft_body: {
      model: q._settings.model, max_tokens: 800, fallbacks: 'default',
      output_config: { effort: 'low', format: { type: 'json_schema', schema: DRAFT_SCHEMA } },
      system: [{ type: 'text', text: DRAFT_PROMPT + '\n\nKNOWLEDGE BASE\n' + kb, cache_control: { type: 'ephemeral' } }],
      messages: [{ role: 'user', content: `<ask category="${q.category}">\n${q.ask_text}\n</ask>` }],
    },
  } };
});
