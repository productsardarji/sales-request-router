// Normalize: one shape for every way a request comes in (form, Slack, email), plus the body of the sort call.
return $input.all().map((item, i) => {
  const b = item.json.body || item.json;
  const text = String(b.text || b.message || '').slice(0, 4000);
  const req = {
    request_id: String(b.request_id || `N${Date.now()}-${i}`),
    received_at: String(b.received_at || new Date().toISOString()),
    channel: String(b.channel || 'form'),
    rep_id: String(b.rep_id || ''),
    text,
    account_hint: String(b.account_id || b.account_hint || ''),
    _settings: item.json._settings,
  };
  req.sort_body = {
    model: req._settings.model, max_tokens: 1000, fallbacks: 'default',
    output_config: { effort: 'low', format: { type: 'json_schema', schema: SORT_SCHEMA } },
    system: SORT_PROMPT,
    messages: [{ role: 'user', content: `<request>\n${text}\n</request>` }],
  };
  return { json: req };
});
