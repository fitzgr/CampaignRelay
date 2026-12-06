/* Advertising report contracts for fictional accounts only. No HTTP transport. */
(function (root) {
  'use strict';
  const ENVIRONMENTS = ['development', 'production'];
  const METRICS = ['impressions', 'clicks', 'costMicros', 'conversions'];
  const key = (...parts) => JSON.stringify(parts);

  function metrics(row) {
    return {
      ...row,
      ctr: row.impressions > 0 ? 100 * row.clicks / row.impressions : null,
      averageCpcMicros: row.clicks > 0 ? row.costMicros / row.clicks : null,
      costPerConversionMicros: row.conversions > 0 ? row.costMicros / row.conversions : null
    };
  }

  function fixtureTransport(responses) {
    // Supplying this object does not connect to an advertising provider.
    const data = structuredClone(responses);
    return Object.freeze({
      async request(operation, input) {
        if (operation !== 'readCampaigns') throw new Error('Only read-only fixture reports are supported.');
        if (!input || Object.keys(input).sort().join(',') !== 'campaignIds,connectionId,environment,tenant'
            || !ENVIRONMENTS.includes(input.environment) || !Array.isArray(input.campaignIds)) {
          throw new Error('Unexpected fixture query.');
        }
        const response = data.find(item => item.tenant === input.tenant
          && item.environment === input.environment && item.connectionId === input.connectionId);
        if (!response || response.unavailable) throw new Error('Fixture provider unavailable.');
        return {
          ...response,
          rows: response.rows.filter(row => input.campaignIds.includes(row.campaignId)).map(row => ({ ...row }))
        };
      }
    });
  }

  function readOnlyProvider(transport) {
    return Object.freeze({
      readCampaigns: input => transport.request('readCampaigns', input)
    });
  }

  function createReporting(model, provider) {
    const connections = new Map(), accounts = new Set(), bindings = new Map(), owners = new Set();
    for (const connection of model.connections) {
      const scope = key(connection.tenant, connection.environment, connection.id);
      const account = key(connection.tenant, connection.environment, connection.accountKey);
      if (!ENVIRONMENTS.includes(connection.environment) || connections.has(scope) || accounts.has(account)) {
        throw new Error('Duplicate or invalid scoped account connection.');
      }
      accounts.add(account);
      connections.set(scope, { ...connection });
    }
    for (const binding of model.bindings) {
      const scope = key(binding.tenant, binding.environment, binding.application);
      const connection = connections.get(key(binding.tenant, binding.environment, binding.connectionId));
      if (!connection || bindings.has(scope)) throw new Error('Binding must resolve to a unique account in its environment.');
      bindings.set(scope, { connection, revoked: binding.revoked === true, campaigns: [] });
    }
    for (const mapping of model.mappings) {
      const binding = bindings.get(key(mapping.tenant, mapping.environment, mapping.application));
      if (!binding || binding.connection.id !== mapping.connectionId) throw new Error('Mapping is outside the application binding.');
      const owner = key(mapping.tenant, mapping.environment, binding.connection.accountKey, mapping.campaignId);
      if (owners.has(owner)) throw new Error('Campaign ownership conflict.');
      owners.add(owner);
      binding.campaigns.push({
        campaignId: mapping.campaignId, name: mapping.name,
        adsConversionAction: mapping.adsConversionAction || null, ga4Event: mapping.ga4Event || null
      });
    }

    async function report({ tenant, environment, application }) {
      const binding = bindings.get(key(tenant, environment, application));
      const disconnected = reason => ({ source: 'DISCONNECTED', reason, rows: [] });
      if (!binding) return disconnected('This application has no fixture account binding in this environment.');
      const { connection, campaigns } = binding;
      if (binding.revoked || connection.revoked) return disconnected('The fixture account authorization was revoked.');
      const metadata = {
        account: connection.label, currency: connection.currency, timeZone: connection.timeZone, environment
      };
      const mapping = campaigns.map(({ name, adsConversionAction, ga4Event }) => ({ name, adsConversionAction, ga4Event }));
      if (!campaigns.length) return {
        ...metadata, source: 'DEMO DATA', coverage: 'empty', freshness: 'unavailable',
        mapping, rows: [], totals: null, reason: 'No campaigns are mapped to this application.'
      };
      let response;
      try {
        response = await provider.readCampaigns({
          tenant, environment, connectionId: connection.id, campaignIds: campaigns.map(item => item.campaignId)
        });
      } catch { return { ...disconnected('The fixture provider could not return a report.'), ...metadata, mapping }; }

      const byCampaign = new Map(campaigns.map(item => [item.campaignId, item]));
      if (response?.tenant !== tenant || response.environment !== environment || response.connectionId !== connection.id
          || response.currency !== connection.currency || response.timeZone !== connection.timeZone
          || !Array.isArray(response.rows)) {
        return { ...disconnected('The provider response did not match the authorized report scope.'), ...metadata, mapping };
      }
      const seen = new Set();
      const rows = [];
      for (const row of response.rows) {
        const campaign = byCampaign.get(row?.campaignId);
        if (!campaign || seen.has(row.campaignId) || METRICS.some(metric => !Number.isFinite(row[metric])
            || row[metric] < 0 || (metric !== 'conversions' && !Number.isSafeInteger(row[metric])))) {
          return { ...disconnected('The provider response did not match the authorized campaign mapping.'), ...metadata, mapping };
        }
        seen.add(row.campaignId);
        rows.push(metrics({ name: campaign.name, ...Object.fromEntries(METRICS.map(metric => [metric, row[metric]])) }));
      }
      const coverage = response.coverage === 'complete' && rows.length === campaigns.length ? 'complete' : 'partial';
      const reportTime = Date.parse(response.fetchedAt), referenceTime = Date.parse(response.asOf);
      const freshness = !Number.isFinite(reportTime) || !Number.isFinite(referenceTime) || referenceTime < reportTime
        ? 'unavailable' : (referenceTime - reportTime <= 86400000 ? 'fresh' : 'delayed');
      return {
        ...metadata, source: 'DEMO DATA', coverage, freshness, mapping, rows,
        period: response.period, fetchedAt: freshness === 'unavailable' ? null : response.fetchedAt,
        asOf: freshness === 'unavailable' ? null : response.asOf,
        totals: coverage === 'complete' ? metrics(Object.fromEntries(METRICS.map(metric =>
          [metric, rows.reduce((total, row) => total + row[metric], 0)]))) : null
      };
    }
    return Object.freeze({ report });
  }

  function demoReporting() {
    const tenant = 'demo-tenant';
    const connections = [
      { tenant, environment: 'development', id: 'dev-ads', accountKey: 'fictional-sandbox', label: 'Shared sandbox account',
        currency: 'CAD', timeZone: 'America/Toronto' },
      { tenant, environment: 'production', id: 'prod-ads', accountKey: 'fictional-production', label: 'Shared production fixture',
        currency: 'USD', timeZone: 'America/New_York' }
    ];
    const applications = ['brushbeats-demo', 'sample-saas-demo'];
    const bindings = connections.flatMap(connection => applications.map(application => ({
      tenant, application, environment: connection.environment, connectionId: connection.id
    })));
    const mappings = bindings.flatMap(binding => binding.application === 'brushbeats-demo'
      ? [{ ...binding, campaignId: 'music-demo', name: 'BrushBeats · Brushing with music',
        adsConversionAction: 'Demo routine completion', ga4Event: 'brushing_completed' },
      { ...binding, campaignId: 'floss-demo', name: 'BrushBeats · Guided flossing', adsConversionAction: 'Demo flossing action' }]
      : [{ ...binding, campaignId: 'task-demo', name: 'Sample SaaS · First task', adsConversionAction: 'Demo sign-up' }]);
    const row = (campaignId, impressions, clicks, costMicros, conversions) =>
      ({ campaignId, impressions, clicks, costMicros, conversions });
    const responses = connections.map(connection => ({
      ...connection, connectionId: connection.id, coverage: 'complete',
      fetchedAt: connection.environment === 'development' ? '2026-12-05T13:00:00Z' : '2026-12-03T13:00:00Z',
      asOf: '2026-12-05T17:00:00Z', period: { start: '2026-11-28', end: '2026-12-04' },
      rows: connection.environment === 'development'
        ? [row('music-demo', 800, 36, 27000000, 3.5), row('task-demo', 300, 12, 9600000, 1)]
        : [row('music-demo', 1800, 80, 75000000, 9), row('floss-demo', 600, 0, 0, 0),
           row('task-demo', 1100, 60, 55000000, 5)]
    }));
    return createReporting({ connections, bindings, mappings }, readOnlyProvider(fixtureTransport(responses)));
  }

  const api = { createReporting, fixtureTransport, readOnlyProvider, demoReporting };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CampaignRelayAds = api;
})(globalThis);
