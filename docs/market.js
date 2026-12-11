/* Scoped keyword discovery fixtures. All quantities are illustrative. */
(function (root) {
  'use strict';

  const source = 'market_keywords';
  const period = 'January–December · illustrative annual cycle';
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const curves = {
    routine: [100, 90, 78, 76, 72, 67, 68, 74, 88, 80, 75, 70],
    repair: [70, 63, 65, 68, 70, 66, 65, 72, 89, 100, 84, 73],
    cycling: [18, 23, 41, 81, 100, 94, 78, 67, 52, 38, 23, 17],
    onboarding: [94, 87, 89, 85, 81, 74, 67, 69, 100, 97, 86, 65]
  };
  const fixtures = {
    application: { geography: 'Canada', curve: 'routine', rows: [
      ['brushing timer', 2400, 'High', 0.65, 1.85, 'Compare a timed routine page with the general app introduction.'],
      ['music brushing app', 480, 'Low', 0.35, 0.95, 'Review whether the landing page demonstrates brushing with music.'],
      ['guided flossing timer', 170, 'Low', 0.25, 0.75, 'Review a dedicated flossing page against this specific search intent.']
    ] },
    retail: { geography: 'Canada', curve: 'repair', rows: [
      ['clothing repair kit', 1700, 'High', 0.90, 2.40, 'Compare a repair-kit collection with the general shop page.'],
      ['denim repair kit', 540, 'Medium', 0.55, 1.40, 'Review a denim kit page with a clear list of supplies.'],
      ['visible mending kit', 320, 'Low', 0.40, 1.10, 'Review a mending-kit page that shows completed repairs.']
    ] },
    local: { geography: 'Halifax, Nova Scotia', curve: 'cycling', rows: [
      ['bike tune-up halifax', 720, 'Medium', 0.80, 2.30, 'Review a Halifax tune-up page with service details and booking.'],
      ['bike repair halifax', 1100, 'High', 1.10, 3.20, 'Compare local repair messaging with the general service page.'],
      ['book bike tune-up', 140, 'Low', 0.50, 1.20, 'Check whether the tune-up booking flow matches the search intent.']
    ] },
    saas: { geography: 'Canada', curve: 'onboarding', rows: [
      ['client onboarding software', 1300, 'High', 2.30, 6.50, 'Review a comparison page that explains the intended customer and workflow.'],
      ['client onboarding checklist', 880, 'Medium', 1.15, 3.20, 'Review a checklist example with a clear path to a trial.'],
      ['consultant onboarding template', 210, 'Low', 0.75, 1.90, 'Review a consultant-specific template and trial message.']
    ] }
  };

  const scopeKeys = ['tenant', 'application', 'environment'];
  const sameScope = (left, right) => scopeKeys.every(key => left?.[key] === right?.[key]);
  const fixtureFor = type => Object.hasOwn(fixtures, type) ? fixtures[type] : null;

  function defaults(profile) {
    const fixture = fixtureFor(profile.type);
    return {
      seeds: fixture?.rows.slice(0, 2).map(row => row[0]).join('\n') || '',
      geography: fixture?.geography || profile.markets || 'Canada',
      language: fixture ? 'English' : (profile.languages || 'English').slice(0, 100)
    };
  }

  function discover(scope, type, input) {
    if (!scopeKeys.every(key => typeof scope?.[key] === 'string' && scope[key])
        || !['development', 'production'].includes(scope.environment)) throw new Error('Invalid keyword research scope.');
    const geography = input.geography.trim();
    const language = input.language.trim();
    const seeds = [...new Set(input.seeds.split(/[\n,]+/).map(seed => seed.trim().toLowerCase()).filter(Boolean))];
    if (!seeds.length || seeds.length > 8 || seeds.some(seed => seed.length > 80)) {
      throw new Error('Enter 1–8 seed keywords, each 80 characters or fewer.');
    }
    if (!geography || geography.length > 180 || !language || language.length > 100) {
      throw new Error('Enter a geography and language within the field limits.');
    }

    const fixture = fixtureFor(type);
    const catalog = fixture?.geography.toLowerCase() === geography.toLowerCase() && language.toLowerCase() === 'english'
      ? fixture.rows : [];
    const missing = seeds.filter(seed => !catalog.some(([keyword]) => keyword === seed));
    const matched = seeds.length - missing.length;
    // Expand matched seeds with related entries from the same business fixture.
    const rows = matched ? catalog.map(([keyword, demand, competition, minBid, maxBid, action], index) => ({
      id: type + '-keyword-' + (index + 1), keyword, demand, competition, bid: { min: minBid, max: maxBid, currency: 'CAD' },
      relationship: seeds.includes(keyword) ? 'Seed match' : 'Related keyword',
      trend: curves[fixture.curve].map((value, month) => ({ month: months[month], value })), action
    })) : [];
    const evidence = {
      scope, source, origin: 'fixture', coverage: matched ? (missing.length ? 'partial' : 'complete') : 'unavailable',
      observation: geography + ' · ' + language + ' · ' + matched + ' of ' + seeds.length + ' seeds matched the synthetic catalog.',
      period: matched ? period : null, retrievedAt: null
    };
    const opportunities = rows.filter(row => row.competition !== 'High').map(row => {
      const peak = row.trend.find(point => point.value === 100);
      return {
        evidenceId: row.id, keyword: row.keyword, title: 'Review intent for “' + row.keyword + '”',
        detail: row.demand.toLocaleString('en-CA') + ' synthetic monthly searches · ' + row.competition.toLowerCase()
          + ' synthetic advertiser competition · ' + peak.month + ' relative peak (100)',
        action: row.action
      };
    });
    return { evidence, rows, missing, opportunities, geography, language };
  }

  function campaignDraft(app, environment, report, opportunity, draft) {
    const scope = { tenant: 'demo-tenant', application: app.id, environment };
    if (!sameScope(scope, report.evidence.scope) || !report.opportunities.includes(opportunity)) {
      throw new Error('Keyword opportunity scope denied.');
    }
    return {
      ...draft, name: ('Keyword intent review: ' + opportunity.keyword).slice(0, 100),
      keywords: opportunity.keyword, geography: report.geography, language: report.language,
      headline: (opportunity.keyword[0].toUpperCase() + opportunity.keyword.slice(1)).slice(0, 90),
      description: 'Explore ' + app.name + ' and see whether it fits your needs.',
      landingPage: app.environments[environment].websiteUrl || '', channel: 'Search'
    };
  }

  const api = { defaults, discover, sameScope, campaignDraft };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CampaignRelayMarket = api;
})(globalThis);
