/* Fixture-only organic discovery, website health and next actions. */
(function (root) {
  'use strict';

  const examples = {
    application: {
      name: 'BrushBeats', topic: 'guided brushing with music', page: '/guided-routines',
      issue: 'Reserve space for the routine video', audit: 'Media lacks a stable aspect ratio on mobile.',
      verify: 'Repeat the mobile lab run and check for unexpected layout shifts.',
      field: [2.7, 188, 0.15], lab: [3.1, 0.22, 87, 93, 96, 82]
    },
    retail: {
      name: 'Cedar & Thread', topic: 'clothing repair kits', page: '/shop/repair-kits',
      issue: 'Optimize the product hero image', audit: 'The mobile lab audit identifies the hero image as the LCP element.',
      verify: 'Compare mobile lab LCP at the same network profile.', field: null,
      lab: [4.2, 0.03, 95, 91, 96, 68]
    },
    local: {
      name: 'Harbour Bike Repair', topic: 'bike tune-up booking', page: '/book',
      issue: 'Label booking form controls', audit: 'The lab accessibility audit found an unlabeled form input.',
      verify: 'Check keyboard navigation and confirm the field is announced by a screen reader.',
      field: [2.1, 153, 0.05], lab: [2.4, 0.06, 71, 95, 94, 91]
    },
    saas: {
      name: 'MapleDesk', topic: 'client onboarding checklist', page: '/trial',
      issue: 'Make the trial action easier to find', audit: 'The synthetic mobile page has a trial action below the opening content.',
      verify: 'Verify keyboard access to the trial action and compare equivalent trial funnel windows.',
      field: null, lab: [2.9, 0.09, 90, 94, 92, 84]
    }
  };

  function searchReport(type, days) {
    if (![7, 28].includes(days)) throw new Error('Select a supported reporting window.');
    if (!Object.hasOwn(examples, type)) return { status: 'unavailable', rows: [] };
    const example = examples[type];
    const factor = days / 7;
    const scale = Object.keys(examples).indexOf(type) + 1;
    const totals = { impressions: 910 * factor * scale, clicks: 37 * factor * scale, position: 11.4 };
    const previous = { impressions: 800 * factor * scale, clicks: 40 * factor * scale };
    const measuredRow = (dimension, label, impressions, clicks, position) => ({
      dimension, label, impressions: impressions * factor * scale, clicks: clicks * factor * scale,
      ctr: impressions > 0 ? clicks / impressions : null, position
    });
    return {
      status: 'partial', start: days === 7 ? '2026-11-29' : '2026-11-08', end: '2026-12-05',
      previousStart: days === 7 ? '2026-11-22' : '2026-10-11',
      previousEnd: days === 7 ? '2026-11-28' : '2026-11-07',
      totals: { ...totals, ctr: totals.clicks / totals.impressions }, previous,
      indexing: { page: example.page, status: type === 'saas' ? 'No snapshot in fixture' : 'Indexed in fixture' },
      rows: [
        measuredRow('Query', example.topic, 420, 5, 8.8),
        measuredRow('Landing page', example.page, 580, 19, 9.3),
        measuredRow('Country', 'Canada', 700, 26, 10.2),
        measuredRow('Device', 'Mobile', 630, 21, 11.3),
        measuredRow('Device', 'Desktop', 280, 16, 11.7)
      ]
    };
  }

  function websiteHealth(type, device) {
    if (!['mobile', 'desktop'].includes(device)) throw new Error('Select a supported device.');
    if (!Object.hasOwn(examples, type)) return null;
    const example = examples[type];
    const [lcp, cls, accessibility, seo, bestPractices, performance] = example.lab;
    const [fieldLcp, inp, fieldCls] = example.field ?? [];
    return {
      device, page: example.page,
      lab: {
        source: 'PageSpeed Insights v5', measuredAt: '2026-12-06', coverage: 'Single lab run',
        lcp: device === 'mobile' ? lcp : lcp - 0.6, cls,
        accessibility, seo, bestPractices, performance: device === 'mobile' ? performance : Math.min(100, performance + 8)
      },
      localLab: { source: 'Local Lighthouse 13.0.0', measuredAt: '2026-12-05',
        coverage: 'Single isolated lab run', lcp: device === 'mobile' ? lcp + 0.2 : lcp - 0.4, cls },
      field: fieldLcp !== undefined && device === 'mobile'
        ? { source: 'CrUX API', coverage: 'URL-level', lcp: fieldLcp, inp, cls: fieldCls,
          window: '2026-11-08 through 2026-12-05', percentile: 75 } : null,
      readiness: 'Review the audit finding and confirm that the landing page matches the campaign and measures the goal.',
      issue: example.issue,
      prompt: [
        'Review the synthetic ' + device + ' website audit for ' + example.page + '.',
        example.audit,
        example.verify,
        'Keep analytics and ad configuration unchanged.'
      ].join(' ')
    };
  }

  function websitePriorities(health) {
    if (!health) return [];
    const actions = [];
    const field = health.field;
    if (field) {
      for (const [value, good, poor, title, prompt] of [
        [field.lcp, 2.5, 4, 'Improve real-user LCP', 'Trace the largest painted element and reduce resource or render delay.'],
        [field.inp, 200, 500, 'Improve real-user INP', 'Profile slow interactions and split long tasks.'],
        [field.cls, 0.1, 0.25, 'Stabilize the real-user layout', 'Reserve space for media and late content.']
      ]) {
        if (value > good) actions.push({ priority: value > poor ? 'High' : 'Medium', title,
          prompt: prompt + ' Compare the same URL and device in a later CrUX collection window.' });
      }
    }
    actions.push({ priority: 'Lab follow-up', title: health.issue, prompt: health.prompt });
    return actions.sort((left, right) => Number(right.priority === 'High') - Number(left.priority === 'High'));
  }

  function recommend({ report, health, primaryGoal, effort = 'medium' }) {
    if (!['small', 'medium'].includes(effort)) throw new Error('Select an effort limit.');
    const actions = [];
    const query = report.rows.find(row => row.dimension === 'Query');
    if (query && query.impressions >= 250 && query.ctr !== null && query.ctr < 0.02) {
      actions.push({
        title: 'Review the search snippet for ' + query.label, evidence: 'High fixture impressions and low CTR for the returned query.',
        verify: 'Compare equivalent finalized windows after a title or description change.',
        confidence: 'Medium', benefit: 'Clearer match to search intent', effort: 'small', cost: 0
      });
    }
    if (health && effort === 'medium') {
      actions.push({
        title: health.issue, evidence: health.prompt, verify: 'Repeat the relevant audit at the same device profile.',
        confidence: 'Medium', benefit: 'A more usable landing page', effort: 'medium', cost: 0
      });
    }
    if (!primaryGoal) {
      actions.push({
        title: 'Define one meaningful conversion', evidence: 'No primary event is configured in the selected application profile.',
        verify: 'Confirm the proposed event is collected before evaluating a conversion experiment.',
        confidence: 'High', benefit: 'Measure whether visits lead to an outcome', effort: 'small', cost: 0
      });
    }
    return actions.sort((left, right) => Number(right.confidence === 'High') - Number(left.confidence === 'High'));
  }

  function createView(document) {
    const byId = id => document.getElementById(id);
    const controls = ['organicWindow', 'healthDevice', 'organicEffort'].map(byId);
    let profile = null;
    function element(tag, text) {
      const node = document.createElement(tag);
      node.textContent = text;
      return node;
    }
    function render() {
      if (!profile) return;
      const [window, device, effort] = controls.map(control => control.value);
      const report = searchReport(profile.type, Number(window));
      const health = websiteHealth(profile.type, device);
      const totals = report.totals;
      const percent = value => value === null ? 'Unavailable' : (value * 100).toFixed(1) + '%';
      byId('organicSource').textContent = totals
        ? examples[profile.type].name + ' · synthetic example · finalized as of 2026-12-06'
        : 'No fixture for this business type.';
      byId('organicSummary').textContent = totals
        ? report.start + ' through ' + report.end + ' · ' + totals.impressions + ' impressions · ' + totals.clicks
          + ' clicks · ' + percent(totals.ctr) + ' CTR · ' + totals.position + ' average position'
        : 'Search evidence unavailable.';
      byId('organicTrend').textContent = totals
        ? 'Previous comparable window, ' + report.previousStart + ' through ' + report.previousEnd + ': '
          + report.previous.impressions + ' impressions and ' + report.previous.clicks
          + ' clicks. Breakdown coverage is partial. The rows below cannot be added to reconstruct totals.'
        : '';
      byId('organicRows').replaceChildren(...report.rows.map(row => {
        const tr = document.createElement('tr');
        tr.append(...[row.dimension, row.label, row.impressions, row.clicks, percent(row.ctr), row.position]
          .map(value => element('td', String(value))));
        return tr;
      }));
      byId('organicIndexing').textContent = report.indexing
        ? report.indexing.page + ' · ' + report.indexing.status + ' · Example indexed snapshot'
        : 'Indexing evidence unavailable.';
      byId('labEvidence').textContent = health
        ? health.lab.source + ' fixture · ' + health.page + ' · ' + device + ' · '
          + health.lab.measuredAt + ' · ' + health.lab.coverage + ' · LCP ' + health.lab.lcp.toFixed(1) + ' s · CLS '
          + health.lab.cls + ' · Performance ' + health.lab.performance + '/100 · Accessibility '
          + health.lab.accessibility + '/100 · SEO ' + health.lab.seo + '/100 · Best practices '
          + health.lab.bestPractices + '/100'
        : 'Lab evidence unavailable.';
      byId('localLabEvidence').textContent = health
        ? health.localLab.source + ' fixture · ' + device + ' · ' + health.localLab.measuredAt
          + ' · ' + health.localLab.coverage + ' · LCP ' + health.localLab.lcp.toFixed(1)
          + ' s · CLS ' + health.localLab.cls
        : 'Local lab evidence unavailable.';
      byId('fieldEvidence').textContent = health?.field
        ? health.field.source + ' fixture · ' + health.field.coverage + ' · ' + device
          + ' · ' + health.field.window + ' · 75th percentile LCP '
          + health.field.lcp + ' s · INP ' + health.field.inp + ' ms · CLS ' + health.field.cls
        : 'CrUX fixture unavailable for this page and device.';
      byId('landingReadiness').textContent = health?.readiness || '';
      byId('organicHandoff').hidden = !health;
      const priorities = websitePriorities(health);
      byId('healthPriorities').replaceChildren(...priorities.map(action =>
        element('li', action.priority + ' · ' + action.title)));
      byId('websitePrompt').textContent = priorities.map(action => action.prompt).join('\n\n');
      const actions = recommend({ report, health, primaryGoal: profile.primary, effort });
      byId('organicNoActions').hidden = actions.length > 0;
      byId('organicActions').replaceChildren(...actions.map(action => {
        const item = document.createElement('li');
        item.append(element('strong', action.title), element('p', action.evidence),
          element('p', 'Potential benefit: ' + action.benefit + ' · Confidence: ' + action.confidence
            + ' · Effort: ' + action.effort + ' · Ad spend: $' + action.cost),
          element('p', action.verify));
        return item;
      }));
    }
    controls.forEach(control => control.addEventListener('change', render));
    return { show(selectedProfile) { profile = selectedProfile; render(); } };
  }

  const api = { examples, searchReport, websiteHealth, websitePriorities, recommend, createView };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CampaignRelayOrganic = api;
})(globalThis);
