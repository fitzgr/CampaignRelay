'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const campaigns = require('../docs/campaign.js');
const ads = require('../docs/ads.js');

const brush = { id: 'brushbeats-demo', currency: 'CAD', primaryConversionGoal: 'brushing_completed' };
const sample = {
  id: 'sample-saas-demo', currency: 'CAD', primaryConversionGoal: 'task_completed',
  businessObjective: 'Help people finish a recurring task'
};
const example = () => campaigns.examples(brush, 'https://brushbeats.ca/')[0];
const memory = () => {
  const entries = new Map();
  return { getItem: key => entries.get(key) ?? null, setItem: (key, value) => entries.set(key, value) };
};

test('computes the same cents-based budget, clicks, conversions and CPA for either budget basis', () => {
  const plan = example();
  plan.budget = 84;
  plan.scenarios.base = { cpc: 0.70, rate: 5 };
  const result = campaigns.calculate(plan);
  assert.equal(result.actualSpend, 0);
  assert.equal(result.daily, 12);
  assert.equal(result.total, 84);
  assert.deepEqual(result.scenarios.base, { cpc: 0.7, rate: 5, clicks: 120, conversions: 6, cpa: 14 });
  assert.deepEqual(campaigns.calculate({ ...plan, budgetBasis: 'daily', budget: 12 }), result);
  assert.ok(result.scenarios.low.clicks < result.scenarios.high.clicks);
});

test('zero conversion or zero budget leaves cost per conversion unavailable', () => {
  const plan = example();
  plan.scenarios.base.rate = 0;
  assert.equal(campaigns.calculate(plan).scenarios.base.cpa, null);
  const zero = campaigns.calculate({ ...plan, budget: 0 });
  assert.equal(zero.scenarios.high.clicks, 0);
  assert.equal(zero.scenarios.high.conversions, 0);
  assert.equal(zero.scenarios.high.cpa, null);
});

test('rejects invalid and missing assumptions before calculating', () => {
  const plan = example();
  for (const invalid of [
    { budget: '' }, { budget: '1e3' }, { budget: 12.345 }, { budget: -1 }, { budget: null },
    { budgetBasis: 'daily', budget: 2000 }, { budgetBasis: 'unknown' }, { days: 1.5 },
    { scenarios: { base: { cpc: 0, rate: 150 } } },
    { scenarios: { ...plan.scenarios, low: { cpc: Infinity, rate: 5 } } },
    { scenarios: { ...plan.scenarios, high: { cpc: 0.7, rate: 100.01 } } }
  ]) assert.throws(() => campaigns.calculate({ ...plan, ...invalid }));
  assert.throws(() => campaigns.normalize({ ...plan, landingPage: 'javascript:alert(1)' }), /HTTP or HTTPS/);
  assert.throws(() => campaigns.normalize({ ...plan, landingPage: 'https://user:secret@example.test' }), /credentials/);
});

test('provides the five BrushBeats promotions and an application-neutral example', () => {
  assert.deepEqual(campaigns.examples(brush, 'https://brushbeats.ca/').map(plan => plan.name), [
    'Brushing with music', 'Better brushing habits', 'Guided flossing', 'Family dental routines',
    'Dental professional awareness'
  ]);
  const [generic] = campaigns.examples(sample, 'https://sample.example/');
  assert.equal(generic.conversionEvent, 'task_completed');
  assert.equal(generic.objective, sample.businessObjective);
});

test('stores multiple reproducible simulation drafts by application, without provider access', () => {
  const store = campaigns.createStore(memory());
  const first = store.save(brush.id, null, example());
  const second = store.save(brush.id, null, { ...example(), name: 'Second draft', budget: 100 });
  assert.notEqual(first.id, second.id);
  assert.equal(store.list(brush.id).length, 2);
  assert.deepEqual(store.list(sample.id), []);
  assert.equal(campaigns.calculate(store.list(brush.id)[1]).total, 100);
  store.save(brush.id, first.id, first, true);
  assert.equal(store.list(brush.id)[0].approved, true);
  assert.throws(() => store.save(brush.id, first.id, { ...first, days: 0 }));
  assert.equal(store.list(brush.id)[0].approved, true);
  store.save(brush.id, first.id, { ...first, budget: 10 });
  assert.equal(store.list(brush.id)[0].approved, false);
  assert.equal(campaigns.calculate(store.list(brush.id)[0]).actualSpend, 0);
});

const scope = (application, environment = 'development', tenant = 'demo-tenant') => (
  { tenant, application, environment }
);

test('isolates applications sharing an account and keeps development and production independent', async () => {
  const model = ads.demoReporting();
  const dev = await model.report(scope(brush.id));
  const prod = await model.report(scope(brush.id, 'production'));
  const other = await model.report(scope(sample.id, 'production'));
  assert.equal(dev.coverage, 'partial');
  assert.equal(dev.totals, null);
  assert.equal(dev.currency, 'CAD');
  assert.equal(dev.freshness, 'fresh');
  assert.equal(prod.freshness, 'delayed');
  assert.equal(prod.currency, 'USD');
  assert.equal(prod.timeZone, 'America/New_York');
  assert.equal(prod.totals.impressions, 2400);
  assert.equal(prod.totals.clicks, 80);
  assert.equal(prod.totals.conversions, 9);
  assert.equal(prod.totals.costMicros, 75000000);
  assert.deepEqual(prod.rows.map(row => row.name), [
    'BrushBeats · Brushing with music', 'BrushBeats · Guided flossing'
  ]);
  assert.equal(other.account, prod.account);
  assert.equal(other.totals.impressions, 1100);
  assert.equal(prod.mapping[0].ga4Event, 'brushing_completed');
  assert.equal(other.mapping[0].ga4Event, null);
  assert.equal((await model.report(scope(brush.id, 'production', 'other-tenant'))).source, 'DISCONNECTED');
});

function minimal() {
  const tenant = 'tenant', environment = 'development', connectionId = 'shared', application = 'app';
  return {
    connections: [{ tenant, environment, id: connectionId, accountKey: 'account', currency: 'CAD', timeZone: 'UTC' }],
    bindings: [{ tenant, environment, application, connectionId }],
    mappings: [{ tenant, environment, application, connectionId, campaignId: 'mapped', name: 'Mapped campaign' }]
  };
}

test('rejects ownership conflicts, cross-environment mappings and duplicate scoped account aliases', () => {
  const model = minimal();
  const binding = { ...model.bindings[0], application: 'other' };
  model.bindings.push(binding);
  model.mappings.push({ ...model.mappings[0], application: 'other' });
  assert.throws(() => ads.createReporting(model, {}), /ownership conflict/);
  const crossed = minimal();
  crossed.bindings[0].environment = 'production';
  assert.throws(() => ads.createReporting(crossed, {}), /environment/);
  const wrongMapping = minimal();
  wrongMapping.mappings[0].connectionId = 'foreign';
  assert.throws(() => ads.createReporting(wrongMapping, {}), /outside the application/);
  const aliases = minimal();
  aliases.connections.push({ ...aliases.connections[0], id: 'alias' });
  assert.throws(() => ads.createReporting(aliases, {}), /Duplicate/);
});

test('rejects revoked and unauthorized bindings before provider invocation', async () => {
  let calls = 0;
  const provider = { readCampaigns: () => { calls++; throw new Error('must not be called'); } };
  const model = minimal();
  model.connections[0].revoked = true;
  const reports = ads.createReporting(model, provider);
  for (const binding of [scope('app', 'development', 'tenant'), scope('foreign', 'development', 'tenant'),
    scope('app', 'production', 'tenant'), scope('app')]) {
    assert.equal((await reports.report(binding)).source, 'DISCONNECTED');
  }
  const bindingRevoked = minimal();
  bindingRevoked.bindings[0].revoked = true;
  assert.equal((await ads.createReporting(bindingRevoked, provider).report(scope('app', 'development', 'tenant'))).source,
    'DISCONNECTED');
  assert.equal(calls, 0);
});

test('rejects foreign rows even if the transport ignores its campaign filter', async () => {
  const model = minimal();
  const reports = ads.createReporting(model, { async readCampaigns(request) {
    assert.deepEqual(request.campaignIds, ['mapped']);
    return { tenant: request.tenant, environment: request.environment, connectionId: request.connectionId,
      currency: 'CAD', timeZone: 'UTC', rows: [
        { campaignId: 'foreign', impressions: 1000, clicks: 50, conversions: 20, costMicros: 7000000 }
      ] };
  } });
  assert.equal((await reports.report(scope('app', 'development', 'tenant'))).source, 'DISCONNECTED');
});

test('reports explicit zero rows but avoids dividing by zero', async () => {
  const model = minimal();
  const reports = ads.createReporting(model, { async readCampaigns(input) {
    return { ...input, currency: 'CAD', timeZone: 'UTC', coverage: 'complete', rows: [
      { campaignId: 'mapped', impressions: 0, clicks: 0, conversions: 0, costMicros: 0 }
    ] };
  } });
  const result = await reports.report(scope('app', 'development', 'tenant'));
  assert.equal(result.totals.impressions, 0);
  assert.equal(result.totals.costMicros, 0);
  assert.equal(result.totals.ctr, null);
  assert.equal(result.totals.averageCpcMicros, null);
  assert.equal(result.totals.costPerConversionMicros, null);
});

test('mock transport rejects mutation requests including validate-only', async () => {
  const mock = ads.fixtureTransport([]);
  assert.equal(ads.readOnlyProvider(mock).mutate, undefined);
  await assert.rejects(mock.request('mutate', { validateOnly: true }), /read-only/);
  await assert.rejects(mock.request('readCampaigns', {
    tenant: 'tenant', environment: 'development', connectionId: 'shared', campaignIds: ['mapped'], validateOnly: true
  }), /Unexpected fixture query/);
});
