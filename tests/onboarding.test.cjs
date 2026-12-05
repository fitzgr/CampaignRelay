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
function makeStore(local = storage()) {
  const context = { window: { localStorage: local }, globalThis: {} };
  vm.runInNewContext(source, context);
  return { store: context.window.CampaignRelayOnboarding.createStore(local), local };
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
  const app = store.add({ ...sample('Safe'), accessToken: 'must-not-store', apiKey: 'must-not-store', oauthCredential: 'must-not-store', environments: { production: { websiteUrl: 'https://prod.example', googleAnalyticsPropertyId: 'ya29.must-not-store', googleAdsCustomerId: 'AIza-must-not-store' }, development: sample('Safe').environments.development } });
  const saved = local.getItem('campaignrelay.demo.apps.v1');
  assert.equal(saved.includes('must-not-store'), false);
  assert.equal(app.environments.production.googleAnalyticsPropertyId, '');
  assert.equal(app.environments.production.googleAdsCustomerId, '');
  assert.deepEqual(Object.keys(app).sort(), ['businessObjective', 'currency', 'demoProfile', 'description', 'environments', 'id', 'monthlyBudgetCAD', 'name', 'primaryConversionGoal', 'timeZone', 'type'].sort());
});
