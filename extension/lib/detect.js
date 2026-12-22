// Veil detection engine. Plain script (no modules) so the same file runs
// in the extension's content script, the demo page and Node tests.
// Exposes globalThis.PasteGuard.

(function (root) {
  'use strict';

  // ---------- pattern rules ----------
  const luhn = digits => {
    let sum = 0, alt = false;
    for (let i = digits.length - 1; i >= 0; i--) {
      let n = +digits[i];
      if (alt) { n *= 2; if (n > 9) n -= 9; }
      sum += n; alt = !alt;
    }
    return sum % 10 === 0;
  };

  // the check digits every IBAN carries
  const iban = value => {
    const v = value.replace(/\s/g, '');
    if (v.length < 15 || v.length > 34) return false;
    let r = 0;
    for (const ch of (v.slice(4) + v.slice(0, 4))) for (const d of String(parseInt(ch, 36))) r = (r * 10 + +d) % 97;
    return r === 1;
  };

  // Rules with a group hide only the value after the label, like the code in "password: ...".
  const RULES = [
    { type: 'SECRET', label: 'API key or token', re: /\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|xox[abprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{35}|eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})/g },
    { type: 'EMAIL', label: 'Email address', re: /\b[A-Za-z0-9._%+-]{1,256}@[A-Za-z0-9.-]{1,255}\.[A-Za-z]{2,}\b/g },
    { type: 'SSN', label: 'Social Security number', re: /\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b/g },
    { type: 'CARD', label: 'Payment card number', re: /\b\d(?:[ -]?\d){12,18}\b/g, check: m => luhn(m.replace(/\D/g, '')) && !/^(\d)\1+$/.test(m.replace(/\D/g, '')) },
    { type: 'PHONE', label: 'Phone number', re: /(?<![\w-])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?![\w-])/g },
    { type: 'PHONE', label: 'Phone number', re: /(?<![\w])\+\d{1,3}(?:[\s.-]?\d{2,4}){3,5}(?![\w])/g },
    { type: 'IP', label: 'IP address', re: /\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b/g, check: m => !/^(?:0\.0\.0\.0|127\.0\.0\.1)$/.test(m) },
    { type: 'ADDRESS', label: 'Street address', re: /\b\d{1,5}\s+(?:[A-Z][A-Za-z]+\s){1,3}(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way|Place|Pl|Terrace|Parkway|Pkwy)\b\.?(?:\s(?:NW|NE|SW|SE|N|S|E|W)\b)?(?:,?\s(?:Apt|Suite|Ste|Unit|#)\.?\s?[\w-]+)?(?:,\s[A-Z][A-Za-z .]{2,25},\s[A-Z]{2}\s\d{5}(?:-\d{4})?)?/gd },
    { type: 'ADDRESS', label: 'Street address', re: /\b\d{1,5}\s+(?:(?!(?:the|a|an|of|to|on|in|at|and|or|people|days|weeks|miles|steps|from|down|up)\b)[a-z]{2,}\s){1,3}(?:street|st|avenue|ave|blvd|boulevard|rd)\b\.?(?=\s*(?:,|\n|$|(?:nw|ne|sw|se)\b))(?:\s(?:nw|ne|sw|se)\b)?(?:,?\s(?:apt|suite|ste|unit|#)\.?\s?[\w-]+)?(?:,\s[a-z][a-z .]{2,25},\s[a-z]{2}\s\d{5}(?:-\d{4})?)?/gdi },
    { type: 'ADDRESS', label: 'Street address', re: /\bP\.?\s?O\.?\s?Box\s+\d+\b/gdi },
    { type: 'SECRET', label: 'Password or code', re: /\b(?:password|passcode|passwd|pwd|passphrase|pin|pin code|api[ _-]?key|client[ _-]?secret|secret[ _-]?key|access[ _-]?token|cvv2?|cvc)\s*(?:(?:[:=]|\bis\b)\s*)?["']?([^\s"',;]{2,}[^\s"',;.)])/gdi, check: m => /\d|[^A-Za-z0-9.()/-]/.test(m) },
    { type: 'SECRET', label: 'Password or code', re: /[?&](?:token|key|sig|signature|code|auth|access_token|api_key|password|secret)=([^\s&#"']{6,})/gdi },
    { type: 'SSN', label: 'Social Security number', re: /\b(?:ssn|social security)[^\d\n]{0,20}(\d{3}[ -]?\d{2}[ -]?\d{4})\b/gdi },
    { type: 'DOB', label: 'Date of birth', re: /\b(?:dob|d\.o\.b\.|date of birth|birth ?date|birthday|born)\s*(?:(?:is|on|:)\s*)?(\d{1,4}[\/.-]\d{1,2}[\/.-]\d{1,4}|(?:\d{1,2}\s)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s\d{1,2}?(?:,?\s?\d{4})?)/gdi },
    { type: 'IBAN', label: 'Bank account (IBAN)', re: /\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,3})?\b/gd, check: iban },
    { type: 'ID', label: 'Account or ID number', re: /\b(?:account|acct|routing|member|membership|policy|passport|licen[cs]e|claim|employee|patient|customer|subscriber|medical record|mrn|tax id|ein|tin|itin)\b\.?(?:\s*(?:number|no|num|id))?\.?\s*(?:(?:#|:|=|is)\s*)?#?((?=[A-Z0-9-]*\d{4})[A-Z]{0,4}\d[A-Z0-9-]{3,})\b/gdi, check: m => !/^(?:19|20)\d\d(?:-\d\d){0,2}$/.test(m) },
    { type: 'PHONE', label: 'Phone number', re: /(?<![\w.-])(?:\+?1)?[2-9]\d{2}[2-9]\d{6}(?![\w-])/gd },
    { type: 'IP', label: 'IP address', re: /(?<![\w:])(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}(?![\w:])/gd }
  ];

  const escapeRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const normKey = s => s.trim().replace(/\s+/g, ' ').toLowerCase();

  // "Acme Health = CLIENT" or just "Acme Health"
  function parseTerms(text) {
    return String(text || '').split(/\r?\n/).map(l => l.trim()).filter(l => l && !l.startsWith('#')).map(l => {
      const m = /^(.+?)\s*=\s*([A-Za-z][A-Za-z0-9 ]{0,20})$/.exec(l);
      const term = (m ? m[1] : l).trim();
      const label = (m ? m[2] : 'TERM').trim().toUpperCase().replace(/\s+/g, '_');
      return { term, label };
    }).filter(t => t.term.length >= 2);
  }

  const wordRe = term => new RegExp(`(?<![\\p{L}\\p{N}])${escapeRe(term)}(?![\\p{L}\\p{N}])`, 'giu');

  // Find everything sensitive. Returns non-overlapping spans sorted by position.
  // options: { rules: true|Set of types, terms: [{term,label}], ignore: [string], entities: [{text,type}] }
  function detect(text, options = {}) {
    text = String(text || '');
    const found = [];
    const ruleOn = t => options.rules === undefined || options.rules === true || (options.rules instanceof Set && options.rules.has(t));

    (options.terms || []).forEach(({ term, label }) => {
      for (const m of text.matchAll(wordRe(term))) found.push({ start: m.index, end: m.index + m[0].length, type: label, value: m[0], source: 'term', rank: 0 });
    });
    for (const rule of RULES) {
      if (!ruleOn(rule.type)) continue;
      for (const m of text.matchAll(rule.re)) {
        const g = m.length > 1 ? 1 : 0;
        if (rule.check && !rule.check(m[g])) continue;
        const start = g ? m.indices[1][0] : m.index;
        found.push({ start, end: start + m[g].length, type: rule.type, value: m[g], source: 'rule', rank: 1 });
      }
    }
    // Model findings only count if the exact text is really in the input.
    (options.entities || []).forEach(e => {
      const v = String(e.text || '').trim();
      const type = String(e.type || '').toUpperCase();
      if (v.length < 2 || !['PERSON', 'ORG'].includes(type)) return;
      for (const m of text.matchAll(wordRe(v))) found.push({ start: m.index, end: m.index + m[0].length, type, value: m[0], source: 'model', rank: 2 });
    });

    const ignore = new Set((options.ignore || []).map(normKey));
    const kept = [];
    found
      .filter(f => !ignore.has(normKey(f.value)))
      .sort((a, b) => a.rank - b.rank || (b.end - b.start) - (a.end - a.start) || a.start - b.start)
      .forEach(f => { if (!kept.some(k => f.start < k.end && k.start < f.end)) kept.push(f); });
    return kept.sort((a, b) => a.start - b.start);
  }

  // mapping: { byValue: { [type + '|' + normalized value]: placeholder }, byPlaceholder: { [placeholder]: original }, counters: { [type]: n } }
  const emptyMapping = () => ({ byValue: {}, byPlaceholder: {}, counters: {} });

  function placeholderFor(mapping, type, value, text = '') {
    const key = type + '|' + normKey(value);
    if (mapping.byValue[key]) return mapping.byValue[key];
    let n = (mapping.counters[type] || 0) + 1;
    while (text.includes(`[${type}_${n}]`)) n++; // the text already has this stand-in, so don't reuse it
    mapping.counters[type] = n;
    const ph = `[${type}_${n}]`;
    mapping.byValue[key] = ph;
    mapping.byPlaceholder[ph] = value;
    return ph;
  }

  // Replace the chosen spans with placeholders. Same value, same placeholder, every time.
  function mask(text, spans, mapping = emptyMapping()) {
    let out = '', pos = 0;
    const items = [];
    for (const s of spans) {
      const ph = placeholderFor(mapping, s.type, s.value, text);
      out += text.slice(pos, s.start) + ph;
      pos = s.end;
      if (!items.some(i => i.placeholder === ph)) items.push({ placeholder: ph, value: s.value, type: s.type, source: s.source });
    }
    return { text: out + text.slice(pos), items, mapping };
  }

  // Put the real values back. Accepts [PERSON_1], [PERSON 1] and the brackets
  // being dropped or bolded by the chat app's formatting.
  const PH_RE = /\[\s*([A-Z][A-Z0-9_]*?)[_ ](\d+)(?:[_ ](FIRST|LAST|SHORT))?\s*\]/g;
  function unmask(text, mapping) {
    if (!mapping) return String(text || '');
    return String(text || '').replace(PH_RE, (all, type, n, part) => mapping.byPlaceholder[`[${type}_${n}${part ? '_' + part : ''}]`] ?? all);
  }

  const LABELS = Object.fromEntries(RULES.map(r => [r.type, r.label]));
  Object.assign(LABELS, { PERSON: 'Person', ORG: 'Organization', TERM: 'Your term' });

  // Prompt for the optional local model pass.
  function modelMessages(text) {
    return [
      { role: 'system', content: 'You find names in text so they can be hidden before the text is shared. List every person\'s name and every company or organization name that appears in the text. Copy each one exactly as written. Do not include job titles, products, places, dates or common words. Reply with JSON only: {"entities":[{"text":"...","type":"PERSON"},{"text":"...","type":"ORG"}]}' },
      { role: 'user', content: text }
    ];
  }
  const MODEL_SCHEMA = {
    type: 'object',
    properties: { entities: { type: 'array', items: { type: 'object', properties: { text: { type: 'string' }, type: { type: 'string', enum: ['PERSON', 'ORG'] } }, required: ['text', 'type'] } } },
    required: ['entities']
  };
  function parseEntities(raw) {
    let s = String(raw || '').replace(/<think>[\s\S]*?<\/think>/gi, '');
    const fence = s.match(/```(?:json)?\s*([\s\S]*?)```/i);
    if (fence) s = fence[1];
    const a = s.indexOf('{'), b = s.lastIndexOf('}');
    if (a === -1 || b <= a) return [];
    try {
      const obj = JSON.parse(s.slice(a, b + 1));
      return Array.isArray(obj.entities) ? obj.entities : [];
    } catch { return []; }
  }

  root.PasteGuard = { RULES, LABELS, parseTerms, detect, mask, unmask, emptyMapping, modelMessages, MODEL_SCHEMA, parseEntities, PH_RE };
})(typeof globalThis !== 'undefined' ? globalThis : this);
