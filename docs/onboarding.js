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
  const clean = value => ({ id: String(value.id || ''), demoProfile: value.demoProfile === 'brush' ? 'brush' : 'sample', name: String(value.name || '').slice(0, 120), description: String(value.description || '').slice(0, 1000), type: ['web_app', 'saas', 'mobile_app', 'business_website'].includes(value.type) ? value.type : 'web_app', environments: Object.fromEntries(['production', 'development'].map(env => { const e = value.environments && value.environments[env] || {}; const ga = String(e.googleAnalyticsPropertyId || ''); const ads = String(e.googleAdsCustomerId || ''); return [env, { websiteUrl: String(e.websiteUrl || '').slice(0, 2048), googleAnalyticsPropertyId: /^\d{0,20}$/.test(ga) ? ga : '', googleAdsCustomerId: /^(?:\d{0,12}|\d{3}-\d{3}-\d{4})$/.test(ads) ? ads : '' }]; })), businessObjective: String(value.businessObjective || '').slice(0, 500), primaryConversionGoal: String(value.primaryConversionGoal || '').slice(0, 120), monthlyBudgetCAD: Math.max(0, Number(value.monthlyBudgetCAD) || 0), timeZone: String(value.timeZone || 'America/Toronto').slice(0, 100), currency: String(value.currency || 'CAD').slice(0, 3) });
  function createStore(storage) {
    let apps;
    try { apps = JSON.parse(storage.getItem(KEY) || 'null'); } catch { apps = null; }
    if (!Array.isArray(apps) || !apps.length) { apps = seeds.map(clean); storage.setItem(KEY, JSON.stringify(apps)); }
    else { apps = apps.map(clean); storage.setItem(KEY, JSON.stringify(apps)); }
    let selected = storage.getItem(selectedKey) || apps[0].id;
    let environment = storage.getItem(environmentKey) || 'production';
    const persist = () => storage.setItem(KEY, JSON.stringify(apps));
    return {
      list: () => apps.map(app => ({ ...app, environments: { production: { ...app.environments.production }, development: { ...app.environments.development } } })),
      get: id => apps.find(app => app.id === id) || apps[0],
      add: value => { const app = clean({ ...value, id: value.id || `app-${Date.now()}-${Math.random().toString(36).slice(2)}` }); if (!app.name) throw new Error('Application name is required.'); apps.push(app); persist(); return app; },
      update: (id, value) => { const i = apps.findIndex(app => app.id === id); if (i < 0) throw new Error('Application not found.'); const app = clean({ ...value, id, demoProfile: apps[i].demoProfile }); if (!app.name) throw new Error('Application name is required.'); apps[i] = app; persist(); return app; },
      remove: id => { if (apps.length <= 1) throw new Error('Keep at least one application.'); apps = apps.filter(app => app.id !== id); persist(); if (selected === id) { selected = apps[0].id; storage.setItem(selectedKey, selected); } },
      selected: () => selected, select: id => { if (!apps.some(app => app.id === id)) throw new Error('Application not found.'); selected = id; storage.setItem(selectedKey, id); },
      environment: () => environment, setEnvironment: value => { if (!['production', 'development'].includes(value)) throw new Error('Invalid environment.'); environment = value; storage.setItem(environmentKey, value); }
    };
  }
  root.CampaignRelayOnboarding = { createStore };
})(typeof window === 'undefined' ? globalThis : window);
