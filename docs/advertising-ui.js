/* Advertising workspace presentation. Simulations never invoke the reporting transport. */
(function (root) {
  'use strict';
  const byId = id => document.getElementById(id);
  const number = new Intl.NumberFormat('en-CA', { maximumFractionDigits: 2 });
  const cash = (amount, currency) => new Intl.NumberFormat('en-CA', {
    style: 'currency', currency, maximumFractionDigits: 2
  }).format(amount);
  const format = (amount, formatter) => amount === null || amount === undefined ? 'Unavailable' : formatter(amount);
  const labelCase = value => value[0].toUpperCase() + value.slice(1);

  function fillRows(id, rows) {
    byId(id).replaceChildren(...rows.map(cells => {
      const row = document.createElement('tr');
      cells.forEach((value, index) => {
        const cell = document.createElement(index ? 'td' : 'th');
        if (!index) cell.scope = 'row';
        cell.textContent = value;
        row.append(cell);
      });
      return row;
    }));
  }

  function create(storage) {
    const campaigns = root.CampaignRelayCampaigns;
    const plans = campaigns.createStore(storage);
    const reporting = root.CampaignRelayAds.demoReporting();
    const form = byId('campaignForm');
    const chooser = byId('scenarioChoice');
    const fields = [...Object.keys(campaigns.FIELDS), 'channel', 'currency', 'days', 'budgetBasis', 'budget', 'conversionValue'];
    const campaignResults = byId('campaignResult');
    let workspace, editing, scope, plannerEnvironment, adRequest = 0;

    function updateReadiness() {
      const goal = workspace.marketingProfile?.primary || workspace.primaryConversionGoal;
      byId('plannerReadiness').textContent = goal && form.elements.conversionEvent.value === goal
        ? 'Matches the application’s configured primary goal. Verify collection and attribution before using it for optimization.'
        : 'This proposed event differs from the application’s configured primary goal. Verify collection and attribution before optimization.';
    }

    function readForm() {
      const values = Object.fromEntries(fields.map(key => [key, form.elements[key].value]));
      values.scenarios = Object.fromEntries(campaigns.CASES.map(label => [
        label, { cpc: form.elements[label + 'Cpc'].value, rate: form.elements[label + 'Rate'].value }
      ]));
      return values;
    }

    function present(plan) {
      const report = campaigns.calculate(plan);
      const money = amount => cash(amount, plan.currency);
      byId('planStatus').textContent = plan.approved ? 'Simulation approved' : 'Simulation draft';
      byId('approve').disabled = plan.approved;
      byId('planDetail').textContent = 'Hypothetical ' + money(report.total) + ' total · '
        + money(report.daily) + ' daily average · ' + plan.days + ' days · Proposed goal: ' + plan.conversionEvent;
      fillRows('scenarioRows', campaigns.CASES.map(item => {
        const scenario = report.scenarios[item];
        return [
          labelCase(item), money(scenario.cpc), number.format(scenario.rate) + '%',
          number.format(scenario.clicks), number.format(scenario.conversions),
          format(scenario.cpa, money), format(scenario.modeledValue, money),
          format(scenario.valueToCost, amount => number.format(amount) + '×')
        ];
      }));
      byId('actualSpend').textContent = 'Actual expenditure: ' + money(report.actualSpend);
      campaignResults.hidden = false;
    }

    let templates = [];
    function options(selectedId) {
      const stored = plans.list(workspace.id, plannerEnvironment);
      chooser.replaceChildren(...[
        ...templates.map(plan => new Option('Example · ' + plan.name, plan.id)),
        ...stored.map(plan => new Option('Saved · ' + plan.name, plan.id))
      ]);
      if (selectedId) chooser.value = selectedId;
      return stored;
    }

    function load(plan) {
      editing = plan.id || null;
      for (const key of fields) form.elements[key].value = plan[key] ?? '';
      for (const label of campaigns.CASES) {
        form.elements[label + 'Cpc'].value = plan.scenarios[label].cpc;
        form.elements[label + 'Rate'].value = plan.scenarios[label].rate;
      }
      byId('campaignStatus').textContent = '';
      campaignResults.hidden = true;
      updateReadiness();
      if (editing?.startsWith('draft-')) present(plan);
    }

    function selectPlan() {
      const chosen = chooser.value;
      const selected = [...templates, ...plans.list(workspace.id, plannerEnvironment)].find(plan => plan.id === chosen) ?? templates[0];
      chooser.value = selected.id;
      load(selected);
    }

    function planner(app, environment) {
      const website = app.environments[environment].websiteUrl;
      const identity = JSON.stringify([app.id, environment, website, app.name,
        app.businessObjective, app.primaryConversionGoal, app.marketingProfile?.primary, app.currency]);
      if (identity === scope) return;
      scope = identity;
      workspace = app;
      plannerEnvironment = environment;
      templates = campaigns.examples(app, website);
      const stored = options();
      if (stored.length) chooser.value = stored[0].id;
      selectPlan();
    }

    chooser.addEventListener('change', selectPlan);
    byId('newScenario').onclick = () => {
      chooser.value = '';
      load({ ...templates[0], id: null, name: '', objective: workspace.businessObjective || '',
        conversionEvent: workspace.primaryConversionGoal || '', keywords: '', audience: '',
        headline: '', description: '' });
      form.elements.name.focus();
    };
    byId('resetPlan').onclick = () => {
      selectPlan();
      byId('campaignStatus').textContent = 'Editor reset. Saved simulations are still available.';
    };
    form.addEventListener('input', () => {
      campaignResults.hidden = true;
      byId('campaignStatus').textContent = 'Unsaved edits';
      updateReadiness();
    });
    form.addEventListener('submit', event => {
      event.preventDefault();
      try {
        const saved = plans.save(workspace.id, editing, readForm(), false, plannerEnvironment);
        options(saved.id);
        load(saved);
        byId('campaignStatus').textContent = saved.name + ' saved in this browser.';
      } catch (error) {
        byId('campaignStatus').textContent = error.message || 'The simulation could not be saved.';
      }
    });
    byId('approve').onclick = () => {
      try {
        const saved = plans.save(workspace.id, editing, readForm(), true, plannerEnvironment);
        options(saved.id);
        load(saved);
        byId('campaignStatus').textContent = 'Local simulation approved. Actual expenditure: ' + cash(0, saved.currency) + '.';
      } catch (error) {
        byId('campaignStatus').textContent = error.message || 'The simulation could not be approved.';
      }
    };

    async function ads(app, environment) {
      const request = ++adRequest;
      byId('adsState').textContent = 'DEMO DATA';
      byId('adsScope').textContent = app.name + ' · ' + labelCase(environment);
      byId('adsStatus').textContent = 'Loading fixture report…';
      byId('adsBody').hidden = true;
      fillRows('adsMappingRows', []);
      fillRows('adsPerformanceRows', []);
      fillRows('adsTotals', []);
      const result = await reporting.report({ tenant: 'demo-tenant', application: app.id, environment });
      if (request !== adRequest) return;
      byId('adsState').textContent = result.source;
      byId('adsStatus').textContent = result.reason || (
        result.coverage === 'partial'
          ? 'Partial fixture coverage. Totals are unavailable because some mapped campaign data was not returned.'
          : 'Complete fixture coverage for the mapped campaigns.'
      );
      if (!result.account) return;
      byId('adsBody').hidden = false;
      byId('adsAccount').textContent = result.account;
      byId('adsMetadata').textContent = result.currency + ' · ' + result.timeZone
        + (result.period ? ' · ' + result.period.start + ' to ' + result.period.end : '');
      const timestamp = new Intl.DateTimeFormat('en-CA', {
        dateStyle: 'medium', timeStyle: 'short', timeZone: result.timeZone
      });
      const fetched = result.fetchedAt && timestamp.format(new Date(result.fetchedAt));
      byId('adsFreshness').textContent = fetched
        ? 'Fixture freshness: ' + result.freshness + ' · Retrieved ' + fetched
          + ' · Evaluated as of ' + timestamp.format(new Date(result.asOf)) + ' (' + result.timeZone + ')'
        : 'Fixture freshness unavailable.';
      fillRows('adsMappingRows', (result.mapping || []).map(row => [
        row.name, row.adsConversionAction || 'Unassigned', row.ga4Event || 'Unmapped'
      ]));
      const ready = (result.mapping || []).filter(row => row.adsConversionAction && row.ga4Event).length;
      byId('adsReadiness').textContent = ready + ' of ' + (result.mapping || []).length
        + ' campaign conversion mappings defined in the fixture. Ads-reported conversions and GA4 engagement are shown separately. '
        + 'A mapping supports measurement review and does not prove attribution.';
      const cashMicros = amount => cash(amount / 1000000, result.currency);
      const cells = row => [
        format(row.impressions, n => number.format(n)), format(row.clicks, n => number.format(n)),
        format(row.ctr, n => number.format(n) + '%'), format(row.costMicros, cashMicros),
        format(row.averageCpcMicros, cashMicros), format(row.conversions, n => number.format(n)),
        format(row.costPerConversionMicros, cashMicros)
      ];
      fillRows('adsPerformanceRows', result.rows.map(row => [row.name, ...cells(row)]));
      fillRows('adsTotals', [['Application total', ...cells(result.totals || {})]]);
    }

    function transfer(app, environment, draft) {
      planner(app, environment);
      chooser.value = '';
      load({ ...draft, id: null });
      byId('campaignStatus').textContent = 'Suggestion loaded as a new unsaved simulation.';
      form.elements.name.focus();
    }

    return { planner, ads, transfer };
  }

  root.CampaignRelayAdvertisingUI = { create };
})(globalThis);
