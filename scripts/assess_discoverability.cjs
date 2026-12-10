/* Local-only bridge to the same evaluator and recommendation contract as the workspace. */
'use strict';

const fs = require('node:fs');
const { advisorEvidence, evaluate } = require('../docs/discoverability.js');
const { discoveryRecommendations } = require('../docs/growth-advisor.js');

try {
  const { scope, input, xml, retrievedAt, fixture } = JSON.parse(fs.readFileSync(0, 'utf8'));
  const checks = evaluate(input, (_body, url) => {
    const sitemap = xml[url];
    if (!sitemap || sitemap.error) throw Error(sitemap?.error || 'No validated XML capture.');
    return sitemap;
  });
  const discovery = advisorEvidence(scope, checks, fixture ? 'fixture' : 'measured', retrievedAt);
  process.stdout.write(JSON.stringify({
    scope, checks, evidence: [discovery.evidence], recommendations: discoveryRecommendations(discovery)
  }));
} catch {
  process.stderr.write('Local discoverability assessment stopped.\n');
  process.exitCode = 2;
}
