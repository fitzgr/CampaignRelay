const test = require('node:test');
const assert = require('node:assert/strict');
const organic = require('../docs/organic.js');

test('all four business types have distinct synthetic organic and health evidence', t => {
  const network = t.mock.method(globalThis, 'fetch', () => assert.fail('Network is forbidden'));
  const themes = new Set();
  for (const [type, example] of Object.entries(organic.examples)) {
    const report = organic.searchReport(type, 7);
    const monthly = organic.searchReport(type, 28);
    assert.equal(report.status, 'partial');
    assert.equal(report.indexing.page, example.page);
    assert.equal(report.rows[0].label, example.topic);
    assert.equal(monthly.totals.impressions, 4 * report.totals.impressions);
    assert.equal(monthly.totals.ctr, report.totals.ctr);
    assert.ok(monthly.previousEnd < monthly.start);
    assert.equal(new Set(report.rows.map(row => row.dimension)).size, 4);
    const health = organic.websiteHealth(type, 'mobile');
    assert.equal(health.page, example.page);
    assert.ok(health.prompt.includes(example.issue.split(' ')[0]) || health.prompt.includes(example.verify));
    const actions = organic.recommend({ report, health, primaryGoal: 'goal' });
    assert.equal(actions.length, 2);
    assert.ok(actions.every(action => action.cost === 0 && action.evidence && action.verify));
    themes.add(report.rows[0].label);
  }
  assert.equal(themes.size, 4);
  assert.equal(network.mock.callCount(), 0);
});

test('field evidence and mobile/desktop lab evidence remain distinct', () => {
  const mobile = organic.websiteHealth('application', 'mobile');
  const desktop = organic.websiteHealth('application', 'desktop');
  assert.ok(mobile.field.inp > 0);
  assert.notEqual(mobile.field.lcp, mobile.lab.lcp);
  assert.equal(desktop.field, null);
  assert.notEqual(desktop.lab.lcp, mobile.lab.lcp);
  assert.equal(mobile.lab.source, 'PageSpeed Insights v5');
  assert.equal(mobile.localLab.source, 'Local Lighthouse 13.0.0');
  assert.equal(mobile.field.source, 'CrUX API');
  assert.equal(mobile.field.coverage, 'URL-level');
  assert.ok(organic.websitePriorities(mobile).some(action => action.priority === 'Medium'));
  assert.ok(organic.websitePriorities(desktop).every(action => action.priority === 'Lab follow-up'));
  assert.equal(organic.websiteHealth('retail', 'mobile').field, null);
  assert.equal(organic.websiteHealth('other', 'mobile'), null);
});

test('effort limits and sparse evidence suppress speculative recommendations', () => {
  const report = organic.searchReport('local', 7);
  const health = organic.websiteHealth('local', 'mobile');
  assert.ok(organic.recommend({ report, health, primaryGoal: '', effort: 'small' }).every(item => item.effort === 'small'));
  assert.deepEqual(organic.recommend({ report: organic.searchReport('other', 7), health: null, primaryGoal: 'goal' }), []);
  const sparse = { rows: [{ dimension: 'Query', label: 'sparse', impressions: 10, ctr: 0 }] };
  assert.deepEqual(organic.recommend({ report: sparse, health: null, primaryGoal: 'goal' }), []);
  assert.throws(() => organic.searchReport('local', 400), /window/);
});
