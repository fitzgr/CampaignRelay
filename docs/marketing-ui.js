/* Browser-local application profile editor and guided advisor. */
(function (root) {
  'use strict';
  const marketing = root.CampaignRelayMarketing;
  const byId = id => document.getElementById(id);
  function node(tag, text) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    return element;
  }
  function createProfileEditor() {
    const inputs = {};
    const fields = { type: 'Business type', ...marketing.fields, readiness: 'Measurement readiness' };
    for (const [key, label] of Object.entries(fields)) {
      const group = node('div');
      const labelNode = node('label', label);
      labelNode.htmlFor = 'profile-' + key;
      const options = { type: marketing.types, readiness: marketing.readiness }[key];
      const input = node(options ? 'select' : ['description', 'landingPages', 'secondary', 'analytics', 'constraints'].includes(key)
        ? 'textarea' : 'input');
      input.id = labelNode.htmlFor;
      if (options) {
        input.replaceChildren(...Object.entries(options).map(([value, title]) => new Option(title, value)));
      } else if (key === 'value') {
        input.inputMode = 'decimal';
      } else {
        input.maxLength = ['website', 'landingPages'].includes(key) ? 4096 : 1000;
      }
      if (input.tagName === 'TEXTAREA') input.rows = 2;
      inputs[key] = input;
      group.append(labelNode, input);
      byId('marketingFields').append(group);
    }
    return {
      read: () => Object.fromEntries(Object.entries(inputs).map(([key, input]) => [key, input.value.trim()])),
      fill(profile) {
        const values = profile || { type: 'other', readiness: 'unknown' };
        for (const [key, input] of Object.entries(inputs)) input.value = values[key] ?? '';
      }
    };
  }

  const prompts = [
    'How should I advertise my website?',
    'What are five campaign ideas for my business?',
    'Compare Search and YouTube advertising.',
    'What might a $50 monthly budget achieve?',
    'Which conversion goal should I use?',
    'Which campaign should I test first?'
  ];

  function createAdvisor(transfer) {
    const question = byId('advisorQuestion');
    question.replaceChildren(...prompts.map((prompt, index) => new Option(prompt, String(index))));
    let app, environment;
    function render() {
      const scope = { tenant: 'demo-tenant', application: app.id, environment };
      const service = marketing.createIntelligence({ scope, profile: marketing.fromApplication(app, environment), currency: app.currency });
      const execute = (name, input) => service.execute(name, { ...input, scope });
      byId('advisorScope').textContent = app.name + ' · ' + environment;
      const results = byId('advisorResults');
      results.replaceChildren();
      try {
        const ideas = execute('suggest_campaigns', { budget: byId('advisorBudget').value });
        const goal = execute('assess_advertising_readiness').message;
        const optimization = execute('recommend_optimizations').nextAction;
        const currency = new Intl.NumberFormat('en-CA', { style: 'currency', currency: app.currency });
        const messages = [
          'Start with a focused audience and a landing page that matches the message. ' + goal,
          'Explore these five hypotheses, then open one in the simulator to edit its assumptions.',
          'Search tests expressed intent. YouTube tests whether a demonstration sparks interest. Compare both with the same budget and check whether their conversion goals are comparable.',
          'Illustrative outcomes for a 30-day budget of ' + currency.format(Number(byId('advisorBudget').value)) + '. Compare the assumptions in the simulator.',
          goal + ' Choose an event that represents a meaningful outcome. Use secondary events for diagnosis.',
          optimization
        ];
        byId('advisorAnswer').textContent = messages[Number(question.value)];
        const visible = question.value === '2' ? ideas.slice(0, 2)
          : ['4', '5'].includes(question.value) ? ideas.slice(0, 1) : ideas;
        for (const idea of visible) {
          const { draft } = idea;
          const preview = execute('simulate_campaign', { draft }).scenarios.base;
          const card = node('article');
          card.className = 'card';
          const details = node('dl');
          for (const [label, value] of [
            ['Objective', draft.objective], ['Audience hypothesis', draft.audience], ['Keyword themes', draft.keywords],
            ['Landing page', draft.landingPage || 'Add a landing page'], ['Draft headline', draft.headline],
            ['Draft description', draft.description], ['Proposed conversion', draft.conversionEvent || 'Choose an event'],
            ['Measurement readiness', idea.readiness], ['Profile evidence', idea.evidence.join(' · ')],
            ['Suggested experiment', idea.experiment], ['Assumptions and limitations', idea.limitations.join(' ')],
            ['Base simulation', currency.format(Number(draft.budget)) + ' hypothetical budget · '
              + currency.format(preview.cpc) + ' assumed CPC · ' + preview.rate + '% assumed conversion rate · '
              + preview.clicks.toFixed(1) + ' modeled clicks · ' + preview.conversions.toFixed(1) + ' modeled conversions']
          ]) details.append(node('dt', label), node('dd', value));
          const button = node('button', 'Edit in Campaign Planner');
          button.type = 'button';
          button.className = 'secondary';
          button.onclick = () => transfer(app, environment, draft);
          card.append(node('h3', draft.name + ' · ' + draft.channel), details, button);
          results.append(card);
        }
      } catch (error) {
        byId('advisorAnswer').textContent = error.message;
      }
    }
    byId('advisorForm').onsubmit = submission => { submission.preventDefault(); render(); };
    return { show(currentApp, currentEnvironment) { app = currentApp; environment = currentEnvironment; render(); } };
  }

  root.CampaignRelayMarketingUI = { createProfileEditor, createAdvisor };
})(globalThis);
