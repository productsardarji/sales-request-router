// Check the draft: every number in it must be in an article it cites (or in the rep's own ask), and every cited
// article must exist. A draft that fails reaches the owner as "no draft", with the reason. Same check as
// router/grounding.py.
function numbers(text) {
  const out = new Set();
  for (const m of String(text || '').match(/\$?\d[\d,]*(?:\.\d+)?\s?%?/g) || [])
    out.add(m.replace(/[$, ]/g, '').replace(/\.$/, ''));
  return out;
}
function check(draft, cited, articles, askText) {
  const reasons = [];
  cited = [...new Set(cited || [])];
  const missing = cited.filter(c => !(c in articles));
  if (missing.length) reasons.push("cites an article that doesn't exist: " + missing.join(', '));
  for (const m of String(draft || '').matchAll(/\[(K\d\d)\]/g)) {
    if (!cited.includes(m[1])) { cited.push(m[1]); if (!(m[1] in articles)) reasons.push(`cites an article that doesn't exist: ${m[1]}`); }
  }
  const have = new Set([...numbers(cited.map(c => articles[c] || '').join(' ')), ...numbers(askText)]);
  const plain = new Set([...have].map(h => h.replace(/%$/, '')));
  for (const n of [...numbers(String(draft || '').replace(/\[K\d\d\]/g, ''))].sort()) {
    if (have.has(n) || (!n.endsWith('%') && plain.has(n))) continue;
    reasons.push(`'${n}' isn't in the cited articles`);
  }
  if (draft && !cited.length) reasons.push('cites no article');
  return [reasons.length === 0, reasons];
}
const ARTICLES = Object.fromEntries(KB.map(a => [a.article_id, a.body]));
const asks = $('Route').all();
return $input.all().map((item, i) => {
  const q = { ...asks[i].json };
  delete q.draft_body; delete q._settings;
  const r = item.json || {};
  let draft = null, reason = 'the draft call failed, so there is no draft';
  if (r.stop_reason === 'end_turn' && Array.isArray(r.content)) {
    try {
      const d = JSON.parse(r.content.filter(b => b.type === 'text').map(b => b.text).join(''));
      if (!d.answered) reason = 'the knowledge base does not answer this';
      else {
        const [ok, why] = check(d.draft, d.cited, ARTICLES, q.ask_text);
        if (ok) draft = { text: d.draft, cited: d.cited };
        else reason = 'draft held back: ' + why.join('; ');
      }
    } catch (e) { reason = 'the draft did not come back in the expected shape'; }
  }
  const due = `answer within ${q.sla_hours} business hours` + (q.priority === 'high' ? ' (deal closing soon)' : '');
  const lines = [
    `*${q.category.replace('_', ' ')}* for ${q.owner} (${q.owner_slack}) - ${due}`,
    `From rep ${q.rep_id}: "${q.ask_text}"`,
    q.account_name ? `Account: ${q.account_name}` : 'Account: not found yet, the rep has been asked which one',
    draft ? `Draft (check before sending): ${draft.text}` : `No draft: ${reason}`,
  ];
  if (q.human_only) lines.push('Security ask: a person answers. The draft is only a starting point.');
  if (q.repeat_of) lines.push(`This looks like a repeat of ${q.repeat_of}.`);
  return { json: { ...q, draft, draft_note: draft ? 'ok' : reason, slack_text: lines.join('\n'),
                   _settings: asks[i].json._settings } };
});
