/* Market Research presentation and in-memory workspace queries. */
(function (root) {
  'use strict';
  const market = root.CampaignRelayMarket;

  function create(document, transfer) {
    const byId = id => document.getElementById(id);
    const form = byId('marketForm');
    const fields = ['seeds', 'geography', 'language'];
    const queries = new Map();
    let selection;
    const queryKey = (app, environment, profile) => JSON.stringify([app.id, environment, profile.type]);

    const node = (tag, text) => {
      const element = document.createElement(tag);
      if (text !== undefined) element.textContent = text;
      return element;
    };

    function workspace(app, environment, profile) {
      const scope = { tenant: 'demo-tenant', application: app.id, environment };
      const state = queries.get(queryKey(app, environment, profile));
      if (state) return state;
      const input = market.defaults(profile);
      const report = input.seeds ? market.discover(scope, profile.type, input) : null;
      return { scope, input, report };
    }

    function trendDetails(row) {
      const details = node('details');
      const peak = row.trend.find(point => point.value === 100);
      const series = node('ol');
      series.className = 'market-trend';
      for (const point of row.trend) {
        const item = node('li');
        const bar = node('meter');
        bar.min = 0;
        bar.max = 100;
        bar.value = point.value;
        bar.setAttribute('aria-hidden', 'true');
        item.append(node('span', point.month), bar, node('span', point.value));
        series.append(item);
      }
      details.append(node('summary', peak.month + ' peak · view months'), series);
      return details;
    }

    function render(report) {
      const coverageLabels = {
        complete: 'Complete seed coverage', partial: 'Partial seed coverage', unavailable: 'Unavailable'
      };
      byId('marketStatus').textContent = report
        ? coverageLabels[report.evidence.coverage] + ' · ' + report.evidence.observation
          + (report.missing.length ? ' No fixture for ' + report.missing.join(', ') + '.' : '')
        : 'Enter fictional seed keywords to explore the available fixtures.';
      byId('marketResults').hidden = !report?.rows.length;
      byId('marketRows').replaceChildren();
      byId('marketOpportunities').replaceChildren();
      if (!report?.rows.length) return;

      for (const keyword of report.rows) {
        const row = node('tr');
        const heading = node('th', keyword.keyword);
        heading.scope = 'row';
        const trend = node('td');
        trend.append(trendDetails(keyword));
        row.append(heading, ...[
          keyword.relationship, keyword.demand.toLocaleString('en-CA'), keyword.competition,
          keyword.bid.currency + ' ' + keyword.bid.min.toFixed(2) + '–' + keyword.bid.max.toFixed(2)
        ].map(value => node('td', value)), trend);
        byId('marketRows').append(row);
      }
      const { app, environment } = selection;
      for (const opportunity of report.opportunities) {
        const card = node('article');
        card.className = 'app-item';
        const evidence = node('p', opportunity.detail);
        evidence.className = 'small';
        const button = node('button', 'Open as Search draft');
        button.type = 'button';
        button.className = 'secondary';
        button.onclick = () => transfer(app, environment, report, opportunity);
        card.append(node('h3', opportunity.title), evidence, node('p', opportunity.action), button);
        byId('marketOpportunities').append(card);
      }
    }

    form.onsubmit = event => {
      event.preventDefault();
      const { app, environment, profile } = selection;
      const { scope } = workspace(app, environment, profile);
      const input = Object.fromEntries(fields.map(field => [field, form.elements[field].value]));
      try {
        const report = market.discover(scope, profile.type, input);
        queries.set(queryKey(app, environment, profile), { scope, input, report });
        render(report);
      } catch (error) {
        byId('marketStatus').textContent = error.message + ' Any visible results are from the last valid search.';
      }
    };

    return {
      report(app, environment, profile) { return workspace(app, environment, profile).report; },
      show(app, environment, profile) {
        selection = { app, environment, profile };
        const { input, report } = workspace(app, environment, profile);
        byId('marketScope').textContent = app.name + ' · ' + environment;
        for (const field of fields) form.elements[field].value = input[field];
        render(report);
      }
    };
  }

  root.CampaignRelayMarketUI = { create };
})(globalThis);
