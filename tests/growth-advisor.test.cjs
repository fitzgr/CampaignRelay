const test = require('node:test');
const assert = require('node:assert/strict');
const { summarize, createView } = require('../docs/growth-advisor.js');
const organic = require('../docs/organic.js');
const ads = require('../docs/ads.js');

const app = { id: 'brushbeats-demo', name: 'BrushBeats', environments: {
  development: { websiteUrl: 'https://development.example/' },
  production: { websiteUrl: 'https://production.example/' }
} };
const input = {
  app, environment: 'development', profile: { primary: 'brushing_completed', type: 'application' },
  analytics: { brushing_completed: 24 }, device: 'mobile', organic, reporting: ads.demoReporting()
};

test('consolidates seven fixture sources and retains independent reporting windows', async t => {
  const fetch = t.mock.method(globalThis, 'fetch', () => assert.fail('Fixture advisor must stay offline'));
  const result = await summarize(input);
  assert.deepEqual(result.evidence.map(item => item.source),
    ['ga4', 'ads', 'search_console', 'lighthouse', 'pagespeed', 'crux', 'ai_discoverability']);
  assert.ok(result.evidence.every(item => item.scope === result.scope && item.origin === 'fixture'));
  assert.equal(result.evidence.find(item => item.source === 'ads').coverage, 'partial');
  assert.notEqual(result.evidence.find(item => item.source === 'ads').period,
    result.evidence.find(item => item.source === 'ga4').period);
  assert.equal(result.ready, false);
  assert.equal(result.recommendations[0].source, 'ads');
  assert.ok(result.recommendations.every(item => item.prompt && item.confidence));
  assert.equal(fetch.mock.callCount(), 0);
});

test('production and missing devices cannot inherit development-only evidence', async () => {
  const production = await summarize({ ...input, environment: 'production', analytics: { brushing_completed: 280 } });
  assert.equal(production.scope.environment, 'production');
  assert.match(production.evidence[0].observation, /280/);
  assert.equal(production.evidence[1].coverage, 'complete');
  assert.ok(production.evidence.slice(2, 6).every(item => item.coverage === 'unavailable'));
  const discovery = production.evidence.find(item => item.source === 'ai_discoverability');
  assert.equal(discovery.scope.environment, 'production');
  assert.ok(production.recommendations.some(item =>
    item.source === 'ai_discoverability' && discovery.checks.some(check => check.id === item.evidenceId)));
  const desktop = await summarize({ ...input, device: 'desktop' });
  assert.equal(desktop.evidence.find(item => item.source === 'crux').coverage, 'unavailable');
  assert.ok(desktop.recommendations.every(item => item.source !== 'crux'));
  await assert.rejects(summarize({ ...input, environment: 'unknown' }), /environment/);
});

test('a slow result from the previous workspace selection cannot replace current evidence', async () => {
  const elements = new Map();
  const element = () => ({
    children: [], addEventListener() {}, value: 'mobile',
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
  let resolveDevelopment;
  const reporting = { report: scope => scope.environment === 'development'
    ? new Promise(resolve => { resolveDevelopment = resolve; })
    : ads.demoReporting().report(scope) };
  const view = createView(document, organic, reporting);
  const pending = view.show(input);
  await view.show({ ...input, environment: 'production', analytics: { brushing_completed: 280 } });
  resolveDevelopment({ coverage: 'unavailable' });
  await pending;
  assert.match(elements.get('growthAdvisorScope').textContent, /production/);
  assert.match(elements.get('growthAdvisorEvidence').children[0].children[1].textContent, /280/);
});
