// Finds people and organizations with name lists and the words around a name. The twin of python/name_finder.py.
import { FIRST, LAST, TOP_LAST, WORDY, COMMON, PLACE_BEFORE, PARTICLES, VERBISH, GENERIC_ORG } from './names.js';

const L = '\\p{L}', B = '(?<![\\p{L}\\p{N}_])', E = '(?![\\p{L}\\p{N}_])', EDGE0 = '(?<![\\p{L}\\p{N}])', EDGE1 = '(?![\\p{L}\\p{N}])';
const any = (s) => s.replace(/[a-z]/g, (c) => `[${c}${c.toUpperCase()}]`); // a label in any case, while the name after it needs its capital
const TOKEN = new RegExp(`${L}+(?:['\u2019-]${L}+)*`, 'gu');
const CAPS = `[A-Z\u00c0-\u00de]${L}*(?:['\u2019-]${L}+)*`, MORE = `(?:[ ](?:[A-Z]\\.[ ])?${CAPS}){0,2}`;
const TITLED = new RegExp(`${B}(?:Dr|Mr|Mrs|Ms|Mx|Miss|Prof|Professor|Judge|Rev|Sir|Officer|Nurse|Coach|Attorney)\\.?[ ](${CAPS}${MORE})`, 'gdu');
const GREETING = new RegExp(`^[ \\t>]*(?:${any('hi|hello|hey|dear|good morning|good afternoon|thanks|thank you')})[ ,]+(${CAPS}(?:[ ]${CAPS})?)[ ]*(?=[,!:.\\n]|$|-|\u2013)`, 'gdmu');
const SIGNOFF = new RegExp(`^[ \\t]*(?:${any('thanks|many thanks|thank you|regards|best regards|kind regards|warm regards|best|best wishes|cheers|sincerely|yours sincerely|respectfully')})[,.!]?[ \\t]*\\r?\\n+[ \\t]*(${CAPS}${MORE})[ \\t]*(?=\\r?\\n|$)`, 'gdmu');
const LABELLED = new RegExp(`^[ \\t*\\-]*(?:${any('from|to|cc|bcc|attendees|participants|present|in attendance|absent|apologies|name|full name|contact|contact person|owner|assigned to|assignee|prepared by|reported by|requested by|approved by|interviewer|candidate|patient|employee|manager|sponsor|author')})[ \\t]*:[ \\t]*(.+)$`, 'gdmu');
const ORG_END = '(?:Inc|LLC|L\\.L\\.C|Ltd|Limited|Corp|Corporation|GmbH|PLC|LLP|Pty|Group|Holdings|Partners|Associates|Bank|Hospital|Clinic|University|College|Foundation|Institute|Insurance|Industries|Technologies|Solutions|Consulting|Logistics|Pharmaceuticals|Laboratories|Enterprises|Ventures|Capital|Credit Union)';
const ORG = new RegExp(`${B}((?:(?!The${E})${CAPS}|[A-Z0-9]{2,})(?:[ ](?:&|and|of|${CAPS}|[A-Z0-9]{2,})){0,4}?,?[ ]${ORG_END}(?:[ ]${ORG_END})*)${E}\\.?`, 'gdu');
const ONE = new RegExp(`^[ ]*(?:and[ ])?(${CAPS}${MORE})[ ]*$`, 'du'), PAIR = new RegExp(`${EDGE0}(${CAPS})[ ](${CAPS})${EDGE1}`, 'gdu'), PHRASE = new RegExp(`(?<=[a-z,;:)][ ])(${CAPS}(?:[ ]${CAPS}){0,3})`, 'gdu');
const ORG_WORD = new RegExp(`^${ORG_END}$`, 'u'), ORG_OK = new Set('first united north south east west american new'.split(' '));

const cap = (w) => { const c = w[0] || ''; return c !== c.toLowerCase() && c === c.toUpperCase(); };
const upper = (w) => w !== w.toLowerCase() && w === w.toUpperCase();
const low = (w) => w.toLowerCase().replaceAll('\u2019', "'");
const bare = (w) => w.replace(/['\u2019]s$/, '');
const isFirst = (w) => FIRST.has(low(w));
const isLast = (w) => { const x = low(w); return LAST.has(x) || /^(?:o'|mc|mac)[a-z]{3,}$/.test(x) || (x.includes('-') && x.split('-').some((p) => LAST.has(p))); };
const verbish = (text, end) => { const m = /^[ \t]+(\p{L}+)/u.exec(text.slice(end, end + 20)); return !!m && VERBISH.has(m[1]); };
const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\\-]/g, (c) => (c === '-' ? '-' : '\\' + c));
const whole = (w) => new RegExp(EDGE0 + escapeRe(w) + EDGE1, 'gu');
const cover = (n, spans) => { const c = new Uint8Array(n); for (const [a, b] of spans) c.fill(1, a, b); return c; };

export function find(text, taken = []) {
  const covered = cover(text.length, taken), found = [];
  const free = (a, b) => { for (let i = a; i < b; i++) if (covered[i]) return false; return true; };
  const add = (a, value, type) => { const v = bare(value), b = a + v.length; if (v.length > 1 && free(a, b)) { covered.fill(1, a, b); found.push({ start: a, end: b, type, value: v }); } };

  for (const m of text.matchAll(ORG)) { const f = low(m[1].split(/\s+/)[0]); if (!COMMON.has(f) || ORG_OK.has(f)) add(m.indices[1][0], m[1], 'ORG'); }
  for (const m of text.matchAll(TITLED)) { const ws = m[1].split(/\s+/); while (ws.length > 1 && COMMON.has(low(ws.at(-1)))) ws.pop(); if (!COMMON.has(low(ws[0]))) add(m.indices[1][0], ws.join(' '), 'PERSON'); }
  for (const rx of [SIGNOFF, GREETING]) for (const m of text.matchAll(rx)) if (!m[1].split(/\s+/).some((w) => COMMON.has(low(w)))) add(m.indices[1][0], m[1], 'PERSON');
  for (const l of text.matchAll(LABELLED)) for (const part of l[1].matchAll(/[^,;&/()<>[\]|]+/g)) { // names after a label such as Attendees:
    const m = ONE.exec(part[0]); if (!m) continue;
    const ws = m[1].split(/\s+/);
    if (ws.some((w) => COMMON.has(low(w))) || (upper(m[1]) && ws.length === 1)) continue;
    if (ws.some((w) => isFirst(w) || isLast(w))) add(l.indices[1][0] + part.index + m.indices[1][0], m[1], 'PERSON');
  }

  const toks = [...text.matchAll(TOKEN)].map((m) => [m.index, m[0]]);
  for (let i = 0; i < toks.length;) {
    let [a, w] = toks[i]; const w0 = bare(w), prev = toks[i - 1], next = toks[i + 1];
    const afterPlace = prev && PLACE_BEFORE.has(low(prev[1])) && cap(prev[1]) && a - prev[0] - prev[1].length === 1;
    const pair = ['will', 'april', 'june', 'may'].includes(low(w0)) && next && cap(next[1]) && TOP_LAST.has(low(next[1]));
    if (!cap(w0) || !isFirst(w0) || (COMMON.has(low(w0)) && !pair) || w0.length < 3 || afterPlace) { i++; continue; }
    let j = i, end = a + w0.length, surname = null; // walk right over an initial, particles and a surname
    for (let k = i + 1; k < toks.length && k <= i + 4; k++) {
      const [b, x] = toks[k], [pb, px] = toks[k - 1], after = toks[k + 1], gap = text.slice(surname === null ? end : pb + px.length, b), initial = px.length === 1 && k - 1 > i;
      if (!(initial ? /^\.?[ \t]$/ : /^[ \t]$/).test(gap)) break;
      const x0 = bare(x);
      if (x.length === 1 && upper(x)) end = b + x.length;
      else if (PARTICLES.has(low(x)) && after && (cap(after[1]) || PARTICLES.has(low(after[1])))) end = b + x.length;
      else if (cap(x0) && !COMMON.has(low(x0)) && (isLast(x0) || isFirst(x0) || (!WORDY.has(low(w0)) && !upper(x0)))) {
        surname = x0; j = k; end = b + x0.length;
        if (x0 !== x || !after || !(isLast(after[1]) || isFirst(after[1])) || !cap(after[1]) || COMMON.has(low(after[1]))) break;
      } else break;
    }
    const shout = upper(w0) && w0.length > 1;
    if (surname && (!WORDY.has(low(w0)) || !WORDY.has(low(surname)) || TOP_LAST.has(low(surname))) && (!shout || upper(surname))) {
      if (prev) { const [b, x] = prev; // family name first, as in "Nguyen Van Minh"
        if (cap(x) && LAST.has(low(x)) && !WORDY.has(low(x)) && !COMMON.has(low(x)) && text.slice(b + x.length, a) === ' ' && free(b, a)) a = b; }
      add(a, text.slice(a, end), 'PERSON'); i = j + 1; continue;
    }
    if (!surname && !WORDY.has(low(w0)) && !shout) add(a, w0, 'PERSON');
    i++;
  }

  // a first name no list has, in front of a surname that is only ever a surname ("Kavita Raman")
  for (const m of text.matchAll(PAIR)) { const w1 = m[1], w2 = bare(m[2]), a = low(w1), b = low(w2);
    if (!COMMON.has(a) && !WORDY.has(a) && w1.length > 2 && !upper(w2) && LAST.has(b) && !WORDY.has(b) && !COMMON.has(b) && !PLACE_BEFORE.has(a)) add(m.indices[1][0], `${w1} ${w2}`, 'PERSON'); }
  // a name that is also a word ("Dev", "Mark") counts everywhere once something else shows it's a person
  for (const f of found.filter((x) => x.type === 'PERSON' && !x.value.includes(' ') && WORDY.has(low(x.value))))
    for (const m of text.matchAll(whole(f.value))) if (!verbish(text, m.index + m[0].length)) add(m.index, m[0], 'PERSON');

  const maybe = [], seen = new Set(found.map((f) => low(f.value))); // capitalized phrases mid-sentence that nothing covers
  for (const m of text.matchAll(PHRASE)) {
    const ws = bare(m[1]).split(/\s+/).filter(Boolean);
    while (ws.length && COMMON.has(low(ws[0]))) ws.shift();
    while (ws.length && COMMON.has(low(ws.at(-1)))) ws.pop();
    const v = ws.join(' '), a = v ? text.indexOf(v, m.index) : -1;
    if (!v || !free(a, a + v.length) || seen.has(low(v))) continue;
    if ((ws.length > 1 && !upper(v)) || (ws.length === 1 && FIRST.has(low(v)) && WORDY.has(low(v)))) { seen.add(low(v)); maybe.push(v); }
  }
  return { spans: found, maybe: maybe.slice(0, 12) };
}

// "Dana" after "Dana Whitfield", "Northwind" after "Northwind Health". A short form two people share keeps its own stand-in.
export function aliases(text, full, taken) {
  const parts = new Map();
  for (const [type, value] of full) {
    const ws = (value.match(TOKEN) || []).filter((w) => w.length > 2 && !PARTICLES.has(low(w)));
    if (ws.length < 2) continue;
    const good = ws.filter((w) => !GENERIC_ORG.has(low(w)) && !COMMON.has(low(w)) && w.length > 3 && cap(w) && !ORG_WORD.test(w));
    for (const [w, suffix] of type === 'PERSON' ? [[ws[0], 'FIRST'], [ws.at(-1), 'LAST']] : good.length ? [[good[0], 'SHORT']] : []) {
      if (!parts.has(w)) parts.set(w, new Map());
      parts.get(w).set(`${type}|${value.toLowerCase()}`, { type, of: value.toLowerCase(), suffix });
    }
  }
  const out = [], covered = cover(text.length, taken);
  for (const [w, owners] of parts) {
    if (owners.size > 1) continue;
    const [o] = owners.values();
    for (const m of text.matchAll(whole(w))) {
      const a = m.index, b = a + w.length;
      if ((WORDY.has(low(w)) && verbish(text, b)) || covered.subarray(a, b).some(Boolean)) continue;
      covered.fill(1, a, b); out.push({ start: a, end: b, type: o.type, value: m[0], of: o.of, suffix: o.suffix });
    }
  }
  return out;
}
