/* Offline assessment of captured synthetic response and audit evidence. */
(function (root) {
  'use strict';

  const labels = {
    passed: 'Passed', failed: 'Failed', unavailable: 'Unavailable', unsupported: 'Unsupported',
    optional: 'Optional', not_applicable: 'Not applicable', intentionally_blocked: 'Intentionally blocked'
  };
  const topics = {
    application: ['BrushBeats', '/guided-routines', 'Guided brushing routines and setup'],
    retail: ['Cedar & Thread', '/shop/repair-kits', 'Clothing repair kits and product instructions'],
    local: ['Harbour Bike Repair', '/book', 'Bike repair services and booking information'],
    saas: ['MapleDesk', '/trial', 'Client onboarding guides and trial information']
  };
  const baselineTime = '2026-12-09T12:00:00Z';
  const comparisonTime = '2026-12-10T12:00:00Z';
  const REDIRECT_STATUS = new Set([301, 302, 303, 307, 308]);
  const check = (id, title, status, detail, evidence) => ({ id, title, status, detail, evidence });
  const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
  const string = value => typeof value === 'string';
  const strings = value => Array.isArray(value) && value.every(string);
  const owns = (value, key) => Object.hasOwn(value, key);

  function webUrl(raw, base) {
    if (!string(raw) || !raw.trim()) return null;
    try {
      const url = new URL(raw, base);
      if (['https:', 'http:'].includes(url.protocol) && !url.username && !url.password
          && !url.hash && !/[\s\\]/.test(raw)) return url;
    } catch { /* Invalid URL. */ }
    return null;
  }

  function capture(input, target, types, missing = 'unavailable') {
    let url = webUrl(target, input.origin);
    const trail = [];
    const finish = (status, detail, body = null) =>
      ({ status, detail, body, url: url?.href, evidence: trail.join(' → ') || 'No captured response' });
    if (input.candidatePaths && (!url || url.origin !== input.origin
        || !input.candidatePaths.includes(url.pathname + url.search))) {
      return finish('unavailable', 'Discovered resource is outside the approved capture scope.');
    }
    const visited = new Set();
    while (url && url.origin === input.origin && !visited.has(url.href) && visited.size < 6) {
      visited.add(url.href);
      const path = url.pathname + url.search;
      const response = owns(input.responses, path) ? input.responses[path] : null;
      if (!response) return finish('unavailable', 'No response was recorded for ' + path + '.');
      const type = (response.type || '').split(';')[0].trim().toLowerCase();
      trail.push(path + (response.status ? ' · HTTP ' + response.status : ' · no HTTP response')
        + (type ? ' · ' + type : '') + (response.receivedAt ? ' · ' + response.receivedAt : ''));
      if (response.error && !REDIRECT_STATUS.has(response.status)) {
        return finish(response.error === 'invalid_utf8' || response.error === 'invalid_encoding' ? 'failed'
          : response.error === 'body_limit' || response.error === 'unsupported_encoding' ? 'unsupported'
            : 'unavailable', 'Capture ended with ' + response.error.replaceAll('_', ' ') + '.');
      }
      if (REDIRECT_STATUS.has(response.status)) {
        if (response.error) return finish('failed', 'Captured redirect is invalid.');
        url = response.location ? webUrl(response.location, url.href) : null;
        if (input.candidatePaths && (!url || url.origin !== input.origin
            || !input.candidatePaths.includes(url.pathname + url.search))) break;
        continue;
      }
      if ([404, 410].includes(response.status)) return finish(missing, 'Resource absent.');
      if ([401, 403].includes(response.status) && input.blockedPaths?.includes(path)) {
        return finish('intentionally_blocked', 'Access restriction matches the declared scope.');
      }
      if (response.status === 429 || response.status >= 500) return finish('unavailable', 'Server or rate-limit response withheld evidence.');
      if (response.status !== 200) return finish('failed', 'Unexpected HTTP status.');
      if (types.every(candidate => candidate !== 'text/html')
          && (type === 'text/html' || /^(?:\s|<!--[\s\S]*?-->)*<(?:!doctype\s+html|html\b|head\b|body\b|div\b|script\b)/i.test(response.body))) {
        return finish('failed', 'HTML served at a machine-readable route. Check for a SPA fallback.');
      }
      if (!types.includes(type)) return finish('failed', 'Unexpected content type.');
      if (!string(response.body) || response.body.length > 524288) {
        return finish('unsupported', 'Body missing or over the Phase 1 inspection limit.');
      }
      return finish('passed', '', response.body.replace(/^\uFEFF/, ''));
    }
    return finish('failed', 'Redirect or discovery target is invalid, out of scope, cyclic, or over the hop limit.');
  }

  function parseRobots(body) {
    const groups = [];
    const sitemaps = [];
    const managed = [];
    let group;
    let managedBlock = false;
    let malformed = false;
    for (const raw of body.split(/\r?\n/)) {
      if (/^\s*#\s*BEGIN Cloudflare Managed/i.test(raw)) managedBlock = true;
      if (/^\s*#\s*END Cloudflare Managed/i.test(raw)) managedBlock = false;
      const line = raw.split('#')[0].trim();
      if (!line) continue;
      const parts = /^([\w-]+)\s*:\s*(.*)$/.exec(line);
      if (!parts) { malformed = true; continue; }
      const [, field, value] = parts;
      const key = field.toLowerCase();
      if (managedBlock) managed.push(line);
      if (key === 'sitemap') sitemaps.push(value);
      if (key === 'user-agent') {
        if (!/^(?:[a-z_-]+|\*)$/i.test(value)) { malformed = true; continue; }
        if (!group || group.hasRules) groups.push(group = { agents: [], rules: [], signals: [], hasRules: false });
        group.agents.push(value.toLowerCase());
      }
      if (['allow', 'disallow'].includes(key)) {
        if (!group || (value && !value.startsWith('/'))) { malformed = true; continue; }
        group.hasRules = true;
        if (value) group.rules.push({ key, value });
      }
      if (key === 'content-signal') {
        if (!group) { malformed = true; continue; }
        group.signals.push(...value.toLowerCase().split(',').map(item => item.trim()));
      }
    }
    return { groups, sitemaps, managed, malformed };
  }

  function normalizeOctets(path) {
    return encodeURI(path).replace(/%25([\da-f]{2})/gi, '%$1').replace(/%([\da-f]{2})/gi, (_, code) => {
      const char = String.fromCharCode(parseInt(code, 16));
      return /[a-z\d._~-]/i.test(char) ? char : '%' + code.toUpperCase();
    });
  }

  function matchingGroups(groups, agent) {
    const exact = groups.filter(group => group.agents.includes(agent.toLowerCase()));
    return exact.length ? exact : groups.filter(group => group.agents.includes('*'));
  }

  function matchesRobotsPattern(pattern, anchored, path) {
    const [prefix, ...rest] = pattern.split('*');
    if (!rest.length) return anchored ? path === prefix : path.startsWith(prefix);
    if (!path.startsWith(prefix)) return false;
    const suffix = anchored ? rest.pop() : '';
    if (!path.endsWith(suffix)) return false;
    const limit = path.length - suffix.length;
    let cursor = prefix.length;
    for (const part of rest) {
      const index = path.indexOf(part, cursor);
      if (index < 0 || index + part.length > limit) return false;
      cursor = index + part.length;
    }
    return cursor <= limit;
  }

  function robotsDecision(groups, agent, path) {
    const normalized = normalizeOctets(path);
    const matches = matchingGroups(groups, agent).flatMap(group => group.rules).flatMap(rule => {
      const anchored = rule.value.endsWith('$');
      const pattern = normalizeOctets(anchored ? rule.value.slice(0, -1) : rule.value);
      return matchesRobotsPattern(pattern, anchored, normalized)
        ? [{ ...rule, length: pattern.replace(/%[\da-f]{2}/ig, 'x').length + Number(anchored) }] : [];
    });
    matches.sort((a, b) => b.length - a.length || Number(b.key === 'allow') - Number(a.key === 'allow'));
    return matches[0] || { key: 'allow', value: '(no matching rule)' };
  }

  const policies = [
    ['traditional', 'Traditional search', 'Googlebot', []],
    ['ai_search', 'AI search', 'OAI-SearchBot', ['search', 'ai-input']],
    ['training', 'Training crawler', 'GPTBot', ['ai-train']],
    ['agent_access', 'User-initiated agent access', 'ChatGPT-User', []]
  ];
  function policyChecks(input, robots, parsed) {
    return policies.map(([id, title, agent, signalKeys]) => {
      const intended = input.intent[id];
      if (!parsed && (id !== 'agent_access' || !input.edgeAgent)) {
        return check(id, title, 'unavailable', 'Declared intent: ' + intended + '. Effective policy unresolved.', robots.evidence);
      }
      const groups = parsed?.groups || [];
      const signals = [...new Set([...groups.filter(group => group.agents.includes('*')),
        ...matchingGroups(groups, agent)].flatMap(group => group.signals))]
        .filter(item => signalKeys.includes(item.split('=')[0]));
      const decisions = input.paths.map(path => ({ path, ...robotsDecision(groups, agent, path) }));
      const edges = id === 'agent_access' ? input.edgeAgent : null;
      const observed = id === 'agent_access' ? edges : decisions.every(row => row.key === 'allow') ? 'allow'
        : decisions.every(row => row.key === 'disallow') ? 'block' : 'mixed';
      const conflict = signals.some(signal => signals.includes(signal.replace(/=(yes|no)$/, (_, value) =>
        value === 'yes' ? '=no' : '=yes')) && /=(yes|no)$/.test(signal))
        || signals.some(signal => signal.endsWith('=no') && intended === 'allow'
          || signal === 'ai-train=yes' && intended === 'block');
      const status = conflict ? 'failed' : !observed ? 'unavailable' : observed !== intended ? 'failed'
        : observed === 'block' ? 'intentionally_blocked' : 'passed';
      const rules = parsed ? decisions.map(row => row.path + ' ' + row.key + ' ' + row.value).join('; ') : 'no robots evidence';
      const note = id === 'agent_access' ? ' Robots declarations alone cannot establish agent access.' : '';
      return check(id, title, status, 'Declared ' + intended + ' · observed ' + (observed || 'unknown') + '.'
        + (conflict ? ' Conflicting usage signals or intent.' : '') + note,
      agent + ' · ' + rules + (signals.length ? ' · Content-Signal ' + signals.join(', ') : '')
        + (edges ? ' · fixture edge policy ' + edges : ''));
    });
  }

  const xmlNamespace = 'http://www.sitemaps.org/schemas/sitemap/0.9';
  function sitemapEntries(body, url) {
    if (/<!DOCTYPE|<!ENTITY/i.test(body)) throw Error('DTD and entities are outside this check.');
    if (typeof DOMParser === 'undefined') throw Error('XML parser unavailable.');
    const doc = new DOMParser().parseFromString(body, 'application/xml');
    const top = doc.documentElement;
    if (doc.getElementsByTagNameNS('*', 'parsererror').length || top?.namespaceURI !== xmlNamespace
        || !['urlset', 'sitemapindex'].includes(top.localName)) throw Error('Malformed XML or invalid sitemap root.');
    const index = top.localName === 'sitemapindex';
    const children = Array.from(top.children).filter(node => node.namespaceURI === xmlNamespace);
    if (!children.length || children.length > 50000) throw Error('Invalid sitemap entry count.');
    const origin = new URL(url).origin;
    const locations = children.map(node => {
      const loc = Array.from(node.children).filter(child => child.namespaceURI === xmlNamespace && child.localName === 'loc');
      const raw = loc[0]?.textContent.trim();
      const target = webUrl(raw);
      if (node.localName !== (index ? 'sitemap' : 'url') || loc.length !== 1 || loc[0].children.length
          || !raw || raw.length >= 2048 || !target || target.origin !== origin) {
        throw Error('Invalid or out-of-scope sitemap entry.');
      }
      return target.href;
    });
    return { index, locations };
  }

  function evaluateSitemaps(input, parsed, sitemapParser) {
    const targets = [...new Set(parsed?.sitemaps.length ? parsed.sitemaps : ['/sitemap.xml'])];
    const checks = [];
    const seen = new Set();
    const inspect = (url, id, required, child = false) => {
      const response = capture(input, url, ['application/xml', 'text/xml'], required ? 'failed' : 'unavailable');
      let { status, detail } = response;
      if (status === 'passed') {
        try {
          const { index, locations } = sitemapParser(response.body, response.url);
          if (index && child) throw Error('Nested sitemap index.');
          if (seen.has(response.url)) throw Error('Repeated sitemap destination.');
          seen.add(response.url);
          detail = locations.length + (index ? ' child sitemap reference(s).' : ' in-scope URL(s).');
          if (!index && parsed && locations.some(location => {
            const page = new URL(location);
            return robotsDecision(parsed.groups, 'Googlebot', page.pathname + page.search).key === 'disallow';
          })) {
            status = 'failed';
            detail += ' Includes URLs blocked for Googlebot.';
          }
          if (index) for (const [position, location] of locations.slice(0, 4).entries()) {
            inspect(location, id + '-child-' + position, true, true);
          }
          if (index && locations.length > 4) {
            status = 'unavailable';
            detail += ' Only four child references can be inspected per index.';
          }
        } catch (error) {
          status = error.message === 'XML parser unavailable.' ? 'unsupported' : 'failed';
          detail = error.message;
        }
      }
      checks.push(check(id, 'Sitemap', status, detail, response.evidence));
    };
    targets.slice(0, 4).forEach((url, i) => inspect(url, 'sitemap-' + i, Boolean(parsed?.sitemaps.length)));
    if (targets.length > 4) checks.push(check('sitemap-limit', 'Sitemap coverage', 'unavailable',
      'Only four declared sitemap roots can be inspected.', targets.length + ' Sitemap directives'));
    return checks;
  }

  function llmsCheck(response) {
    if (response.status !== 'passed') return check('llms', 'llms.txt', response.status, response.detail, response.evidence);
    const lines = response.body.trim().split(/\r?\n/);
    if (!/^#\s+\S/.test(lines[0])) {
      return check('llms', 'llms.txt', 'failed', 'The first heading must be a site or project H1.', response.evidence);
    }
    const baseLine = lines.find(line => /^Base URL:/i.test(line));
    const base = baseLine ? webUrl(baseLine.slice(9).trim()) : webUrl(response.url);
    if (!base) return check('llms', 'llms.txt', 'failed', 'Invalid Base URL.', response.evidence);
    if (baseLine && !base.pathname.endsWith('/')) base.pathname += '/';
    const entries = lines.flatMap(line => {
      const match = /^\s*[-*+]\s+\[([^\]]+)\]\(([^\s)]+)\)(?:\s*:\s*(.*))?/.exec(line);
      return match ? [match] : [];
    });
    if (entries.some(match => !webUrl(match[2], base.href))) {
      return check('llms', 'llms.txt', 'failed', 'A resource link has an invalid or unsupported URL.', response.evidence);
    }
    const curated = lines.some(line => /^>\s+\S/.test(line)) && entries.some(match => match[3]?.trim());
    return { ...check('llms', 'llms.txt', 'passed',
      curated ? 'Project heading, summary and described resource links present.'
        : 'Required heading present. Add a short summary and curated resource descriptions for usefulness.',
      response.evidence), qualityGap: !curated };
  }

  const urn = /^urn:air:[a-z\d.-]+:(?:[a-z\d._~!$&'()*+,;=@/-]|%[\da-f]{2})+(?::(?:[a-z\d._~!$&'()*+,;=@/-]|%[\da-f]{2})+)?$/i;
  const uri = value => string(value) && /^[a-z][a-z\d+.-]*:\S+$/i.test(value);
  function validArdEntry(entry) {
    if (!object(entry) || !string(entry.identifier) || !urn.test(entry.identifier)
        || !string(entry.displayName) || !string(entry.type) || owns(entry, 'url') === owns(entry, 'data')
        || (owns(entry, 'data') ? !object(entry.data) : !uri(entry.url))) return false;
    const fields = {
      '@id': string, '@context': value => uri(value) || object(value) || Array.isArray(value),
      representativeQueries: strings, capabilities: strings, tags: strings, description: string, version: string,
      updatedAt: value => string(value) && /^\d{4}-\d\d-\d\dT.*(?:Z|[+-]\d\d:\d\d)$/i.test(value)
        && Number.isFinite(Date.parse(value)),
      metadata: value => object(value) && Object.values(value).every(item => item === null
        || ['string', 'number', 'boolean'].includes(typeof item)),
      TrustManifest: value => object(value) && string(value.identity)
        && (!owns(value, 'identityType') || string(value.identityType))
        && (!owns(value, 'signature') || string(value.signature))
        && (!owns(value, 'trustSchema') || object(value.trustSchema)
          && ['identifier', 'version', 'governanceUri', 'verificationMethods'].every(key =>
            !owns(value.trustSchema, key) || ({ governanceUri: uri, verificationMethods: strings }[key] || string)(value.trustSchema[key])))
        && (!owns(value, 'attestations') || Array.isArray(value.attestations) && value.attestations.every(item =>
          object(item) && string(item.type) && uri(item.uri)
          && ['mediaType', 'digest'].every(key => !owns(item, key) || string(item[key]))))
        && (!owns(value, 'provenance') || Array.isArray(value.provenance) && value.provenance.every(item =>
          object(item) && string(item.relation) && string(item.sourceId)
          && (!owns(item, 'sourceDigest') || string(item.sourceDigest))))
    };
    return Object.entries(fields).every(([key, validate]) => !owns(entry, key) || validate(entry[key]));
  }

  function ardManifest(response, id, advertised) {
    let { status, detail } = response;
    let entries = [];
    if (status === 'passed') {
      try {
        const body = JSON.parse(response.body);
        if (!object(body) || !Array.isArray(body.entries) || !body.entries.every(validArdEntry)) {
          throw Error('Manifest entries do not satisfy the ARD v0.91 structural schema.');
        }
        entries = body.entries;
        const thin = entries.filter(item => !item.representativeQueries
          || item.representativeQueries.length < 2 || item.representativeQueries.length > 5).length;
        detail = entries.length + ' structurally valid ARD entries.'
          + (thin ? ' ' + thin + ' could use 2–5 representative queries.' : '');
      } catch (error) {
        status = 'failed';
        detail = error instanceof SyntaxError ? 'Malformed ARD JSON.' : error.message;
      }
    }
    return { row: check(id, advertised ? 'Linked ARD manifest' : 'Well-known ARD manifest', status, detail, response.evidence),
      entries };
  }

  const auditIds = ['agent-accessibility-tree', 'cumulative-layout-shift', 'llms-txt', 'ard-schema',
    'webmcp-registered-tools', 'webmcp-form-coverage', 'webmcp-schema-validity'];
  function auditEvidence(provider, record, input) {
    const id = 'audit-' + provider;
    const page = input.origin + input.paths[0];
    if (!record || record.requestedUrl !== page || (record.finalDisplayedUrl && record.finalDisplayedUrl !== page)
        || !/^\d+\.\d+\.\d+$/.test(record.lighthouseVersion || '')) {
      return [check(id, provider, 'unavailable', 'No matching versioned report.', 'No scoped report')];
    }
    const evidence = provider + ' · Lighthouse ' + record.lighthouseVersion + ' · ' + input.paths[0];
    const refs = record.categories?.['agentic-browsing']?.auditRefs;
    if (!Array.isArray(refs)) {
      const [major, minor] = record.lighthouseVersion.split('.').map(Number);
      const unsupported = major < 13 || (major === 13 && minor < 3);
      return [check(id, provider, unsupported ? 'unsupported' : 'unavailable',
        unsupported ? 'The fixture engine predates the Agentic Browsing category.'
          : 'The artifact omits the Agentic Browsing category.', evidence)];
    }
    return auditIds.filter(audit => refs.some(ref => ref.id === audit)).map(audit => {
      const result = record.audits?.[audit];
      const mode = result?.scoreDisplayMode;
      const registration = audit === 'webmcp-registered-tools' && mode === 'informative';
      const count = registration && Array.isArray(result.details?.items) ? result.details.items
        .filter(table => table?.type === 'table' && Array.isArray(table.items))
        .reduce((total, table) => total + table.items.length, 0) : 0;
      const status = mode === 'notApplicable' ? 'not_applicable' : mode === 'error' ? 'failed'
        : registration ? count ? 'passed' : 'not_applicable'
        : !result || !['binary', 'numeric'].includes(mode) || !Number.isFinite(result.score) ? 'unavailable'
          : result.score >= (mode === 'numeric' ? 0.9 : 1) && result.score <= 1 ? 'passed' : 'failed';
      return check(id + '-' + audit, provider + ' · ' + audit, status,
        registration ? count + ' registrations in the captured audit.'
          : status === 'passed' || status === 'failed' ? 'Audit result from the captured report.'
          : 'No applicable scored result in this runtime.', evidence);
    }).concat(auditIds.some(audit => refs.some(ref => ref.id === audit)) ? [] :
      [check(id, provider, 'unsupported', 'No recognized audit IDs in the selected category.', evidence)]);
  }

  function evaluate(input, sitemapParser = sitemapEntries) {
    const robots = capture(input, '/robots.txt', ['text/plain']);
    const parsed = robots.body === null ? null : parseRobots(robots.body);
    const checks = [check('robots', 'Effective robots.txt', parsed?.malformed ? 'failed' : robots.status,
      parsed?.malformed ? 'Malformed robots directive. Effective policy is unresolved.'
        : parsed ? 'Parsed the delivered response, including any marked managed block.' : robots.detail,
      robots.evidence + (parsed?.managed.length ? ' · Managed block: ' + parsed.managed.join(' | ') : ''))];
    if (input.candidatePaths) {
      const home = capture(input, '/', ['text/html', 'application/xhtml+xml']);
      checks.push(check('homepage', 'Homepage', home.status, home.detail || 'Captured HTML metadata.', home.evidence));
    }
    const validRobots = parsed?.malformed ? null : parsed;
    checks.push(...policyChecks(input, robots, validRobots), ...evaluateSitemaps(input, validRobots, sitemapParser),
      llmsCheck(capture(input, '/llms.txt', ['text/plain', 'text/markdown'], 'optional')));

    const manifests = [ardManifest(capture(input, '/.well-known/ard.json',
      ['application/json', 'application/ld+json', 'application/ard+json'], 'optional'), 'ard', false)];
    const homepageLinks = (input.homepage?.headLinks || []).filter(link =>
      string(link.rel) && link.rel.toLowerCase().split(/\s+/).includes('ard'));
    for (const [i, { href }] of homepageLinks.slice(0, 4).entries()) {
      const target = webUrl(href, input.homepage.url)?.href;
      manifests.push(ardManifest(capture(input, target, ['application/json', 'application/ld+json',
        'application/ard+json'], 'failed'), 'ard-link-' + i, true));
    }
    checks.push(...manifests.map(item => item.row));
    if (homepageLinks.length > 4) checks.push(check('ard-limit', 'Linked ARD coverage', 'unavailable',
      'Only four linked manifests can be inspected.', homepageLinks.length + ' captured rel=ard links'));
    const advertised = new Set(manifests.flatMap(item => item.entries.map(entry => entry.type)));
    const audits = Object.entries(input.audits).flatMap(([provider, report]) => auditEvidence(provider, report, input));
    checks.push(...audits);
    const webmcp = audits.find(row => row.id.endsWith('-webmcp-registered-tools') && row.status === 'passed');
    checks.push(check('webmcp', 'WebMCP', webmcp || input.webmcpMarkup ? 'passed'
      : input.applicable.webmcp ? 'unsupported' : 'not_applicable',
    webmcp ? 'Registration evidence in a supported audit.' : input.webmcpMarkup
      ? 'Declarative form marker captured. Runtime registration remains unverified.'
      : 'No supported runtime registration evidence for this scope.',
    webmcp?.evidence || (input.webmcpMarkup ? 'Captured homepage form metadata' : 'Fixture capability declaration')));
    const a2a = capture(input, '/.well-known/agent-card.json', ['application/json'], 'optional');
    const advertisedA2a = advertised.has('application/a2a-agent-card+json');
    let cardStatus = a2a.status;
    if (a2a.body !== null) {
      try {
        const card = JSON.parse(a2a.body);
        cardStatus = object(card) && string(card.name) && Boolean(card.name.trim())
          && Array.isArray(card.skills) && Boolean(card.skills.length)
          && (Array.isArray(card.supportedInterfaces) && Boolean(card.supportedInterfaces.length) || Boolean(webUrl(card.url)))
          ? 'passed' : 'failed';
      } catch { cardStatus = 'failed'; }
    }
    if (cardStatus === 'optional' || (input.candidatePaths && cardStatus === 'unavailable')) cardStatus = advertisedA2a ? 'passed'
      : input.applicable.a2a ? 'optional' : 'not_applicable';
    checks.push(check('a2a', 'A2A', cardStatus, a2a.body !== null
      ? 'Agent Card discovery and basic shape check.' : advertisedA2a ? 'Advertised in ARD.' : a2a.detail, a2a.evidence));
    for (const [id, title, type] of [
      ['mcp', 'MCP', 'application/mcp-server-card+json'], ['skills', 'Agent Skills', 'application/ai-skill+md']
    ]) {
      const present = advertised.has(type);
      checks.push(check(id, title, present ? 'passed' : input.applicable[id] ? 'optional' : 'not_applicable',
        present ? 'An ARD entry advertises this resource. Runtime and artifact contents remain unverified.'
          : 'No advertisement in the inspected manifests.', present ? 'Validated ARD entry type' : 'Declared fixture scope'));
    }
    return checks;
  }

  function fixture(type, environment, after) {
    const [name, page, description] = topics[type] || topics.saas;
    const dev = environment === 'development';
    const origin = 'https://' + (dev ? 'dev.' : '') + (owns(topics, type) ? type : 'saas') + '.example';
    const html = '<!doctype html><html><body><div id="app"></div></body></html>';
    const response = (contentType, body) => ({ status: 200, type: contentType, body });
    const missing = { status: 404 };
    const robots = dev ? 'User-agent: *\nDisallow: /'
      : [
        '# BEGIN Cloudflare Managed content',
        'User-agent: *',
        'Content-Signal: search=yes, ai-train=no',
        ...(after && type === 'retail' ? ['Content-Signal: ai-train=yes'] : []),
        'Allow: /',
        'User-agent: GPTBot',
        'Disallow: /',
        '# END Cloudflare Managed content',
        'User-agent: OAI-SearchBot',
        after || type !== 'application' ? 'Allow: /' : 'Disallow: /',
        'Sitemap: ' + origin + '/sitemap.xml'
      ].join('\n');
    const sitemap = '<urlset xmlns="' + xmlNamespace + '"><url><loc>'
      + origin + page + '</loc></url></urlset>';
    const llms = '# ' + name + '\n\n> ' + description + '.\n\n## Resources\n\n- ['
      + description + '](' + page + '): Start here for public information.';
    const json = value => response('application/json', JSON.stringify(value));
    const ard = json({ entries: [
      { identifier: 'urn:air:saas.example:public-docs:mcp', displayName: 'Public docs search',
        type: 'application/mcp-server-card+json', representativeQueries: ['Where are the docs?', 'How do I start?'],
        url: origin + '/public-mcp-card.json' },
      { identifier: 'urn:air:saas.example:help:skill', displayName: 'Help guide',
        type: 'application/ai-skill+md', url: origin + '/help/SKILL.md' }
    ] });
    const applicable = { webmcp: !dev && type === 'local', mcp: !dev && type === 'saas',
      a2a: !dev && type === 'saas', skills: !dev && type === 'saas' };
    const wellKnown = dev ? missing : type === 'application' && !after ? response('text/html', html)
      : type === 'saas' && !after ? response('application/json', '{"entries": [}')
        : missing;
    const audits = dev ? { Lighthouse: null, PageSpeed: null } : {
      Lighthouse: {
        requestedUrl: origin + page, lighthouseVersion: type === 'retail' ? '13.0.0' : '13.6.0',
        ...(type === 'retail' ? {} : {
          categories: { 'agentic-browsing': { auditRefs: [
            { id: 'agent-accessibility-tree' }, { id: 'webmcp-registered-tools' }
          ] } },
          audits: {
            'agent-accessibility-tree': { scoreDisplayMode: 'binary', score: after || type !== 'local' ? 1 : 0 },
            'webmcp-registered-tools': applicable.webmcp && after
              ? { scoreDisplayMode: 'informative', details: { items: [{ type: 'table', items: [{}] }] } }
              : { scoreDisplayMode: 'notApplicable', score: null }
          }
        })
      },
      PageSpeed: {
        requestedUrl: origin + page, lighthouseVersion: '13.6.0',
        ...(type === 'saas' ? {
          categories: { 'agentic-browsing': { auditRefs: [{ id: 'llms-txt' }] } },
          audits: { 'llms-txt': { scoreDisplayMode: 'binary', score: 1 } }
        } : {})
      }
    };
    return {
      origin, paths: [page, '/'], intent: { traditional: dev ? 'block' : 'allow', ai_search: dev ? 'block' : 'allow',
        training: 'block', agent_access: dev ? 'block' : 'allow' },
      edgeAgent: dev ? 'block' : 'allow', applicable, audits,
      blockedPaths: dev ? ['/sitemap.xml'] : [],
      homepage: { url: origin + '/', headLinks: applicable.mcp && after
        ? [{ rel: 'ard', href: '/discovery/resources.json' }] : [] },
      webmcpMarkup: applicable.webmcp && after,
      responses: {
        '/robots.txt': response('text/plain; charset=utf-8', robots),
        '/sitemap.xml': dev ? { status: 403 } : type === 'retail' && !after
          ? response('application/xml', '<urlset><url></urlset>') : response('application/xml', sitemap),
        '/llms.txt': dev || type === 'retail' ? missing : type === 'application' && !after
          ? response('text/plain', 'Welcome to our site.') : type === 'local' && !after
            ? response('text/plain', '# ' + name) : response('text/markdown', llms),
        '/.well-known/ard.json': type === 'saas' && applicable.mcp && after
          ? { status: 302, location: '/discovery/resources.json' } : wellKnown,
        '/discovery/resources.json': ard,
        '/.well-known/agent-card.json': applicable.a2a && after ? json({
          name: 'MapleDesk help', skills: [{ id: 'help' }],
          supportedInterfaces: [{ url: origin + '/agent', protocolBinding: 'JSONRPC' }]
        }) : missing
      }
    };
  }

  function actionsFor(checks, environment) {
    return checks.filter(row => row.status === 'failed' || row.qualityGap).map(row => {
      const policy = policies.some(([id]) => id === row.id);
      const title = row.qualityGap ? 'Curate llms.txt resource links' : 'Review ' + row.title;
      const work = policy ? 'Reconcile the delivered robots groups and any managed CDN policy with the stated intent.'
        : row.id.startsWith('audit-') ? 'Inspect the reported audit on the same device and engine version.'
          : row.qualityGap ? 'Add a short site summary and describe a few authoritative public resources.'
            : 'Correct the response or file structure and check routing precedence for the reported endpoint.';
      return { id: row.id, title, priority: policy || row.id === 'robots' ? 'High' : row.qualityGap ? 'Low' : 'Medium',
        evidence: row.evidence, prompt: 'For the ' + environment + ' scope, investigate ' + row.title + '. '
          + row.detail + ' ' + work + ' Compare the same captured checks before and after any separately approved change.' };
    }).sort((a, b) => ['High', 'Medium', 'Low'].indexOf(a.priority) - ['High', 'Medium', 'Low'].indexOf(b.priority));
  }

  function assessment(scope, profileType, sitemapParser) {
    if (!['development', 'production'].includes(scope.environment)) throw Error('Select an application environment.');
    const baseline = fixture(profileType, scope.environment, false);
    const before = evaluate(baseline, sitemapParser);
    const after = evaluate(fixture(profileType, scope.environment, true), sitemapParser);
    const old = new Map(before.map(row => [row.id, row]));
    const next = new Map(after.map(row => [row.id, row]));
    const comparison = [...new Set([...old.keys(), ...next.keys()])].map(id => {
      const previous = old.get(id);
      const current = next.get(id);
      let change = 'Changed';
      if (previous?.status !== 'failed' && current?.status === 'failed') change = 'Regression';
      else if (previous?.status === 'failed' && current
          && !['failed', 'unavailable', 'unsupported'].includes(current.status)) change = 'Failure cleared';
      else if (previous?.detail === current?.detail && previous?.status === current?.status
          && previous?.evidence === current?.evidence && previous?.qualityGap === current?.qualityGap) change = 'Unchanged';
      return { title: previous?.title || current.title, previous, current, change };
    });
    return { ...advisorEvidence(scope, before, 'fixture', baselineTime), scope, before, comparison,
      originUrl: baseline.origin, comparisonTime };
  }

  function advisorEvidence(scope, checks, origin, retrievedAt) {
    const recommendations = actionsFor(checks, scope.environment);
    const evaluated = checks.filter(row => !['unsupported', 'unavailable'].includes(row.status)
      && (origin === 'fixture' || !['not_applicable'].includes(row.status))).length;
    return { recommendations, evidence: { scope, source: 'ai_discoverability', origin,
      coverage: evaluated === checks.length ? 'complete' : evaluated ? 'partial' : 'unavailable',
      observation: recommendations.length + ' recommended zero-spend action(s) for this environment.',
      period: origin === 'fixture' ? 'Single synthetic snapshot' : 'Bounded read-only capture',
      retrievedAt, freshness: null, checks } };
  }

  function createView(document, clipboard) {
    const byId = id => document.getElementById(id);
    const node = (tag, value) => {
      const element = document.createElement(tag);
      element.textContent = value;
      return element;
    };
    return { show(result, name) {
      byId('discoverabilityScope').textContent = name + ' · ' + result.scope.environment.toUpperCase()
        + ' · ' + result.originUrl + ' · ' + result.evidence.retrievedAt.slice(0, 10);
      byId('discoverabilityDates').textContent = 'Synthetic baseline ' + result.evidence.retrievedAt.slice(0, 10)
        + ' · simulated follow-up ' + result.comparisonTime.slice(0, 10);
      byId('discoverabilityChecks').replaceChildren(...result.before.map(row => {
        const tr = node('tr', '');
        tr.append(...[row.title, labels[row.status], row.detail, row.evidence].map(value => node('td', value)));
        return tr;
      }));
      const outcome = row => row ? labels[row.status] + ' · ' + row.detail : 'No check in this snapshot';
      byId('discoverabilityComparison').replaceChildren(...result.comparison.map(({ title, previous, current, change }) => {
        const tr = node('tr', '');
        tr.append(...[title, outcome(previous), outcome(current), change].map(value => node('td', value)));
        return tr;
      }));
      byId('discoverabilityNoActions').hidden = Boolean(result.recommendations.length);
      byId('discoverabilityActions').replaceChildren(...result.recommendations.map(action => {
        const li = node('li', '');
        const copy = node('button', 'Copy developer prompt');
        copy.type = 'button';
        const status = node('span', '');
        status.setAttribute('role', 'status');
        copy.addEventListener('click', async () => {
          try { await clipboard.writeText(action.prompt); status.textContent = ' Prompt copied.'; }
          catch { status.textContent = ' Select the prompt text to copy it.'; }
        });
        const details = node('details', '');
        details.append(node('summary', 'Developer prompt'), node('pre', action.prompt), copy, status);
        li.append(node('strong', action.priority + ' · ' + action.title),
          node('p', action.evidence), details);
        return li;
      }));
    } };
  }

  const api = { labels, evaluate, capture, sitemapEntries, parseRobots, robotsDecision, validArdEntry,
    fixture, assessment, advisorEvidence, createView };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CampaignRelayDiscoverability = api;
})(globalThis);
