// What the form (or the Slack bot) shows the rep straight away: who has each ask and by when.
const asks = $('Check the draft').all().map(i => i.json);
return [{ json: {
  request_id: asks[0] && asks[0].request_id,
  asks: asks.map(a => ({ ask: a.ask_text, kind: a.category, owner: a.owner, priority: a.priority,
                         answer_within_business_hours: a.sla_hours, account: a.account_name,
                         needs_account: a.needs_account, draft_for_owner: a.draft ? 'yes' : 'no', repeat_of: a.repeat_of })),
} }];
