/* Browser-only demonstration app settings. Never place credentials or tokens here. */
(function (root) {
  'use strict';
  const KEY = 'campaignrelay.demo.apps.v1';
  const selectedKey = 'campaignrelay.demo.selected.v1';
  const environmentKey = 'campaignrelay.demo.environment.v1';
  const seeds = [
    { id: 'brushbeats-demo', demoProfile: 'brush', name: 'BrushBeats', description: 'Fictional music-guided brushing app workspace.', type: 'mobile_app', environments: { production: { websiteUrl: 'https://brushbeats.ca', googleAnalyticsPropertyId: '', googleAdsCustomerId: '' }, development: { websiteUrl: 'https://dev.brushbeats.ca', googleAnalyticsPropertyId: '', googleAdsCustomerId: '' } }, businessObjective: 'Grow engaged routine completions', primaryConversionGoal: 'brushing_completed', monthlyBudgetCAD: 100, timeZone: 'America/Toronto', currency: 'CAD' },
    { id: 'sample-saas-demo', demoProfile: 'sample', name: 'Sample SaaS', description: 'Generic fictional SaaS demonstration workspace.', type: 'saas', environments: { production: { websiteUrl: 'https://sample.example', googleAnalyticsPropertyId: '', googleAdsCustomerId: '' }, development: { websiteUrl: 'http://localhost:3000', googleAnalyticsPropertyId: '', googleAdsCustomerId: '' } }, businessObjective: 'Help new users reach their first outcome', primaryConversionGoal: 'task_completed', monthlyBudgetCAD: 50, timeZone: 'America/Toronto', currency: 'CAD' }
  ];
  const environments = ['production', 'development'];
  const providerIds = {
    googleAnalyticsPropertyId: {
      pattern: /^\d{0,20}$/,
      message: 'Enter a GA4 property ID with 1 to 20 digits, or leave it blank.'
    },
    googleAdsCustomerId: {
      pattern: /^(?:\d{0,12}|\d{3}-\d{3}-\d{4})$/,
      message: 'Enter a Google Ads customer ID with 1 to 12 digits or in 123-456-7890 format, or leave it blank.'
    }
  };

  function providerIdError(field, value) {
    const rule = providerIds[field];
    return typeof value === 'string' && rule.pattern.test(value) ? '' : rule.message;
  }

  function validateProviderIds(app) {
    for (const environment of environments) {
      for (const field of Object.keys(providerIds)) {
        const value = app.environments?.[environment]?.[field] ?? '';
        const error = providerIdError(field, value);
        if (error) {
          const label = environment === 'production' ? 'Production' : 'Development';
          throw new Error(`${label}: ${error}`);
        }
      }
    }
  }

  const record = value => value !== null && typeof value === 'object' && !Array.isArray(value);
  const string = (value, limit) => typeof value === 'string' ? value.slice(0, limit) : '';

  function cleanEnvironment(value) {
    const configuration = record(value) ? value : {};
    const ga = configuration.googleAnalyticsPropertyId;
    const ads = configuration.googleAdsCustomerId;
    return {
      websiteUrl: string(configuration.websiteUrl, 2048),
      googleAnalyticsPropertyId: typeof ga === 'string' && !providerIdError('googleAnalyticsPropertyId', ga) ? ga : '',
      googleAdsCustomerId: typeof ads === 'string' && !providerIdError('googleAdsCustomerId', ads) ? ads : ''
    };
  }

  function clean(value) {
    const settings = record(value.environments) ? value.environments : {};
    return {
      id: string(value.id),
      demoProfile: value.demoProfile === 'brush' ? 'brush' : 'sample',
      name: string(value.name, 120).trim(),
      description: string(value.description, 1000),
      type: ['web_app', 'saas', 'mobile_app', 'business_website'].includes(value.type) ? value.type : 'web_app',
      environments: Object.fromEntries(environments.map(env => [env, cleanEnvironment(settings[env])])),
      businessObjective: string(value.businessObjective, 500),
      primaryConversionGoal: string(value.primaryConversionGoal, 120),
      monthlyBudgetCAD: Number.isFinite(value.monthlyBudgetCAD) ? Math.max(0, value.monthlyBudgetCAD) : 0,
      timeZone: string(value.timeZone, 100) || 'America/Toronto',
      currency: string(value.currency, 3) || 'CAD'
    };
  }

  function createStore(storage) {
    let saved;
    try {
      saved = JSON.parse(storage.getItem(KEY) || 'null');
    } catch {
      saved = null;
    }

    let apps = [];
    const seenIds = new Set();
    if (Array.isArray(saved)) {
      for (const value of saved) {
        if (!record(value)) continue;
        const app = clean(value);
        if (!app.id.trim() || !app.name || seenIds.has(app.id)) continue;
        seenIds.add(app.id);
        apps.push(app);
      }
    }
    if (!apps.length) apps = seeds.map(clean);
    storage.setItem(KEY, JSON.stringify(apps));

    let selected = storage.getItem(selectedKey);
    if (!apps.some(app => app.id === selected)) {
      selected = apps[0].id;
      storage.setItem(selectedKey, selected);
    }
    const savedEnvironment = storage.getItem(environmentKey);
    let environment = environments.includes(savedEnvironment) ? savedEnvironment : 'production';
    const persist = () => storage.setItem(KEY, JSON.stringify(apps));
    return {
      list: () => apps.map(app => ({ ...app, environments: { production: { ...app.environments.production }, development: { ...app.environments.development } } })),
      get: id => apps.find(app => app.id === id) || apps[0],
      add: value => { validateProviderIds(value); const app = clean({ ...value, id: value.id || `app-${Date.now()}-${Math.random().toString(36).slice(2)}` }); if (!app.name) throw new Error('Application name is required.'); apps.push(app); persist(); return app; },
      update: (id, value) => { const i = apps.findIndex(app => app.id === id); if (i < 0) throw new Error('Application not found.'); validateProviderIds(value); const app = clean({ ...value, id, demoProfile: apps[i].demoProfile }); if (!app.name) throw new Error('Application name is required.'); apps[i] = app; persist(); return app; },
      remove: id => { if (apps.length <= 1) throw new Error('Keep at least one application.'); apps = apps.filter(app => app.id !== id); persist(); if (selected === id) { selected = apps[0].id; storage.setItem(selectedKey, selected); } },
      selected: () => selected, select: id => { if (!apps.some(app => app.id === id)) throw new Error('Application not found.'); selected = id; storage.setItem(selectedKey, id); },
      environment: () => environment, setEnvironment: value => { if (!environments.includes(value)) throw new Error('Invalid environment.'); environment = value; storage.setItem(environmentKey, value); }
    };
  }
  root.CampaignRelayOnboarding = { createStore, providerIdError };
})(typeof window === 'undefined' ? globalThis : window);
