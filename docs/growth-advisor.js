/* Consolidate scoped fixture evidence without joining provider totals. */
(function (root) {
  'use strict';

  const sources = {
    ga4: 'GA4', ads: 'Google Ads', search_console: 'Search Console',
    lighthouse: 'Local Lighthouse', pagespeed: 'PageSpeed Insights', crux: 'CrUX',
    ai_discoverability: 'AI Discoverability & Agent Readiness', market_keywords: 'Market Research'
  };
  const snapshot = '2026-12-06T12:00:00Z';
  const weekly = '2026-11-29 through 2026-12-05';
  const label = { complete: 'Complete', partial: 'Partial', unavailable: 'Unavailable' };

  function discoveryRecommendations(discovery) {
    return discovery.recommendations.map(action => ({
      priority: action.priority, title: action.title, source: 'ai_discoverability',
      confidence: discovery.evidence.origin === 'fixture' ? 'Fixture' : 'Bounded observation',
      prompt: action.prompt, evidenceId: action.id, evidenceDetail: action.evidence
    }));
  }

  async function summarize({ app, environment, profile, analytics, device, organic, reporting, marketReport }) {
    if (!['development', 'production'].includes(environment) || !app.environments[environment]) {
      throw new Error('Select an application environment.');
    }
    const scope = Object.freeze({ tenant: 'demo-tenant', application: app.id, environment });
    const ads = await reporting.report(scope);
    // The organic fixtures represent the development examples only.
    const search = environment === 'development' ? organic.searchReport(profile.type, 7) : null;
    const health = environment === 'development' ? organic.websiteHealth(profile.type, device) : null;
    const evidence = [];
    const record = (source, coverage, observation, period, retrievedAt, freshness = null) => {
      evidence.push({ scope, source, origin: 'fixture', coverage, observation, period, retrievedAt, freshness });
    };
    const goalCount = profile.primary ? analytics[profile.primary] : undefined;
    const goalObserved = Number.isSafeInteger(goalCount) && goalCount >= 0;
    record('ga4', goalObserved ? 'complete' : 'unavailable',
      goalObserved ? goalCount + ' configured goal events' : 'The selected goal has no matching GA4 fixture.',
      weekly + ' · America/Toronto', snapshot);
    const adsPeriod = ads.period
      ? ads.period.start + ' through ' + ads.period.end + ' · ' + ads.timeZone : null;
    record('ads', ads.totals ? 'complete' : ads.coverage === 'partial' ? 'partial' : 'unavailable',
      ads.totals ? ads.totals.clicks + ' ad clicks · ' + ads.totals.conversions + ' Ads-reported conversions'
        : ads.coverage === 'partial' ? 'Some mapped campaigns are missing; totals withheld.'
          : ads.reason || 'Campaign report unavailable.',
      adsPeriod, ads.fetchedAt || null, ads.freshness);
    record('search_console', search?.totals ? 'partial' : 'unavailable',
      search?.totals ? search.totals.clicks + ' organic search clicks · breakdown coverage is partial.'
        : 'No Search Console fixture for this application scope.',
      search?.totals ? search.start + ' through ' + search.end + ' · Pacific Time' : null,
      search?.totals ? snapshot : null);
    for (const [source, lab] of [['lighthouse', health?.localLab], ['pagespeed', health?.lab]]) {
      record(source, lab ? 'complete' : 'unavailable',
        lab ? 'LCP ' + lab.lcp.toFixed(1) + ' s · CLS ' + lab.cls : 'Lab record unavailable.',
        lab ? device + ' · single lab run · ' + health.page : null, lab?.measuredAt || null);
    }
    const field = health?.field;
    record('crux', field ? 'complete' : 'unavailable',
      field ? 'P75 LCP ' + field.lcp + ' s · INP ' + field.inp + ' ms · CLS ' + field.cls
        : 'No URL-level field coverage for this device and scope.',
      field ? device + ' · ' + field.window + ' · Pacific Standard Time' : null,
      field ? snapshot : null);
    const discoverability = typeof module === 'object' && module.exports
      ? require('./discoverability.js') : root.CampaignRelayDiscoverability;
    const discovery = discoverability.assessment(scope, profile.type);
    evidence.push(discovery.evidence);
    const market = typeof module === 'object' && module.exports ? require('./market.js') : root.CampaignRelayMarket;
    const scopedMarket = market.sameScope(scope, marketReport?.evidence.scope) ? marketReport : null;
    if (scopedMarket) evidence.push({ ...scopedMarket.evidence, scope });

    const measurementReady = goalObserved && goalCount > 0;
    const mappingReady = Boolean(profile.primary) && Boolean(ads.mapping?.length)
      && ads.mapping.some(campaign => campaign.adsConversionAction && campaign.ga4Event === profile.primary);
    const pageReady = Boolean(app.environments[environment].websiteUrl && health);
    const checks = [
      { title: 'GA4 goal evidence', ready: measurementReady, source: 'ga4' },
      { title: 'Ads campaign and conversion mapping', ready: mappingReady, source: 'ads' },
      { title: 'Complete Ads report', ready: Boolean(ads.totals), source: 'ads' },
      { title: 'Configured landing page and scoped lab evidence', ready: pageReady, source: 'pagespeed' }
    ];
    const recommendations = [];
    const add = (priority, title, source, confidence, prompt) =>
      recommendations.push({ priority, title, source, confidence, prompt });
    if (!measurementReady) add('High', 'Verify the primary conversion', 'ga4', 'Limited',
      'In the selected application and environment, verify the configured GA4 event and reproduce a known conversion. Check routing and event naming, then record the observed result.');
    if (!mappingReady || !ads.totals) add('High', 'Review campaign reporting readiness', 'ads', 'Limited',
      'Verify campaign ownership, coverage and the conversion-action mapping for this application. Reconcile coverage within one Ads period before evaluating campaign outcomes.');
    if (field) {
      for (const action of organic.websitePriorities(health).filter(item => item.priority !== 'Lab follow-up')) {
        add(action.priority, action.title, 'crux', 'Moderate', action.prompt);
      }
    }
    if (health) add('Medium', health.issue, 'pagespeed', 'Moderate', health.prompt);
    if (search?.totals && search.totals.ctr < 0.05) {
      add('Low', 'Review the search snippet', 'search_console', 'Limited',
        'Inspect the landing page title and description against its search intent. Check the same page and comparable finalized Search Console windows after an approved change.');
    }
    recommendations.push(...discoveryRecommendations(discovery));
    for (const opportunity of scopedMarket?.opportunities || []) {
      recommendations.push({
        priority: 'Low', title: opportunity.title, source: scopedMarket.evidence.source,
        confidence: 'Fixture', evidenceId: opportunity.evidenceId, evidenceDetail: opportunity.detail,
        prompt: opportunity.action + ' Treat this as a synthetic search-intent hypothesis.'
      });
    }
    const priority = { High: 0, Medium: 1, Low: 2 };
    recommendations.sort((left, right) => priority[left.priority] - priority[right.priority]);
    const ready = checks.every(check => check.ready);
    const covered = evidence.filter(item => item.coverage !== 'unavailable').length;
    const leading = recommendations[0];
    const readiness = ready ? 'The fixture readiness checks passed.' : 'Advertising readiness needs review.';
    return { scope, evidence, checks, ready, recommendations,
      summary: readiness + ' ' + covered + ' of ' + evidence.length + ' sources have synthetic evidence.'
        + (leading ? ' First priority: ' + leading.title + '.' : '') };
  }

  function createView(document, organic, reporting) {
    const byId = id => document.getElementById(id);
    const device = byId('growthAdvisorDevice');
    let selection = null;
    let revision = 0;
    const node = (tag, text) => {
      const element = document.createElement(tag);
      element.textContent = text;
      return element;
    };
    async function render() {
      if (!selection) return;
      const current = ++revision;
      const { app, environment } = selection;
      byId('growthAdvisorScope').textContent = app.name + ' · ' + environment;
      byId('growthAdvisorSummary').textContent = 'Loading scoped fixtures…';
      for (const id of ['growthAdvisorEvidence', 'growthAdvisorChecks', 'growthAdvisorActions']) {
        byId(id).replaceChildren();
      }
      const result = await summarize({ ...selection, device: device.value, organic, reporting });
      if (current !== revision) return;
      byId('growthAdvisorSummary').textContent = result.summary;
      byId('growthAdvisorEvidence').replaceChildren(...result.evidence.map(item => {
        const row = document.createElement('tr');
        row.append(...[sources[item.source], item.observation, 'Synthetic · ' + label[item.coverage],
          item.period || 'Unavailable',
          [item.retrievedAt, item.freshness].filter(Boolean).join(' · ') || 'Unavailable']
          .map(text => node('td', text)));
        return row;
      }));
      byId('growthAdvisorChecks').replaceChildren(...result.checks.map(check =>
        node('li', check.title + ' · ' + (check.ready ? 'Fixture check passed' : 'Needs review'))));
      byId('growthAdvisorActions').replaceChildren(...result.recommendations.map(action => {
        const item = document.createElement('li');
        const prompt = document.createElement('details');
        prompt.append(node('summary', 'Developer prompt'), node('p', action.prompt));
        item.append(node('strong', action.priority + ' · ' + action.title),
          node('p', sources[action.source] + ' · ' + action.confidence + ' confidence · Synthetic evidence'), prompt);
        if (action.evidenceDetail) item.append(node('p', action.evidenceDetail));
        return item;
      }));
    }
    device.addEventListener('change', render);
    return { show(input) { selection = input; return render(); } };
  }

  const api = { summarize, createView, discoveryRecommendations };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CampaignRelayGrowthAdvisor = api;
})(globalThis);
