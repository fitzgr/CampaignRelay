/* Deterministic marketing intelligence. No network or provider transport. */
(function (root) {
  'use strict';
  const campaign = typeof module === 'object' && module.exports ? require('./campaign.js') : root.CampaignRelayCampaigns;
  const types = { application: 'Application', retail: 'Online retailer', local: 'Local service',
    saas: 'Subscription SaaS', other: 'Other website' };
  const readiness = { unknown: 'Unverified', missing: 'Measurement setup needed', configured: 'Configured by owner' };
  const fields = {
    description: 'Business and application description', website: 'Marketing website URL',
    landingPages: 'Proposed landing page URLs (one per line)', offerings: 'Products, services or features',
    audience: 'Target customers', problems: 'Customer problems addressed', markets: 'Geographic markets',
    languages: 'Languages', revenue: 'Revenue model', primary: 'Primary conversion event',
    secondary: 'Secondary conversion events (one per line)', value: 'Estimated business value per primary conversion',
    objectives: 'Marketing objectives', differentiators: 'Competitive differentiators', constraints: 'Advertising constraints',
    analytics: 'Existing analytics and conversion measurement notes'
  };
  const event = /^[A-Za-z][A-Za-z0-9_.:-]{0,79}$/;
  const clean = (value, limit) => typeof value === 'string' ? value.trim().slice(0, limit) : '';
  const lines = text => text.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  function safeUrl(value) {
    try {
      const url = new URL(value);
      return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password;
    } catch { return false; }
  }

  function normalize(input, strict = false) {
    if (!input || typeof input !== 'object' || Array.isArray(input)) return null;
    const profile = {};
    for (const key of Object.keys(fields)) {
      profile[key] = clean(input[key], ['website', 'landingPages'].includes(key) ? 4096 : 1000);
    }
    profile.type = Object.hasOwn(types, input.type) ? input.type : 'other';
    profile.readiness = Object.hasOwn(readiness, input.readiness) ? input.readiness : 'unknown';
    const validLanding = url => url.length <= 2048 && safeUrl(url);
    const validate = (values, check, message) => {
      if (strict && values.some(value => !check(value))) throw new Error(message);
      return values.filter(check);
    };
    profile.website = validate(profile.website ? [profile.website] : [], url => !/\s/.test(url) && validLanding(url),
      'Enter an HTTP or HTTPS marketing website URL without credentials.')[0] || '';
    profile.landingPages = validate(lines(profile.landingPages), validLanding, 'Each landing page must be an HTTP or HTTPS URL without credentials.').join('\n');
    profile.primary = validate(profile.primary ? [profile.primary] : [], name => event.test(name),
      'Enter an exact primary conversion event name.')[0] || '';
    profile.secondary = validate(lines(profile.secondary), name => event.test(name), 'Each secondary conversion event must be an exact event name.').join('\n');
    try { profile.value = campaign.conversionValue(input.value); }
    catch (error) {
      if (strict) throw error;
      profile.value = null;
    }
    return profile;
  }

  const examples = [
    ['BrushBeats', 'application', 'https://brushbeats.example', '/guided-routines', 'Music-guided brushing and timed flossing',
      'Adults who want a guided routine', 'Keeping time while brushing', 'brushing_completed', 'flossing_completed',
      'Free application', null, 'Increase completed brushing routines', 'Pairs routine timing with music'],
    ['Cedar & Thread', 'retail', 'https://cedar-thread.example', '/shop/repair-kits', 'Clothing repair kits',
      'Shoppers looking to mend clothes', 'Replacing garments with minor damage', 'purchase', 'add_to_cart',
      'Product sales', 18, 'Increase first purchases', 'Repair supplies bundled by garment type'],
    ['Harbour Bike Repair', 'local', 'https://harbour-bike.example', '/book', 'Bicycle tune-ups',
      'Cyclists looking for local repairs', 'Finding a convenient tune-up appointment', 'booking_confirmed', 'booking_started',
      'Service fees', 45, 'Increase confirmed appointments', 'Transparent menu of repair services'],
    ['MapleDesk', 'saas', 'https://mapledesk.example', '/trial', 'Client onboarding checklists',
      'Independent consultants onboarding new clients', 'Repeating manual onboarding tasks', 'trial_started', 'checklist_published',
      'Monthly subscriptions', 12, 'Increase qualified trials', 'Reusable client checklists']
  ].map(([name, type, website, landing, offerings, audience, problems, primary, secondary, revenue, value,
    objectives, differentiators]) => ({
    name, profile: normalize({ type, website, landingPages: website + landing, description: name + ' offers ' + offerings + '.',
      offerings, audience, problems, primary, secondary, revenue, value: value ?? '', objectives, differentiators,
      markets: type === 'local' ? 'Halifax, Nova Scotia' : 'Canada', languages: 'English',
      constraints: 'Use a small test budget and review claims before publishing.',
      readiness: 'unknown', analytics: 'Synthetic example. Event names are proposed for measurement.' })
  }));

  function fromApplication(app, environment) {
    const example = app.demoProfile === 'brush' ? examples[0].profile : null;
    const website = app.environments[environment]?.websiteUrl || '';
    const saved = app.marketingProfile;
    return normalize({
      ...example, ...saved,
      type: saved?.type || example?.type || ({ saas: 'saas', business_website: 'other' })[app.type] || 'application',
      website: saved?.website || website, landingPages: saved?.landingPages || '',
      description: saved?.description || app.description,
      primary: saved?.primary || app.primaryConversionGoal, objectives: saved?.objectives || app.businessObjective
    });
  }

  function assess(profile) {
    if (!profile.primary) return 'Define a primary conversion event before evaluating campaign outcomes.';
    if (profile.readiness === 'missing') return 'Measurement setup is needed. Verify collection and attribution for ' + profile.primary + '.';
    return (profile.readiness === 'configured' ? 'Owner reports tracking is configured. ' : 'Measurement is unverified. ')
      + 'Verify collection and attribution for ' + profile.primary + '.';
  }

  function suggest(profile, currency, budget) {
    const offering = profile.offerings || 'the core offering';
    const audience = profile.audience || 'People evaluating the offering';
    const signposts = { application: 'app', retail: 'shop', local: 'near me', saas: 'software', other: 'website' };
    const signpost = signposts[profile.type];
    const candidates = [
      ['Capture existing intent', 'Search', offering + ', ' + offering + ' ' + signpost, 'Explore ' + offering,
        'Start with a narrow set of high-intent terms. Review relevance against your proposed goal.'],
      ['Show how it works', 'YouTube', offering + ' demo, how it works', 'See How It Works',
        'Compare two short demonstrations using the same landing page and conversion goal.'],
      ['Address a customer problem', 'Search', (profile.problems || offering) + ', alternatives', 'Find a Simpler Way',
        'Compare a problem-led message with a feature-led message, holding the page constant.'],
      ['Test your differentiator', 'Display', offering + ', relevant content', 'Discover ' + offering,
        'Compare two creatives using one differentiator and a narrow contextual hypothesis.'],
      ['Test conversion intent', 'Search', offering + ' ' + ({ retail: 'buy', local: 'book', saas: 'trial' }[profile.type] || 'get started'),
        'Get Started', 'Compare conversion-focused copy with a general introduction.']
    ];
    const landingPages = lines(profile.landingPages);
    return candidates.map(([name, channel, keywords, headline, experiment], index) => {
      const secondary = index === 1 ? lines(profile.secondary)[0] : '';
      const conversionEvent = secondary || profile.primary;
      const scenarios = channel === 'Search'
        ? { low: { cpc: 2, rate: 1 }, base: { cpc: 1, rate: 3 }, high: { cpc: 0.60, rate: 5 } }
        : { low: { cpc: 1.50, rate: 0.50 }, base: { cpc: 0.75, rate: 1 }, high: { cpc: 0.40, rate: 2 } };
      const draft = {
        name, channel, keywords: keywords.slice(0, 500), headline: headline.slice(0, 90),
        objective: (profile.objectives || name).slice(0, 200), audience: audience.slice(0, 500),
        description: ('Explore ' + offering + '. ' + (profile.differentiators || 'See what it offers and how to get started.')).slice(0, 270),
        landingPage: landingPages[index % landingPages.length] || profile.website,
        conversionEvent, geography: (profile.markets || 'Confirm target market').slice(0, 180),
        language: (profile.languages || 'Confirm target language').slice(0, 100),
        currency, days: 30, budgetBasis: 'total', budget, scenarios, conversionValue: secondary ? null : profile.value
      };
      const comparison = campaign.calculate(draft);
      return {
        draft: { ...draft, budget: comparison.total }, experiment, readiness: assess({ ...profile, primary: conversionEvent }),
        evidence: [types[profile.type], profile.description, profile.offerings, profile.audience, profile.problems,
          profile.differentiators, profile.analytics].filter(Boolean),
        limitations: [
          'Audience, CPC and conversion rates are hypotheses. No provider or demand data was requested.',
          ...(profile.constraints ? ['Review stated constraints: ' + profile.constraints] : [])
        ]
      };
    });
  }

  const scopes = ['tenant', 'application', 'environment'];
  function createIntelligence({ scope, profile, currency = 'CAD' }) {
    if (!scopes.every(key => typeof scope?.[key] === 'string' && scope[key])
        || !['development', 'production'].includes(scope.environment)) throw new Error('Invalid intelligence scope.');
    const allowedScope = { ...scope };
    const settings = normalize(profile, true);
    if (!settings) throw new Error('Application profile is required.');
    const unavailable = () => ({ status: 'unavailable', reason: 'No authorized report is attached to this advisor.' });
    const actions = {
      get_application_profile: () => ({ ...settings }),
      analyze_growth: unavailable,
      get_campaign_performance: unavailable,
      assess_advertising_readiness: () => ({ message: assess(settings), source: 'application profile' }),
      suggest_campaigns: input => suggest(settings, currency, input.budget === undefined ? 50 : input.budget),
      simulate_campaign: input => campaign.calculate(input.draft),
      compare_scenarios: input => campaign.calculate(input.draft).scenarios,
      recommend_optimizations: () => ({ message: assess(settings),
        nextAction: settings.primary && settings.readiness === 'configured'
          ? 'Compare two messages against the same verified conversion and landing page.'
          : 'Verify a primary conversion event on the proposed landing page before comparing acquisition strategies.' })
    };
    return {
      execute(name, input = {}) {
        if (!scopes.every(key => input.scope?.[key] === allowedScope[key])) throw new Error('Application scope denied.');
        if (!Object.hasOwn(actions, name)) throw new Error('Unsupported intelligence operation.');
        return actions[name](input);
      }
    };
  }

  const api = { types, readiness, fields, normalize, examples, fromApplication, createIntelligence };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CampaignRelayMarketing = api;
})(globalThis);
