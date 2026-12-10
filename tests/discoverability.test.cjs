const test = require('node:test');
const assert = require('node:assert/strict');
const { assessment, capture, evaluate, fixture, parseRobots, robotsDecision, validArdEntry,
  createView } = require('../docs/discoverability.js');

const scope = environment => ({ tenant: 'demo-tenant', application: 'fixture', environment });
const rows = result => Object.fromEntries(result.map(row => [row.id, row]));
const production = type => fixture(type, 'production', false);

test('all four profiles have independently scoped policies, fixture evidence and comparison', t => {
  const fetch = t.mock.method(globalThis, 'fetch', () => assert.fail('Synthetic assessments must stay offline'));
  for (const type of ['application', 'retail', 'local', 'saas']) {
    const devScope = scope('development');
    const dev = assessment(devScope, type);
    const prod = assessment(scope('production'), type);
    assert.equal(dev.evidence.scope, devScope);
    assert.equal(dev.evidence.origin, 'fixture');
    assert.notEqual(dev.originUrl, prod.originUrl);
    assert.equal(dev.recommendations.length, 0);
    for (const id of ['traditional', 'ai_search', 'training', 'agent_access', 'sitemap-0']) {
      assert.equal(rows(dev.before)[id].status, 'intentionally_blocked', type + ' ' + id);
    }
    assert.equal(rows(prod.before).traditional.status, 'passed');
    assert.equal(rows(prod.before).training.status, 'intentionally_blocked');
    assert.ok(prod.comparison.length);
    assert.ok(prod.recommendations.every(action => action.prompt && action.evidence));
  }
  assert.equal(fetch.mock.callCount(), 0);
});

test('robots groups combine and longest octet match wins with allow on ties', () => {
  const { groups, managed, malformed } = parseRobots([
    '# BEGIN Cloudflare Managed content', 'User-agent: *', 'Disallow: /',
    'Content-Signal: search=yes, ai-train=no', '# END Cloudflare Managed content',
    'User-agent: OAI-SearchBot', 'Disallow: /private', 'Allow: /private/info$',
    'User-agent: oai-searchbot', 'Allow: /private', 'Disallow: /item*secret',
    'Disallow: /caf%C3%A9', 'Disallow: /%7Etest', 'Disallow: /asset*.pdf$'
  ].join('\n'));
  assert.equal(malformed, false);
  assert.equal(managed.length, 3);
  for (const [agent, path, expected] of [
    ['Googlebot', '/', 'disallow'], ['OAI-SearchBot', '/', 'allow'],
    ['OAI-SearchBot', '/private', 'allow'], ['OAI-SearchBot', '/private/info', 'allow'],
    ['OAI-SearchBot', '/item/topsecret', 'disallow'], ['OAI-SearchBot', '/café', 'disallow'],
    ['OAI-SearchBot', '/~test', 'disallow'], ['OAI-SearchBot', '/asset/report.pdf', 'disallow'],
    ['OAI-SearchBot', '/asset/report.pdf/extra', 'allow']
  ]) assert.equal(robotsDecision(groups, agent, path).key, expected);
});

test('delivery validation handles redirects, invalid MIME, HTML fallback and unobserved responses', () => {
  const input = production('application');
  const { responses, origin } = input;
  const get = (path, missing) => capture(input, path, ['text/plain'], missing);
  responses['/a'] = { status: 302, location: '/b' };
  responses['/b'] = { status: 200, type: 'text/plain; charset=utf-8', body: '# Title' };
  assert.match(get('/a').evidence, /302.*200/);
  assert.equal(get('/a').url, origin + '/b');
  responses['/b'] = { status: 301, location: '/a' };
  assert.equal(get('/a').status, 'failed');
  responses['/a'].location = 'https://external.example/path';
  assert.equal(get('/a').status, 'failed');
  assert.equal(get('/unknown').status, 'unavailable');
  responses['/b'] = { status: 200, type: 'text/plain', body: '<!DOCTYPE html><html></html>' };
  assert.match(get('/b').detail, /SPA fallback/);
  responses['/b'] = { status: 200, type: 'application/octet-stream', body: 'Text' };
  assert.match(get('/b').detail, /content type/);
  responses['/b'] = { status: 503 };
  assert.equal(get('/b').status, 'unavailable');
  responses['/b'] = { status: 404 };
  assert.equal(get('/b', 'optional').status, 'optional');
});

test('sitemap discovery visits captured indexes and flags robots conflicts', () => {
  const input = production('application');
  input.responses['/robots.txt'].body += '\nUser-agent: Googlebot\nDisallow: /private';
  input.responses['/child.xml'] = { ...input.responses['/sitemap.xml'] };
  const parser = (body, url) => url.endsWith('/sitemap.xml')
    ? { index: true, locations: [input.origin + '/child.xml'] }
    : { index: false, locations: [input.origin + '/private'] };
  const checks = rows(evaluate(input, parser));
  assert.equal(checks['sitemap-0'].status, 'passed');
  assert.equal(checks['sitemap-0-child-0'].status, 'failed');
  assert.match(checks['sitemap-0-child-0'].detail, /blocked for Googlebot/);
});

test('manifest schema, rel discovery, optional absence and metadata-only capability evidence', () => {
  const entry = { identifier: 'urn:air:fixture.example:docs:mcp', displayName: 'Docs', type: 'application/json',
    data: {}, '@context': { other: 'https://other.example/' }, 'other:key': 'extension' };
  assert.equal(validArdEntry(entry), true);
  assert.equal(validArdEntry({ ...entry, url: 'https://fixture.example/' }), false);
  assert.equal(validArdEntry({ ...entry, identifier: 'invalid' }), false);
  assert.equal(validArdEntry({ ...entry, representativeQueries: [12] }), false);
  assert.equal(validArdEntry({ ...entry, TrustManifest: { identity: 'did:example:publisher', provenance: [{}] } }), false);
  const before = rows(evaluate(production('saas')));
  assert.equal(before.ard.status, 'failed');
  assert.match(before.ard.detail, /Malformed ARD JSON/);
  const repaired = fixture('saas', 'production', true);
  const after = rows(evaluate(repaired));
  assert.equal(after['ard-link-0'].status, 'passed');
  assert.match(after.ard.evidence, /302.*200/);
  for (const id of ['mcp', 'a2a', 'skills', 'audit-PageSpeed-llms-txt']) assert.equal(after[id].status, 'passed');
  assert.equal(rows(evaluate(production('retail'))).llms.status, 'optional');
  repaired.homepage.headLinks[0].href = 'https://elsewhere.example/ard.json';
  assert.equal(rows(evaluate(repaired))['ard-link-0'].status, 'failed');
});

test('audit states depend on observed category, engine and supported runtime', () => {
  const retail = rows(evaluate(production('retail')));
  assert.equal(retail['audit-Lighthouse'].status, 'unsupported');
  assert.equal(retail['audit-PageSpeed'].status, 'unavailable');
  const local = rows(evaluate(production('local')));
  assert.equal(local['audit-Lighthouse-webmcp-registered-tools'].status, 'not_applicable');
  assert.equal(local['audit-Lighthouse-agent-accessibility-tree'].status, 'failed');
  assert.equal(local.webmcp.status, 'unsupported');
  assert.equal(rows(evaluate(fixture('local', 'production', true))).webmcp.status, 'passed');
  const redirected = production('local');
  redirected.audits.Lighthouse.finalDisplayedUrl = 'https://dev.local.example/book';
  assert.equal(rows(evaluate(redirected))['audit-Lighthouse'].status, 'unavailable');
});

test('comparison records remediation and regressions; prompts can be copied', async () => {
  const retail = assessment(scope('production'), 'retail');
  assert.equal(retail.comparison.find(row => row.previous?.id === 'training').change, 'Regression');
  const app = assessment(scope('production'), 'application');
  assert.equal(app.comparison.find(row => row.previous?.id === 'ai_search').change, 'Failure cleared');
  const elements = new Map();
  const element = () => ({
    children: [], append(...nodes) { this.children.push(...nodes); },
    replaceChildren(...nodes) { this.children = nodes; }, setAttribute() {},
    addEventListener(name, handler) { this[name] = handler; }
  });
  const document = { createElement: element, getElementById(id) {
    if (!elements.has(id)) elements.set(id, element());
    return elements.get(id);
  } };
  let copied;
  createView(document, { async writeText(value) { copied = value; } }).show(app, 'BrushBeats');
  const [action] = elements.get('discoverabilityActions').children;
  await action.children[2].children[2].click();
  assert.equal(copied, app.recommendations[0].prompt);
  assert.match(elements.get('discoverabilityScope').textContent, /PRODUCTION/);
});
