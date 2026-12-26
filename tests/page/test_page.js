// Offline test of index.html: jsdom for the page, Python DuckDB for the SQL (DuckDB-WASM needs a real browser).
//   cd tests/page && npm install jsdom@24 && node test_page.js ../..
// Every button is pressed at least once, and each press must visibly change the page.
const fs = require('fs'), path = require('path'), {spawn} = require('child_process'), readline = require('readline');
const {JSDOM} = require('jsdom');
const ROOT = path.resolve(process.argv[2] || path.join(__dirname, '..', '..'));
const py = spawn('python3', [path.join(__dirname, 'bridge.py')]);
const pending = new Map(); let nid = 0;
readline.createInterface({input: py.stdout}).on('line', l => { const m = JSON.parse(l); const p = pending.get(m.id); pending.delete(m.id); m.err ? p.rej(new Error(m.err)) : p.res(m.ok); });
const call = msg => new Promise((res, rej) => { const id = ++nid; pending.set(id, {res, rej}); py.stdin.write(JSON.stringify({...msg, id}) + '\n'); });
const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8').replace('<script type="module">', '<script>');
const errors = [];
const dom = new JSDOM(html, {runScripts: 'dangerously', url: 'http://localhost/sales-request-router/', pretendToBeVisual: true,
  beforeParse(w) {
    w.__SRR_TEST_DB__ = {version: 'v1.1.1 (python bridge)', init: async () => {}, register: (name, text) => call({op: 'register', name, text}),
      query: sql => call({op: 'query', sql})};
    w.fetch = async f => {
      const p = path.join(ROOT, String(f).replace(/^https?:\/\/[^/]+\/sales-request-router\//, ''));
      if (!fs.existsSync(p)) return {ok: false, text: async () => ''};
      return {ok: true, text: async () => fs.readFileSync(p, 'utf8')};
    };
    w.console.error = (...a) => errors.push(a.map(String).join(' '));
  }});
const w = dom.window, $ = s => w.document.querySelector(s), $$ = s => [...w.document.querySelectorAll(s)];
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(f, ms = 120000) { const t = Date.now(); while (!f()) { if (Date.now() - t > ms) throw new Error('timeout'); await sleep(50); } }
let ok = 0, bad = 0;
const check = (name, cond, detail = '') => { cond ? ok++ : bad++; console.log(`${cond ? 'pass' : 'FAIL'}  ${name}${detail ? '  (' + detail + ')' : ''}`); };
async function press(el) { const n = w.__SRR_DONE__ || 0; el.click(); await until(() => (w.__SRR_DONE__ || 0) > n); await sleep(20); }
const text = s => ($(s) || {textContent: ''}).textContent.replace(/\s+/g, ' ').trim();
const results = JSON.parse(fs.readFileSync(path.join(ROOT, 'metrics', 'results.json'), 'utf8'));
(async () => {
  try {
    await until(() => w.__SRR_READY__ || w.__SRR_ERROR__);
    check('page loads with no error', !w.__SRR_ERROR__ && !errors.length, (w.__SRR_ERROR__ || '') + errors.join(' | '));
    check('badge says simulated and counts targets', /10 of 13 pilot targets met · simulated data/.test(text('#badge')), text('#badge'));
    // Maya
    check('first sample splits into 2 asks', /^2 asks, to Ana G\. and Lena Q\./.test(text('#resTitle')), text('#resTitle'));
    check('first sample: one card per ask', $$('#result .ask').length === 2);
    await press($('#seeV1'));
    check('v1 view: one ask, and the banner names the lost ask', $$('#v1box .ask').length === 1 && /sent all of it to Lena Q\., who covers security\. The pricing ask would have reached Ana G\./.test(text('#v1box')), text('#v1box').slice(0, 160));
    check('v1 view: banner quotes the hidden-ask median', /median of \d+\.\d h/.test(text('#v1box')));
    await press($('#backV2'));
    check('back to v2 clears the v1 box', text('#v1box') === '' && !$('#seeV1').hidden);
    await press($('[data-sample="2"]'));
    check('nickname sample: account not found, rep is asked', /Not found/.test(text('#result')) && /asks Maya first/.test(text('#result')));
    await press($('[data-sample="3"]'));
    check('keyword miss sample goes to sales ops with an honest note', /Dana K\./.test(text('#resTitle')) && /misses plain-language asks/.test(text('#result')));
    await press($('[data-sample="4"]'));
    check('enterprise sample: Copperline pricing is high priority on Oct 27', /deal closes soon/.test(text('#result')) && /Lena Q\./.test(text('#result')));
    $('#msg').value = 'need a demo for Redfern next week'; $('#acct').value = 'A07';
    await press($('#send'));
    check('form account wins over the text', /Stonebridge Rentals/.test(text('#result')) && /found by form/.test(text('#result')) && /Omar H\./.test(text('#result')));
    $('#when').value = '2026-10-06 10:00:00'; $('#acct').value = ''; $('#msg').value = 'harbor lane wants a quote for 180 vehicles';
    await press($('#send'));
    check('send date changes priority (Harbor Lane, Oct 6: closes in 12 days)', /deal closes soon/.test(text('#result')) && /4 business hours/.test(text('#result')));
    const all = $$('#myTable tr').length;
    await press($('[data-mweeks="v1"]'));
    const v1n = $$('#myTable tr').length;
    await press($('[data-mweeks="v2"]'));
    const v2n = $$('#myTable tr').length;
    check("Maya's history filters by weeks", all > v1n && all > v2n && v1n > 1 && v2n > 1 && v1n + v2n - 2 === all - 1, `${all} ${v1n} ${v2n}`);
    check("Maya's history shows DMs and on-time marks", /DM/.test(text('#myTable')) || /✓/.test(text('#myTable')));
    // Theo
    await press($('[data-view="se"]'));
    check('Theo pane shows, others hidden', !$('[data-pane="se"]').hidden && $('[data-pane="rep"]').hidden);
    const before = text('#seTitle'), n0 = +before.match(/(\d+) open/)[1];
    check("Theo's queue has asks with deal context", n0 > 0 && $$('#seQueue .ask').length === n0, before);
    const use = $$('#seQueue [data-act="use"]').find(b => !b.disabled);
    await press(use);
    check('Use the draft closes one ask', +text('#seTitle').match(/(\d+) open/)[1] === n0 - 1 && /Answered with the draft/.test(text('#seQueue')));
    await press($('#seQueue [data-act="own"]'));
    check('Write my own closes another', +text('#seTitle').match(/(\d+) open/)[1] === n0 - 2);
    const sel = $('#seQueue select[data-act="move"]'); sel.value = 'deal_desk';
    { const n = w.__SRR_DONE__; sel.dispatchEvent(new w.Event('change')); await until(() => w.__SRR_DONE__ > n); }
    check('Not mine sends it on and counts a wrong hop', /Sent to Ana G\./.test(text('#seQueue')) && /wrong hop/.test(text('#seQueue')));
    await press($('[data-draft="bad"]'));
    check('made-up number is held back', /Held back: '1000' isn't in the cited articles/.test(text('#checkOut')), text('#checkOut'));
    await press($('[data-draft="good"]'));
    check('correct draft passes', /^Passes/.test(text('#checkOut')));
    await press($('[data-draft="miss"]'));
    check("blind spot is shown, not hidden", /known blind spot/.test(text('#checkOut')));
    $('#draftText').value = 'Pro is $52 per vehicle [K01].'; $('#draftCited').value = '';
    await press($('#runCheck'));
    check('Run the check reads the edited draft (cited id taken from the text)', /^Passes/.test(text('#checkOut')), text('#checkOut'));
    // page check == python check on the eval drafts
    const drafts = require('child_process').execFileSync('python3', ['-c', `import csv,json;print(json.dumps(list(csv.DictReader(open('${ROOT}/evals/drafts.csv')))))`]).toString();
    const kb = Object.fromEntries(JSON.parse(require('child_process').execFileSync('python3', ['-c', `import csv,json;print(json.dumps([[r['article_id'],r['body']] for r in csv.DictReader(open('${ROOT}/data/kb_articles.csv'))]))`]).toString()));
    const agree = JSON.parse(drafts).every(d => { const [o] = w.srrCheck(d.draft, d.cited.split('|').filter(Boolean), kb, d.ask_text); return o === (d.expect_ok !== 'no'); });
    check("the page's grounding check agrees with the evals", agree);
    // Dana
    await press($('[data-view="ops"]'));
    check('main metric cards: before 6.3 h, weeks 4-6 3.8 h', /6\.3 h/.test(text('#m1Cards')) && /3\.8 h/.test(text('#m1Cards')), text('#m1Cards'));
    check('main metric not met, and the reason is adoption', /Not met/.test(text('#m1Note')) && /adoption, not routing/.test(text('#m1Note')));
    check('scorecard: 13 rows, 10 met', $$('#scoreTable tr').length === 14 && /10 of 13/.test(text('#scoreTitle')));
    await press($('[data-role="missed"]'));
    check('Not met filter shows the 3 misses', $$('#scoreTable tr').length === 4 && /M1/.test(text('#scoreTable')) && /G2/.test(text('#scoreTable')) && /A1/.test(text('#scoreTable')));
    await press($('[data-role="adoption"]'));
    check('Adoption filter shows A1 to A5', $$('#scoreTable tr').length === 6);
    const r2 = text('#replayOut');
    await press($('[data-replay="replay_v1"]'));
    check('replay switch changes the numbers (v1 has re-asks)', text('#replayOut') !== r2 && /rep asked again/.test(text('#replayOut')) && /3\.7 h/.test(text('#replayOut')), text('#replayOut').slice(0, 120));
    await press($('[data-replay="replay_v2"]'));
    check('replay v2: 2.7 h, no re-asks', /2\.7 h/.test(text('#replayOut')) && !/rep asked again/.test(text('#replayOut')));
    const wb = text('#weekBars');
    await press($('[data-wk="active_reps"]'));
    check('week bars switch to active reps', text('#weekBars') !== wb && /of 14 reps/.test(text('#weekBars')));
    await press($('[data-wk="thumbs_up"]'));
    check('week bars switch to thumbs up', /Week 6/.test(text('#weekBars')) && !/of 14 reps/.test(text('#weekBars')));
    check('rep table lists 14 reps', $$('#repTable tr').length === 15);
    check('security lock is on and disabled', $('#secLock').checked && $('#secLock').disabled);
    // Under the hood
    await press($('[data-view="hood"]'));
    check('n8n flow shows 12 steps, 2 turned off', $$('#flow span').length === 12 && $$('#flow span.off').length === 2);
    check('step-by-step sort table filled from the last message', $$('#fragTable tr').length > 1);
    await press($('#runEvals'));
    check('evals: 10 of 10 workflow checks pass', /10 of 10 workflow checks pass/.test(text('#evalOut')), text('#evalOut').slice(0, 100));
    const evr = require('child_process').execFileSync('python3', ['-c', `import csv;r=[x for x in csv.DictReader(open('${ROOT}/evals/results.csv')) if x['part']=='sort_golden' and x['metric']=='asks found' and x['version']=='v2'];print(r[0]['value'])`]).toString().trim();
    check('evals in the browser match evals/results.csv (v2 asks found)', text('#evalOut').includes((100 * +evr).toFixed(1) + '%'), evr);
    await press($('#rerun'));
    check('metrics re-run: same numbers as results.json', /Same numbers as metrics\/results.json/.test(text('#rerunNote')), text('#rerunNote'));
    check('no console errors along the way', !errors.length, errors.join(' | '));
  } catch (e) { check('test ran to the end', false, e.stack); }
  console.log(`\n${ok} passed, ${bad} failed`);
  py.kill(); process.exit(bad ? 1 : 0);
})();
