const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'docs', 'onboarding.js'), 'utf8');
function storage() {
  const data = new Map();
  return { getItem: key => data.has(key) ? data.get(key) : null, setItem: (key, value) => data.set(key, String(value)), removeItem: key => data.delete(key) };
}
function makeStore(local = storage(), clock) {
  const context = { window: { localStorage: local,
    CampaignRelayMarketing: require('../docs/marketing.js')
  } };
  vm.runInNewContext(source, context);
  const api = context.window.CampaignRelayOnboarding;
  return { store: api.createStore(local, clock), local, api };
}
const sample = name => ({ name, description: 'Example', type: 'saas', environments: { production: { websiteUrl: 'https://prod.example', googleAnalyticsPropertyId: '111', googleAdsCustomerId: '' }, development: { websiteUrl: 'http://localhost:3000', googleAnalyticsPropertyId: '222', googleAdsCustomerId: '333' } }, businessObjective: 'Activation', primaryConversionGoal: 'task_done', monthlyBudgetCAD: 25, timeZone: 'America/Toronto', currency: 'CAD' });

test('seeds BrushBeats and generic SaaS demo workspaces', () => {
  const { store } = makeStore();
  assert.deepEqual(Array.from(store.list(), app => app.name), ['BrushBeats', 'Sample SaaS']);
});

test('adds, edits and persists separate environment settings', () => {
  const { store, local } = makeStore();
  const app = store.add(sample('New SaaS'));
  store.select(app.id);
  store.setEnvironment('development');
  store.update(app.id, { ...sample('Edited SaaS'), environments: { production: { websiteUrl: 'https://new.example', googleAnalyticsPropertyId: '999', googleAdsCustomerId: '' }, development: { websiteUrl: 'http://localhost:4000', googleAnalyticsPropertyId: '888', googleAdsCustomerId: '' } } });
  const reopened = makeStore(local).store;
  assert.equal(reopened.selected(), app.id);
  assert.equal(reopened.environment(), 'development');
  assert.equal(reopened.get(app.id).environments.production.googleAnalyticsPropertyId, '999');
  assert.equal(reopened.get(app.id).environments.development.googleAnalyticsPropertyId, '888');
});

test('removes an app and prevents deleting the final app', () => {
  const { store } = makeStore();
  const added = store.add(sample('Temporary'));
  store.select(added.id);
  store.remove(added.id);
  assert.equal(store.selected(), 'brushbeats-demo');
  store.remove('sample-saas-demo');
  const remaining = store.list()[0];
  assert.throws(() => store.remove(remaining.id), /at least one/);
});

test('persists no credential, API key or access token fields', () => {
  const { store, local } = makeStore();
  const app = store.add({
    ...sample('Safe'),
    accessToken: 'must-not-store',
    apiKey: 'must-not-store',
    oauthCredential: 'must-not-store',
    marketingProfile: { type: 'saas', apiKey: 'must-not-store' }
  });
  const saved = local.getItem('campaignrelay.demo.apps.v1');
  assert.equal(saved.includes('must-not-store'), false);
  assert.deepEqual(Object.keys(app).sort(), ['businessObjective', 'currency', 'demoProfile', 'description', 'environments', 'id', 'lastSavedAt', 'marketingProfile', 'monthlyBudgetCAD', 'name', 'primaryConversionGoal', 'timeZone', 'type'].sort());
});

test('rejects invalid IDs in either environment without replacing saved settings', () => {
  const { store, local } = makeStore();
  const app = store.add(sample('Saved app'));
  const before = local.getItem('campaignrelay.demo.apps.v1');
  for (const environment of ['production', 'development']) {
    for (const [field, message] of [
      ['googleAnalyticsPropertyId', /GA4 property ID/],
      ['googleAdsCustomerId', /Google Ads customer ID/]
    ]) {
      const invalid = sample('Rejected edit');
      invalid.environments[environment][field] = 'invalid-id';
      assert.throws(() => store.update(app.id, invalid), message);
      assert.throws(() => store.add(invalid), message);
    }
  }
  assert.equal(store.get(app.id).name, 'Saved app');
  assert.equal(local.getItem('campaignrelay.demo.apps.v1'), before);
  assert.equal(makeStore(local).store.get(app.id).environments.development.googleAdsCustomerId, '333');
});

test('repairs and persists a stale application selection on startup', () => {
  const { local } = makeStore();
  local.setItem('campaignrelay.demo.selected.v1', 'deleted-app');
  local.setItem('campaignrelay.demo.environment.v1', 'development');
  const { store } = makeStore(local);
  assert.equal(store.selected(), store.list()[0].id);
  assert.equal(store.get(store.selected()).name, 'BrushBeats');
  assert.equal(local.getItem('campaignrelay.demo.selected.v1'), store.selected());
  assert.equal(store.environment(), 'development');
});

test('recovers valid records and nested settings from malformed browser data', () => {
  const local = storage();
  local.setItem('campaignrelay.demo.apps.v1', JSON.stringify([
    null, false, [], { id: 'nameless' },
    { id: 'saved', ...sample('Saved app') },
    { id: 'saved', ...sample('Duplicate') },
    { id: 'partial', name: 'Partial app', environments: {
      production: { websiteUrl: 'https://valid.example', googleAnalyticsPropertyId: {} },
      development: null
    } }
  ]));
  local.setItem('campaignrelay.demo.selected.v1', 'saved');
  const { store } = makeStore(local);
  assert.deepEqual(Array.from(store.list(), app => app.name), ['Saved app', 'Partial app']);
  assert.equal(store.selected(), 'saved');
  assert.equal(store.get('saved').environments.production.googleAnalyticsPropertyId, '111');
  assert.equal(store.get('partial').environments.production.websiteUrl, 'https://valid.example');
  assert.equal(store.get('partial').environments.production.googleAnalyticsPropertyId, '');
  assert.equal(store.get('partial').environments.development.websiteUrl, '');
  assert.equal(JSON.parse(local.getItem('campaignrelay.demo.apps.v1')).length, 2);
});

test('restores demo apps when browser storage contains no recoverable records', () => {
  const local = storage();
  local.setItem('campaignrelay.demo.apps.v1', '[null, {}]');
  const { store } = makeStore(local);
  assert.deepEqual(Array.from(store.list(), app => app.name), ['BrushBeats', 'Sample SaaS']);
  assert.equal(store.selected(), 'brushbeats-demo');
});

test('migrates existing applications without fabricating save or connection dates', () => {
  const local = storage();
  const old = { ...sample('Existing app'), id: 'existing' };
  local.setItem('campaignrelay.demo.apps.v1', JSON.stringify([old]));
  local.setItem('campaignrelay.demo.selected.v1', old.id);
  local.setItem('campaignrelay.demo.environment.v1', 'development');
  const { store } = makeStore(local);
  const app = store.get(old.id);
  assert.equal(app.lastSavedAt, null);
  assert.equal(app.environments.development.ga4Connection, null);
  assert.equal(app.environments.development.googleAnalyticsPropertyId, '222');
  assert.equal(app.environments.development.googleAdsCustomerId, '333');
  assert.equal(app.environments.production.websiteUrl, 'https://prod.example');
  assert.equal(store.selected(), old.id);
  assert.equal(store.environment(), 'development');
});

test('uses the successful save timestamp and formats it in Toronto', () => {
  let now = Date.parse('2026-07-05T12:30:00Z');
  const { store, local, api } = makeStore(storage(), () => now);
  const saved = store.add(sample('Timestamp'));
  assert.equal(saved.lastSavedAt, '2026-07-05T12:30:00.000Z');
  assert.match(api.formatToronto(saved.lastSavedAt), /8:30:00 a\.m\.|8:30:00 AM/);
  assert.match(api.formatToronto(saved.lastSavedAt), /EDT.*America\/Toronto/);
  now += 1000;
  const invalid = sample('Invalid edit');
  invalid.environments.development.googleAnalyticsPropertyId = 'invalid';
  assert.throws(() => store.update(saved.id, invalid), /GA4 property ID/);
  assert.equal(makeStore(local).store.get(saved.id).lastSavedAt, saved.lastSavedAt);
  assert.equal(store.update(saved.id, sample('Updated')).lastSavedAt, '2026-07-05T12:30:01.000Z');
});

function binding(property, stream = property.streams[0]) {
  return {
    googleAnalyticsPropertyId: property.id,
    googleAnalyticsStreamId: stream.id,
    googleAnalyticsMeasurementId: stream.measurementId
  };
}

test('simulates independent property bindings, failures and authorization expiry', () => {
  const { api } = makeStore();
  const now = Date.parse('2026-12-05T12:00:00Z');
  const production = api.discoverProperties('production')[0];
  const development = api.discoverProperties('development')[0];
  const prodConfig = binding(production);
  prodConfig.ga4Connection = api.simulatedTest('production', prodConfig, now);
  assert.equal(api.connectionState(prodConfig, now).label, 'Simulated connection verified');
  assert.equal(api.connectionState(prodConfig, now).lastSuccessfulAt, '2026-12-05T12:00:00.000Z');
  assert.equal(api.connectionState(prodConfig, now + 86400000).label, 'Simulated authorization expired');
  assert.equal(api.simulatedTest('development', prodConfig, now).failure, 'unmatched');

  const devConfig = binding(development, development.streams[1]);
  devConfig.ga4Connection = api.simulatedTest('development', devConfig, now);
  assert.equal(api.connectionState(devConfig, now).label, 'Test failed');
  assert.match(api.connectionState(devConfig, now).detail, /temporarily unavailable/);
  assert.equal(api.connectionState(devConfig, now).lastSuccessfulAt, null);
  devConfig.googleAnalyticsStreamId = '';
  assert.equal(api.connectionState(devConfig, now).label, 'Not tested');
  assert.equal(api.simulatedTest('development', devConfig, now).failure, 'incomplete');
});

test('persists only connection evidence matching the saved property and stream', () => {
  const { store, local, api } = makeStore();
  const sampleApp = sample('Connections');
  const production = binding(api.discoverProperties('production')[0]);
  production.ga4Connection = api.simulatedTest('production', production);
  const development = binding(api.discoverProperties('development')[1]);
  development.ga4Connection = api.simulatedTest('development', development);
  development.ga4Connection.oauthToken = 'must-not-store';
  Object.assign(sampleApp.environments.production, production);
  Object.assign(sampleApp.environments.development, development);
  const saved = store.add(sampleApp);
  const restored = makeStore(local).store.get(saved.id);
  assert.equal(restored.environments.production.ga4Connection.binding, production.ga4Connection.binding);
  assert.equal(restored.environments.development.ga4Connection.binding, development.ga4Connection.binding);
  assert.equal(local.getItem('campaignrelay.demo.apps.v1').includes('must-not-store'), false);

  restored.environments.development.googleAnalyticsPropertyId = '123';
  const edited = store.update(saved.id, restored);
  assert.equal(edited.environments.development.ga4Connection, null);
  assert.equal(edited.environments.production.ga4Connection.binding, production.ga4Connection.binding);
});
