// Settings: the few things you change after importing. Everything below this node reads them.
const SETTINGS = {
  claude_url: 'https://api.anthropic.com/v1/messages',
  model: 'claude-opus-5-6',          // needs 30-day data retention on the account; under zero data retention use claude-opus-5-5
  slack_webhook_url: 'https://hooks.slack.com/services/REPLACE/ME',   // used by "Tell the owner", which ships turned off
  hubspot_notes_url: 'https://api.hubapi.com/crm/v3/objects/notes',  // used by "Log it in the CRM", which ships turned off
};
return $input.all().map(item => ({ json: { ...item.json, _settings: SETTINGS } }));
