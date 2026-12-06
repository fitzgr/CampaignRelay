const test = require('node:test');
const assert = require('node:assert/strict');
const marketing = require('../docs/marketing.js');
const campaigns = require('../docs/campaign.js');
const onboarding = require('../docs/onboarding.js');

const scope = { tenant: 'demo-tenant', application: 'arbitrary-app', environment: 'development' };
const service = profile => marketing.createIntelligence({ scope, profile });
const ideas = profile => service(profile).execute('suggest_campaigns', { scope });
const storage = () => {
  const values = new Map();
  return { getItem: key => values.get(key), setItem: (key, value) => values.set(key, value) };
};

test('four business types generate scoped, reproducible, editable suggestions without provider requests', t => {
  const network = t.mock.method(globalThis, 'fetch', () => assert.fail('Network is forbidden'));
  const conversionGoals = [];
  for (const { profile } of marketing.examples) {
    const proposals = ideas(profile);
    assert.deepEqual(proposals, ideas(profile));
    assert.equal(proposals.length, 5);
    assert.equal(new Set(proposals.map(idea => idea.draft.channel)).size, 3);
    const first = proposals[0];
    conversionGoals.push(first.draft.conversionEvent);
    assert.ok(first.draft.keywords.includes(profile.offerings));
    assert.equal(first.draft.audience, profile.audience);
    assert.equal(first.draft.geography, profile.markets);
    assert.equal(first.draft.landingPage, profile.landingPages);
    assert.ok(first.readiness.includes('unverified'));
    assert.ok(first.evidence.includes(profile.description));
    for (const { draft } of proposals) {
      assert.doesNotThrow(() => campaigns.normalize(draft));
      assert.equal(campaigns.calculate(draft).actualSpend, 0);
    }
    assert.equal(proposals[1].draft.conversionValue, null);
  }
  assert.deepEqual(conversionGoals, ['brushing_completed', 'purchase', 'booking_confirmed', 'trial_started']);
  assert.equal(network.mock.callCount(), 0);
});

test('intelligence rejects mismatched scopes and all unrecognized or write operations', () => {
  const intelligence = service(marketing.examples[0].profile);
  for (const attribute of Object.keys(scope)) {
    assert.throws(() => intelligence.execute('suggest_campaigns', { scope: { ...scope, [attribute]: 'foreign' } }), /scope denied/i);
  }
  assert.throws(() => intelligence.execute('create_campaign', { scope }), /unsupported/i);
  assert.throws(() => intelligence.execute('__proto__', { scope }), /unsupported/i);
  assert.throws(() => intelligence.execute('suggest_campaigns', { scope, budget: -10 }), /budget/i);
  assert.equal(intelligence.execute('get_campaign_performance', { scope }).status, 'unavailable');
  assert.equal(intelligence.execute('analyze_growth', { scope }).status, 'unavailable');
});

test('missing setup and profile evidence do not become measured outcomes', () => {
  const intelligence = service({ type: 'other' });
  const [idea] = intelligence.execute('suggest_campaigns', { scope });
  assert.equal(idea.draft.conversionEvent, '');
  assert.equal(idea.draft.landingPage, '');
  assert.match(idea.readiness, /define a primary/i);
  assert.throws(() => campaigns.normalize(idea.draft), /complete each/i);
});

test('profile updates preserve existing applications, separate environment settings and legacy drafts', () => {
  const local = storage();
  const apps = onboarding.createStore(local);
  const original = apps.list()[0];
  const plans = campaigns.createStore(local);
  const draft = plans.save(original.id, null, ideas(marketing.examples[0].profile)[0].draft);
  const profile = marketing.examples[1].profile;
  apps.update(original.id, { ...original, marketingProfile: profile });
  const persisted = onboarding.createStore(local).get(original.id);
  assert.deepEqual(persisted.marketingProfile, profile);
  assert.deepEqual(persisted.environments, original.environments);
  assert.deepEqual(plans.list(original.id), [draft]);
  assert.throws(() => apps.update(original.id, { ...original, marketingProfile: {
    ...profile, website: 'https://user:secret@example.test'
  } }), /without credentials/);
  assert.deepEqual(apps.get(original.id).marketingProfile, profile);
  const { marketingProfile, ...legacyUpdate } = persisted;
  apps.update(original.id, { ...legacyUpdate, name: 'Updated name' });
  assert.deepEqual(apps.get(original.id).marketingProfile, marketingProfile);
});

test('modeled conversion value is optional and never authorizes spending', () => {
  const draft = ideas(marketing.examples[1].profile)[0].draft;
  const intelligence = service(marketing.examples[1].profile);
  const projection = intelligence.execute('simulate_campaign', { scope, draft });
  assert.equal(projection.actualSpend, 0);
  assert.equal(projection.scenarios.base.modeledValue, 27);
  assert.equal(projection.scenarios.base.valueToCost, 0.54);
  assert.equal(intelligence.execute('compare_scenarios', { scope, draft: { ...draft, budget: 0 } }).base.valueToCost, null);
  assert.equal(campaigns.calculate({ ...draft, conversionValue: 0 }).scenarios.base.modeledValue, 0);
  assert.equal(campaigns.calculate({ ...draft, conversionValue: '' }).scenarios.base.modeledValue, undefined);
  assert.throws(() => campaigns.calculate({ ...draft, conversionValue: '0.333' }), /conversion value/i);
});
