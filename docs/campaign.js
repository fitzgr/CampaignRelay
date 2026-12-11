/* Local campaign calculations and browser-local simulation drafts. */
(function (root) {
  'use strict';
  const STORE_KEY = 'campaignrelay.demo.ad-plans.v1';
  const CASES = ['low', 'base', 'high'];
  const CHANNELS = ['Search', 'YouTube', 'Display'];
  const MAX_TOTAL = 10000;
  const FIELDS = {
    name: 100, objective: 200, conversionEvent: 80, landingPage: 2048,
    keywords: 500, audience: 500, headline: 90, description: 270, geography: 180, language: 100
  };

  function number(value, label, min, max, decimals) {
    if ((typeof value !== 'number' && typeof value !== 'string')
        || (typeof value === 'string' && !/^\d+(\.\d+)?$/.test(value.trim()))) {
      throw new Error(label + ' must be a number.');
    }
    const amount = Number(value), scale = 10 ** decimals;
    if (!Number.isFinite(amount) || amount < min || amount > max
        || Math.abs(amount * scale - Math.round(amount * scale)) > 1e-6) {
      throw new Error(label + ' must be between ' + min + ' and ' + max + ' with at most ' + decimals + ' decimal places.');
    }
    return Math.round(amount * scale);
  }

  function conversionValue(value) {
    if (value === '' || value === null || value === undefined) return null;
    return number(value, 'Estimated conversion value', 0, 1000000, 2) / 100;
  }

  function calculate(input) {
    const days = number(input.days, 'Duration', 1, 90, 0);
    if (!['daily', 'total'].includes(input.budgetBasis)) throw new Error('Select a budget basis.');
    const budgetCents = number(input.budget, 'Hypothetical budget', 0, MAX_TOTAL, 2);
    const totalCents = input.budgetBasis === 'daily' ? budgetCents * days : budgetCents;
    if (totalCents > MAX_TOTAL * 100) throw new Error('The hypothetical total exceeds 10,000.');
    const valuePerConversion = conversionValue(input.conversionValue);
    const scenarios = Object.fromEntries(CASES.map(label => {
      const assumptions = input.scenarios?.[label];
      const cpcCents = number(assumptions?.cpc, label + ' CPC', 0.01, 1000, 2);
      const basisPoints = number(assumptions?.rate, label + ' conversion rate', 0, 100, 2);
      const clicks = totalCents / cpcCents;
      const conversions = clicks * basisPoints / 10000;
      const result = { cpc: cpcCents / 100, rate: basisPoints / 100, clicks, conversions,
        cpa: conversions > 0 ? (totalCents / 100) / conversions : null };
      if (valuePerConversion !== null) {
        result.modeledValue = conversions * valuePerConversion;
        result.valueToCost = totalCents > 0 ? result.modeledValue / (totalCents / 100) : null;
      }
      return [label, result];
    }));
    return { daily: totalCents / 100 / days, total: totalCents / 100, actualSpend: 0, scenarios };
  }

  function normalize(input) {
    const plan = {};
    for (const [name, limit] of Object.entries(FIELDS)) {
      const value = typeof input[name] === 'string' ? input[name].trim() : '';
      if (!value || value.length > limit) throw new Error('Complete each campaign field within its character limit.');
      plan[name] = value;
    }
    let url;
    try { url = new URL(plan.landingPage); } catch { throw new Error('Enter a full landing page URL.'); }
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password) {
      throw new Error('Use an HTTP or HTTPS landing page URL without credentials.');
    }
    if (!/^[A-Za-z][A-Za-z0-9_.:-]{0,79}$/.test(plan.conversionEvent)) {
      throw new Error('Enter an exact conversion event name without spaces.');
    }
    if (!CHANNELS.includes(input.channel)) throw new Error('Select an advertising channel.');
    if (typeof input.currency !== 'string' || !/^[A-Z]{3}$/.test(input.currency)) {
      throw new Error('Select a three-letter reporting currency.');
    }
    const projection = calculate(input);
    return {
      ...plan, channel: input.channel, currency: input.currency, days: Number(input.days),
      budgetBasis: input.budgetBasis, budget: Number(input.budget),
      conversionValue: conversionValue(input.conversionValue),
      scenarios: Object.fromEntries(CASES.map(label => [label, {
        cpc: projection.scenarios[label].cpc, rate: projection.scenarios[label].rate
      }]))
    };
  }

  const brushExamples = [
    ['Brushing with music', 'Promote guided brushing with music', 'brushing_completed', 'brushing music, guided brushing timer',
      'Adults looking for a music-guided brushing routine', 'Brush Along to Music', 'Try a music-guided brushing routine with BrushBeats.'],
    ['Better brushing habits', 'Encourage a completed brushing routine', 'brushing_completed', 'brushing habit app, daily brushing timer',
      'Adults who want a consistent daily routine', 'Build a Brushing Routine', 'Use BrushBeats to guide the timing of a daily brushing routine.'],
    ['Guided flossing', 'Introduce the flossing guide', 'flossing_completed', 'guided flossing timer, flossing routine app',
      'Adults searching for a guided flossing routine', 'Try Guided Flossing', 'Follow a timed flossing routine with BrushBeats.'],
    ['Family dental routines', 'Introduce BrushBeats to caregivers', 'brushing_completed', 'family brushing routines, brushing timer for families',
      'Parents and caregivers who organize family routines', 'Plan Family Brushing Time', 'Explore BrushBeats as a tool for organizing a shared brushing routine.'],
    ['Dental professional awareness', 'Increase awareness among dental professionals', 'brushing_started', 'guided brushing app for dental practices, routine support tools',
      'Dental professionals looking for routine support resources', 'Explore BrushBeats', 'Review the BrushBeats routine tools and decide whether they fit your practice resources.']
  ];

  function examples(app, website) {
    const entries = app.id === 'brushbeats-demo' ? brushExamples : [[
      'First task activation', app.businessObjective || 'Help new users reach their first outcome',
      app.primaryConversionGoal || 'task_completed', 'guided workflow, finish your first task',
      'People looking for a simpler way to complete a recurring task', 'Complete Your First Task',
      'See how a guided workflow can help you get started.'
    ]];
    return entries.map(([name, objective, conversionEvent, keywords, audience, headline, description], index) => ({
      id: 'example-' + (index + 1), name, objective, conversionEvent, landingPage: website || '',
      keywords, audience, headline, description, geography: 'Canada', language: 'English',
      currency: app.currency || 'CAD', channel: 'Search', days: 7, budgetBasis: 'total', budget: 50,
      scenarios: { low: { cpc: 1.25, rate: 2 }, base: { cpc: 0.75, rate: 5 }, high: { cpc: 0.50, rate: 8 } },
      approved: false
    }));
  }

  function createStore(storage) {
    // Legacy browser drafts had no environment. Preserve them in Development.
    const storageKey = (appId, environment) => environment === 'production'
      ? STORE_KEY + ':production.' + appId : STORE_KEY + '.' + appId;
    function list(appId, environment) {
      try {
        const raw = JSON.parse(storage.getItem(storageKey(appId, environment)) || '[]');
        if (!Array.isArray(raw)) return [];
        const found = new Set();
        return raw.flatMap(item => {
          try {
            if (!item || typeof item.id !== 'string' || !/^draft-\d+-\d+$/.test(item.id) || found.has(item.id)) return [];
            const clean = normalize(item);
            found.add(item.id);
            return [{ ...clean, id: item.id, approved: item.approved === true }];
          } catch { return []; }
        });
      } catch { return []; }
    }
    function save(appId, previousId, input, approved = false, environment) {
      const plans = list(appId, environment);
      const index = plans.findIndex(item => item.id === previousId);
      const clean = normalize(input);
      let serial = 0;
      const now = Date.now();
      while (plans.some(item => item.id === 'draft-' + now + '-' + serial)) serial++;
      const plan = { ...clean, id: index < 0 ? 'draft-' + now + '-' + serial : plans[index].id, approved };
      if (index < 0) plans.push(plan);
      else plans[index] = plan;
      storage.setItem(storageKey(appId, environment), JSON.stringify(plans));
      return plan;
    }
    return { list, save };
  }

  const api = { CASES, FIELDS, calculate, conversionValue, normalize, examples, createStore };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CampaignRelayCampaigns = api;
})(globalThis);
