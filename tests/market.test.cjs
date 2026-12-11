const test = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const vm = require('node:vm');
const market = require('../docs/market.js');
const campaigns = require('../docs/campaign.js');
const { examples } = require('../docs/marketing.js');
const { summarize } = require('../docs/growth-advisor.js');
const organic = require('../docs/organic.js');
const ads = require('../docs/ads.js');

const app = {
  id: 'brushbeats-demo', name: 'BrushBeats', currency: 'CAD',
  environments: {
    development: { websiteUrl: 'https://dev.example/' },
    production: { websiteUrl: 'https://prod.example/' }
  }
};
const scope = { tenant: 'demo-tenant', application: app.id, environment: 'development' };

test('all four profiles have deterministic discovery, labeled evidence and linked opportunities', t => {
  const fetch = t.mock.method(globalThis, 'fetch', () => assert.fail('Market fixtures must stay offline'));
  for (const { profile } of examples) {
    const input = market.defaults(profile);
    const report = market.discover(scope, profile.type, input);
    assert.deepEqual(market.discover(scope, profile.type, input), report);
    assert.equal(report.evidence.scope, scope);
    assert.equal(report.evidence.origin, 'fixture');
    assert.equal(report.evidence.coverage, 'complete');
    assert.ok(report.rows.some(row => row.relationship === 'Related keyword'));
    assert.ok(report.opportunities.length);
    for (const opportunity of report.opportunities) {
      const row = report.rows.find(row => row.id === opportunity.evidenceId);
      assert.equal(row.keyword, opportunity.keyword);
      assert.ok(row.demand > 0);
      assert.ok(row.bid.max > row.bid.min);
      assert.equal(row.bid.currency, 'CAD');
      assert.equal(row.trend.length, 12);
      assert.equal(Math.max(...row.trend.map(point => point.value)), 100);
    }
  }
  assert.equal(fetch.mock.callCount(), 0);
});

test('unsupported targeting and seeds stay unavailable and mixed seeds have partial coverage', () => {
  const input = market.defaults(examples[0].profile);
  const mixed = market.discover(scope, 'application', { ...input, seeds: '  BRUSHING TIMER , brushing timer\nunknown' });
  assert.equal(mixed.evidence.coverage, 'partial');
  assert.deepEqual(mixed.missing, ['unknown']);
  for (const changes of [{ geography: 'France' }, { language: 'French' }, { seeds: 'unknown' }]) {
    const report = market.discover(scope, 'application', { ...input, ...changes });
    assert.equal(report.evidence.coverage, 'unavailable');
    assert.deepEqual(report.rows, []);
    assert.deepEqual(report.opportunities, []);
  }
  assert.throws(() => market.discover(scope, 'application', { ...input, seeds: ' , ' }), /1–8/);
  assert.throws(() => market.discover({ ...scope, environment: 'preview' }, 'application', input), /scope/);
});

test('campaign transfer retains independent assumptions and scoped saved drafts', () => {
  const report = market.discover(scope, 'application', market.defaults(examples[0].profile));
  const opportunity = report.opportunities[0];
  const [template] = campaigns.examples(app, app.environments.development.websiteUrl);
  const draft = market.campaignDraft(app, 'development', report, opportunity, template);
  assert.equal(draft.keywords, opportunity.keyword);
  assert.equal(draft.landingPage, app.environments.development.websiteUrl);
  assert.deepEqual(draft.scenarios, template.scenarios);
  assert.equal(campaigns.calculate(draft).actualSpend, 0);
  assert.throws(() => market.campaignDraft(app, 'production', report, opportunity, template), /scope denied/);
  const storage = new Map();
  const plans = campaigns.createStore({ getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value) });
  const legacy = plans.save(app.id, null, template);
  const dev = plans.save(app.id, null, draft, false, 'development');
  const prod = plans.save(app.id, null, { ...template, landingPage: app.environments.production.websiteUrl }, false, 'production');
  assert.deepEqual(plans.list(app.id, 'development'), [legacy, dev]);
  assert.deepEqual(plans.list(app.id, 'production'), [prod]);
});

test('Growth Advisor includes only matching-scope keyword evidence and preserves readiness', async () => {
  const profile = examples[0].profile;
  const prodScope = { ...scope, environment: 'production' };
  const input = { app, profile, environment: 'production', analytics: {}, device: 'mobile', organic, reporting: ads.demoReporting() };
  const query = market.defaults(profile);
  const dev = market.discover(scope, profile.type, query);
  const prod = market.discover(prodScope, profile.type, query);
  const denied = await summarize({ ...input, marketReport: dev });
  assert.ok(!denied.evidence.some(item => item.source === 'market_keywords'));
  const result = await summarize({ ...input, marketReport: prod });
  assert.equal(result.evidence.find(item => item.source === 'market_keywords').scope, result.scope);
  assert.deepEqual(result.checks, denied.checks);
  assert.ok(result.recommendations.some(item => item.source === 'market_keywords'
    && prod.rows.some(row => row.id === item.evidenceId)));
});

test('Market Research view keeps applied queries separate across environments and workspaces', () => {
  const elements = new Map();
  const element = () => ({
    children: [], setAttribute() {},
    replaceChildren(...children) { this.children = children; },
    append(...children) { this.children.push(...children); }
  });
  const document = {
    createElement: element,
    getElementById(id) {
      if (!elements.has(id)) elements.set(id, element());
      return elements.get(id);
    }
  };
  const form = document.getElementById('marketForm');
  form.elements = { seeds: {}, geography: {}, language: {} };
  const sandbox = { CampaignRelayMarket: market };
  vm.runInNewContext(readFileSync(require.resolve('../docs/market-ui.js'), 'utf8'), sandbox);
  const transfers = [];
  const view = sandbox.CampaignRelayMarketUI.create(document, (...args) => transfers.push(args));
  const profile = examples[0].profile;
  const submit = () => form.onsubmit({ preventDefault() {} });
  view.show(app, 'development', profile);
  form.elements.seeds.value = 'brushing timer, unknown';
  submit();
  assert.equal(view.report(app, 'development', profile).evidence.coverage, 'partial');
  assert.match(elements.get('marketStatus').textContent, /^Partial seed coverage/);

  view.show(app, 'production', profile);
  assert.equal(form.elements.seeds.value, market.defaults(profile).seeds);
  const firstOpportunity = elements.get('marketOpportunities').children[0];
  firstOpportunity.children.at(-1).onclick();
  assert.equal(transfers[0][1], 'production');
  assert.equal(transfers[0][2].evidence.scope.environment, 'production');
  form.elements.language.value = 'French';
  submit();
  assert.equal(elements.get('marketResults').hidden, true);
  assert.match(elements.get('marketStatus').textContent, /^Unavailable/);
  assert.equal(elements.get('marketOpportunities').children.length, 0);

  view.show({ ...app, id: 'other-app' }, 'development', profile);
  assert.equal(form.elements.seeds.value, market.defaults(profile).seeds);
  view.show(app, 'development', profile);
  assert.equal(form.elements.seeds.value, 'brushing timer, unknown');
  assert.equal(elements.get('marketResults').hidden, false);
});
