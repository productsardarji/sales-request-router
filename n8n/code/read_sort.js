// Read the sort: turn Claude's reply into one item per ask. If the call failed, was declined, or didn't match the
// schema, the whole message becomes one "other" ask for sales ops: never dropped, never guessed.
const CATS = ['pricing', 'deal_desk', 'security', 'technical', 'demo', 'other'];
const reqs = $('Normalize').all();
const out = [];
$input.all().forEach((item, i) => {
  const req = { ...reqs[i].json };
  delete req.sort_body;
  const r = item.json || {};
  let asks = null;
  if (r.stop_reason === 'end_turn' && Array.isArray(r.content)) {
    try {
      const text = r.content.filter(b => b.type === 'text').map(b => b.text).join('');
      const parsed = JSON.parse(text);
      const merged = {};
      for (const a of parsed.asks || []) {
        if (!CATS.includes(a.category) || !String(a.ask_text || '').trim()) continue;
        (merged[a.category] = merged[a.category] || []).push(String(a.ask_text).trim());
      }
      asks = Object.entries(merged).map(([category, t]) => ({ category, ask_text: t.join(' / ') }));
    } catch (e) { asks = null; }
  }
  const failed = !asks || !asks.length;
  if (failed) asks = [{ category: 'other', ask_text: req.text }];
  asks.forEach((a, k) => out.push({ json: { ...req, ask_no: k + 1, ...a, sorted_by: failed ? 'fallback' : 'claude' } }));
});
return out;
