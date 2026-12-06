/* Browser-only demonstration app settings. Never place credentials or tokens here. */
(function (root) {
  'use strict';
  const marketing = typeof module === 'object' && module.exports ? require('./marketing.js') : root.CampaignRelayMarketing;
  const KEY = 'campaignrelay.demo.apps.v1';
  const selectedKey = 'campaignrelay.demo.selected.v1';
  const environmentKey = 'campaignrelay.demo.environment.v1';
  const seeds = [
    { id: 'brushbeats-demo', demoProfile: 'brush', name: 'BrushBeats', description: 'Fictional music-guided brushing app workspace.', type: 'mobile_app', environments: { production: { websiteUrl: 'https://brushbeats.ca', googleAnalyticsPropertyId: '', googleAdsCustomerId: '' }, development: { websiteUrl: 'https://dev.brushbeats.ca', googleAnalyticsPropertyId: '', googleAdsCustomerId: '' } }, businessObjective: 'Grow engaged routine completions', primaryConversionGoal: 'brushing_completed', monthlyBudgetCAD: 100, timeZone: 'America/Toronto', currency: 'CAD' },
    { id: 'sample-saas-demo', demoProfile: 'sample', name: 'Sample SaaS', description: 'Generic fictional SaaS demonstration workspace.', type: 'saas', environments: { production: { websiteUrl: 'https://sample.example', googleAnalyticsPropertyId: '', googleAdsCustomerId: '' }, development: { websiteUrl: 'http://localhost:3000', googleAnalyticsPropertyId: '', googleAdsCustomerId: '' } }, businessObjective: 'Help new users reach their first outcome', primaryConversionGoal: 'task_completed', monthlyBudgetCAD: 50, timeZone: 'America/Toronto', currency: 'CAD' }
  ];
  const environments = ['production', 'development'];
  const properties = {
    production: [
      { id: '900000101', label: 'Demo storefront', streams: [
        { id: '900001101', measurementId: 'G-DEMO101WEB', label: 'Storefront web' },
        { id: '900001102', measurementId: 'G-DEMO101ALT', label: 'Storefront alternate web' }
      ] },
      { id: '900000102', label: 'Demo marketing site', streams: [
        { id: '900001201', measurementId: 'G-DEMO102WEB', label: 'Marketing web' }
      ] }
    ],
    development: [
      { id: '900000201', label: 'Demo sandbox', streams: [
        { id: '900002101', measurementId: 'G-DEMO201WEB', label: 'Sandbox web' },
        { id: '900002102', measurementId: 'G-DEMO201OFF', label: 'Sandbox unavailable (failure example)', unavailable: true }
      ] },
      { id: '900000202', label: 'Demo staging site', streams: [
        { id: '900002201', measurementId: 'G-DEMO202WEB', label: 'Staging web' }
      ] }
    ]
  };
  const authorizationLifetime = 24 * 60 * 60 * 1000;
  const toronto = new Intl.DateTimeFormat('en-CA', {
    dateStyle: 'medium', timeStyle: 'long', timeZone: 'America/Toronto'
  });
  const formatToronto = value => value ? toronto.format(new Date(value)) + ' (America/Toronto)' : 'Not recorded';
  const timestamp = value => typeof value === 'string' && Number.isFinite(Date.parse(value))
    ? new Date(value).toISOString() : null;
  const discoverProperties = environment => properties[environment].map(property => ({
    ...property, streams: property.streams.map(stream => ({ ...stream }))
  }));
  const bindingKey = config => [
    config.googleAnalyticsPropertyId, config.googleAnalyticsStreamId, config.googleAnalyticsMeasurementId
  ].join('/');
  const connectionFailures = {
    incomplete: 'Select a demo property and stream before testing.',
    unmatched: 'This property and stream are not a matching pair in the demo catalog.',
    unavailable: 'The demo stream is temporarily unavailable.'
  };

  function demoStream(environment, config) {
    return properties[environment].find(item => item.id === config.googleAnalyticsPropertyId)
      ?.streams.find(item => item.id === config.googleAnalyticsStreamId
        && item.measurementId === config.googleAnalyticsMeasurementId);
  }

  function simulatedTest(environment, config, now = Date.now()) {
    const stream = demoStream(environment, config);
    let failure = null;
    if (!config.googleAnalyticsPropertyId || !config.googleAnalyticsStreamId) {
      failure = 'incomplete';
    } else if (!stream) {
      failure = 'unmatched';
    } else if (stream.unavailable) {
      failure = 'unavailable';
    }

    const binding = bindingKey(config);
    const prior = config.ga4Connection?.binding === binding ? config.ga4Connection : null;
    return {
      binding,
      lastSuccessfulAt: failure ? prior?.lastSuccessfulAt ?? null : new Date(now).toISOString(),
      expiresAt: failure ? prior?.expiresAt ?? null : new Date(now + authorizationLifetime).toISOString(),
      failure
    };
  }

  function connectionState(config, now = Date.now()) {
    const test = config.ga4Connection;
    if (!test || test.binding !== bindingKey(config)) return { label: 'Not tested' };
    if (test.failure) return { ...test, label: 'Test failed', detail: connectionFailures[test.failure] };
    if (Date.parse(test.expiresAt) <= now) return { ...test, label: 'Simulated authorization expired' };
    return { ...test, label: 'Simulated connection verified' };
  }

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

  function cleanEnvironment(value, environment) {
    const configuration = record(value) ? value : {};
    const ga = configuration.googleAnalyticsPropertyId;
    const ads = configuration.googleAdsCustomerId;
    const streamId = string(configuration.googleAnalyticsStreamId);
    const measurementId = string(configuration.googleAnalyticsMeasurementId);
    const connection = configuration.ga4Connection;
    const cleaned = {
      websiteUrl: string(configuration.websiteUrl, 2048),
      googleAnalyticsPropertyId: typeof ga === 'string' && !providerIdError('googleAnalyticsPropertyId', ga) ? ga : '',
      googleAnalyticsStreamId: /^\d{1,20}$/.test(streamId) ? streamId : '',
      googleAnalyticsMeasurementId: /^G-[A-Z0-9]{1,24}$/.test(measurementId) ? measurementId : '',
      googleAdsCustomerId: typeof ads === 'string' && !providerIdError('googleAdsCustomerId', ads) ? ads : ''
    };
    const binding = bindingKey(cleaned);
    cleaned.ga4Connection = null;
    if (record(connection) && connection.binding === binding) {
      const stream = demoStream(environment, cleaned);
      const hasDemoBinding = stream && !stream.unavailable;
      const expiresAt = hasDemoBinding ? timestamp(connection.expiresAt) : null;
      const lastSuccessfulAt = hasDemoBinding ? timestamp(connection.lastSuccessfulAt) : null;
      const failure = Object.hasOwn(connectionFailures, connection.failure) ? connection.failure : null;
      if (failure || (expiresAt && lastSuccessfulAt && expiresAt > lastSuccessfulAt)) {
        cleaned.ga4Connection = { binding, lastSuccessfulAt, expiresAt, failure };
      }
    }
    return cleaned;
  }

  function clean(value) {
    const settings = record(value.environments) ? value.environments : {};
    return {
      id: string(value.id),
      lastSavedAt: timestamp(value.lastSavedAt),
      demoProfile: value.demoProfile === 'brush' ? 'brush' : 'sample',
      name: string(value.name, 120).trim(),
      description: string(value.description, 1000),
      marketingProfile: marketing.normalize(value.marketingProfile),
      type: ['web_app', 'saas', 'mobile_app', 'business_website'].includes(value.type) ? value.type : 'web_app',
      environments: Object.fromEntries(environments.map(env => [env, cleanEnvironment(settings[env], env)])),
      businessObjective: string(value.businessObjective, 500),
      primaryConversionGoal: string(value.primaryConversionGoal, 120),
      monthlyBudgetCAD: Number.isFinite(value.monthlyBudgetCAD) ? Math.max(0, value.monthlyBudgetCAD) : 0,
      timeZone: string(value.timeZone, 100) || 'America/Toronto',
      currency: string(value.currency, 3) || 'CAD'
    };
  }

  function createStore(storage, clock = Date.now) {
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
    function persist(next) {
      storage.setItem(KEY, JSON.stringify(next));
      apps = next;
    }

    function save(value, id, existing) {
      validateProviderIds(value);
      const app = clean({
        ...value, id,
        marketingProfile: Object.hasOwn(value, 'marketingProfile')
          ? marketing.normalize(value.marketingProfile, true) : existing?.marketingProfile,
        demoProfile: existing?.demoProfile ?? 'sample',
        lastSavedAt: new Date(clock()).toISOString()
      });
      if (!app.name) throw new Error('Application name is required.');
      persist(existing ? apps.map(item => item.id === id ? app : item) : [...apps, app]);
      return clean(app);
    }

    return {
      list: () => apps.map(clean),
      get: id => clean(apps.find(app => app.id === id) || apps[0]),
      add(value) {
        const id = value.id || `app-${clock()}-${Math.random().toString(36).slice(2)}`;
        if (apps.some(app => app.id === id)) throw new Error('Application already exists.');
        return save(value, id);
      },
      update(id, value) {
        const existing = apps.find(app => app.id === id);
        if (!existing) throw new Error('Application not found.');
        return save(value, id, existing);
      },
      remove(id) {
        if (apps.length <= 1) throw new Error('Keep at least one application.');
        persist(apps.filter(app => app.id !== id));
        if (selected === id) {
          selected = apps[0].id;
          storage.setItem(selectedKey, selected);
        }
      },
      selected: () => selected, select: id => { if (!apps.some(app => app.id === id)) throw new Error('Application not found.'); selected = id; storage.setItem(selectedKey, id); },
      environment: () => environment, setEnvironment: value => { if (!environments.includes(value)) throw new Error('Invalid environment.'); environment = value; storage.setItem(environmentKey, value); }
    };
  }
  const api = { createStore, providerIdError, discoverProperties, simulatedTest, connectionState, formatToronto };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CampaignRelayOnboarding = api;
})(typeof window === 'undefined' ? globalThis : window);
