// Runs one Code node of n8n/sales-request-router.json outside n8n, with n8n's helpers stubbed:
//   echo '{"node": "Route", "input": [...], "others": {"Normalize": [...]}}' | node tests/n8n/run_code.js
// Used by tests/test_n8n.py and tests/test_grounding.py to check the workflow's JavaScript against the Python and SQL.
const fs = require('fs'), path = require('path');
const wf = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'n8n', 'sales-request-router.json'), 'utf8'));
const req = JSON.parse(fs.readFileSync(0, 'utf8'));
const node = wf.nodes.find(n => n.name === req.node);
const wrap = list => list.map(j => ({ json: j }));
const $input = { all: () => wrap(req.input || []) };
const $ = name => ({ all: () => wrap((req.others || {})[name] || []), first: () => wrap((req.others || {})[name] || [])[0] });
const memory = {};
const $getWorkflowStaticData = () => memory;
let code = node.parameters.jsCode;
if (req.append) code = code.replace(/\nreturn [\s\S]*$/, '\n' + req.append);   // swap the node's return for a test expression
const out = new Function('$input', '$', '$getWorkflowStaticData', code)($input, $, $getWorkflowStaticData);
process.stdout.write(JSON.stringify(Array.isArray(out) ? out.map(x => (x && x.json !== undefined ? x.json : x)) : out));
