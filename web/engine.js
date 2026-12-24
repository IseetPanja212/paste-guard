// The same answers the Windows app gets from Python, worked out in the browser. Mirrors desktop/core.py.
// Uses the extension's detector for patterns, so all three find the same things. tests/engine.test.js holds them together.
import '../extension/lib/detect.js';
import { find, aliases } from './names-find.js';
const PG = globalThis.PasteGuard;
const norm = (s) => s.trim().replace(/\s+/g, ' ').toLowerCase();
export const SAMPLE_TERMS = 'Northwind Health = CLIENT\nProject Falcon = PROJECT\nDana Whitfield = PERSON';
export const SAMPLE_TEXT = `Kickoff call, Tuesday

Call with Northwind Health about Project Falcon. Dana Whitfield (dana.w@northwindhealth.org, (201) 555-0148) wants the data migration signed off before go-live.

Invoices go to 41 Harbor Street, Jersey City. Finance needs the purchase order number before the first payment. Northwind Health pays on 30-day terms.

Sandbox key for the test import: sk-test-4f1c9e2b7a6d5c4b3a2f1e0d3f9a. Rotate it after the demo.

Next step: Dana Whitfield shares the Project Falcon data dictionary by Friday.`;
export const emptyMapping = PG.emptyMapping, countTerms = (t) => PG.parseTerms(t).length;
const OURS = new Set(Object.keys(PG.LABELS).filter((k) => !['PERSON', 'ORG', 'TERM'].includes(k)));
const GROUPS = { SECRET: 'Secrets', EMAIL: 'Contact details', PHONE: 'Contact details', ADDRESS: 'Contact details', SSN: 'Numbers', CARD: 'Numbers', IP: 'Numbers', ID: 'Numbers', IBAN: 'Numbers', DOB: 'Numbers' };
const ORDER = ['Names and your terms', 'Numbers', 'Contact details', 'Secrets'];

function hideNames(text, spans, ignore, mapping) {
  const skip = new Set(ignore.map(norm)), ok = (s) => !skip.has(norm(s.value)), r = find(text, spans.map((s) => [s.start, s.end])), fresh = r.spans.filter(ok);
  const all = [...spans, ...fresh], full = all.filter((s) => !OURS.has(s.type)).map((s) => [s.type, s.value]);
  for (const [key, ph] of Object.entries(mapping ? mapping.byValue : {})) { const at = key.indexOf('|'), t = key.slice(0, at); if (!OURS.has(t)) full.push([t, mapping.byPlaceholder[ph] ?? key.slice(at + 1)]); }
  // a lone "Dana" taken as its own person becomes a short form when the full name is known
  const lone = fresh.filter((s) => s.type === 'PERSON' && !s.value.includes(' ')), others = all.filter((s) => !lone.includes(s));
  const unique = [...new Map(full.filter(([, v]) => v.includes(' ')).map((f) => [f.join('|'), f])).values()];
  const short = aliases(text, unique, others.map((s) => [s.start, s.end])).filter(ok), at = new Set(short.map((s) => `${s.start}-${s.end}`));
  return [[...others, ...short, ...lone.filter((s) => !at.has(`${s.start}-${s.end}`))].sort((a, b) => a.start - b.start), r.maybe.filter((m) => !skip.has(norm(m)))];
}
function standIn(mapping, type, value, text) {
  const key = `${type}|${norm(value)}`; if (mapping.byValue[key]) return mapping.byValue[key];
  let n = (mapping.counters[type] || 0) + 1; while (text.includes(`[${type}_${n}]`)) n++; // the text already has this stand-in
  mapping.counters[type] = n; const ph = `[${type}_${n}]`; mapping.byValue[key] = ph; mapping.byPlaceholder[ph] = value; return ph;
}
export function hide(text, terms, keep = [], given = null) {
  const [spans, maybe] = hideNames(text, PG.detect(text, { terms: PG.parseTerms(terms), ignore: keep }), keep, given), mapping = given ? structuredClone(given) : emptyMapping();
  for (const s of spans) if (s.of) { const base = mapping.byValue[`${s.type}|${norm(s.of)}`] || standIn(mapping, s.type, s.of, text); s.ph = `${base.slice(0, -1)}_${s.suffix}]`; mapping.byPlaceholder[s.ph] ??= s.value; }
  let safe = '', pos = 0; const items = new Map();
  for (const s of spans) {
    if (!s.of) s.ph = standIn(mapping, s.type, s.value, text);
    safe += text.slice(pos, s.start) + s.ph; pos = s.end;
    if (!items.has(s.ph)) items.set(s.ph, { ph: s.ph.slice(1, -1), value: s.value, type: s.type, label: PG.LABELS[s.type] || 'Your term', group: GROUPS[s.type] || ORDER[0], count: 0 });
    items.get(s.ph).count++;
  }
  return { original: text, safe: safe + text.slice(pos), marks: spans.map((s) => ({ start: s.start, end: s.end, ph: s.ph.slice(1, -1) })), items: [...items.values()].sort((a, b) => ORDER.indexOf(a.group) - ORDER.indexOf(b.group)), mapping, maybe, total: spans.length };
}

// How AIs hand stand-ins back: [PERSON_1], [Person 1], \[PERSON\_1\], **PERSON_1**
const LOOSE = /\\?\[\s*([A-Za-z][A-Za-z0-9_\\]*?)\\?[_ ](\d+)(?:\\?[_ ](first|last|short))?\s*\\?\]|(?<![\p{L}\p{N}_[/@.-])([A-Z][A-Z0-9_\\]*?)\\?_(\d+)(?:\\?_(first|last|short))?(?![\p{L}\p{N}_\]@])/giu;
function lookup(m, known) {
  const [type, n, part] = m[1] ? [m[1], m[2], m[3]] : [m[4], m[5], m[6]], base = `${type.replaceAll('\\', '').toUpperCase()}_${n}`, ph = `[${base}${part ? '_' + part.toUpperCase() : ''}]`;
  if (ph in known) return [ph, known[ph]];
  const full = known[`[${base}]`];
  if (part && full) { const ws = full.split(/\s+/); return [ph, part.toUpperCase() === 'LAST' ? ws.at(-1) : ws[0]]; }
  return [ph, null];
}
export function restore(text, mapping) {
  let out = '', pos = 0; const marks = [], missing = new Set();
  for (const m of text.matchAll(LOOSE)) {
    const [ph, val] = lookup(m, mapping.byPlaceholder); out += text.slice(pos, m.index);
    if (val === null) { if (m[1] && m[1] === m[1].toUpperCase()) missing.add(ph); out += m[0]; } else { marks.push({ start: out.length, end: out.length + val.length, ph: ph.slice(1, -1) }); out += val; }
    pos = m.index + m[0].length;
  }
  return { text: out + text.slice(pos), marks, count: marks.length, missing: [...missing].sort() };
}
export function standIns(text, mapping) {
  if (!mapping) return [...new Set([...text.matchAll(PG.PH_RE)].map((m) => `[${m[1]}_${m[2]}${m[3] ? '_' + m[3] : ''}]`))].sort();
  return [...new Set([...text.matchAll(LOOSE)].map((m) => lookup(m, mapping.byPlaceholder)).filter(([, v]) => v !== null).map(([p]) => p))].sort();
}
export function checkKey(data) { // a key file may come from someone else
  const m = data && typeof data === 'object' ? data.mapping || data : null, k = m && m.byPlaceholder;
  if (!k || typeof k !== 'object' || Array.isArray(k) || !Object.values(k).every((v) => typeof v === 'string')) throw new Error("That isn't a Veil key file.");
  return { mapping: { byValue: m.byValue || {}, byPlaceholder: k, counters: m.counters || {} }, file: String(data.file || ''), saved: String(data.saved || '') };
}
export function learn(into, from) { // new stand-ins join a client's key. Existing ones never change
  for (const part of ['byValue', 'byPlaceholder']) for (const [k, v] of Object.entries(from[part])) into[part][k] ??= v;
  for (const [k, v] of Object.entries(from.counters)) into.counters[k] = Math.max(into.counters[k] || 0, v);
}

// ---------- reading files
const TEXT = ['.txt', '.md', '.csv', '.json', '.log', '.tsv', '.eml', '.html', '.xml', ''], MOST = 150 * 1024 * 1024;
export async function unzip(bytes, want) { // the parts of a Word or Excel file that hold text
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.length), dec = new TextDecoder(), out = new Map(); let e = bytes.length - 22, total = 0;
  while (e >= 0 && v.getUint32(e, true) !== 0x06054b50) e--;
  if (e < 0) throw new Error('not a zip');
  for (let n = v.getUint16(e + 10, true), p = v.getUint32(e + 16, true); n-- > 0;) {
    if (v.getUint32(p, true) !== 0x02014b50) throw new Error('damaged');
    const how = v.getUint16(p + 10, true), size = v.getUint32(p + 20, true), nl = v.getUint16(p + 28, true), name = dec.decode(bytes.subarray(p + 46, p + 46 + nl)), at = v.getUint32(p + 42, true);
    p += 46 + nl + v.getUint16(p + 30, true) + v.getUint16(p + 32, true);
    if (!want(name)) continue;
    const from = at + 30 + v.getUint16(at + 26, true) + v.getUint16(at + 28, true), raw = bytes.subarray(from, from + size);
    if (how === 0) { out.set(name, dec.decode(raw)); continue; }
    if (how !== 8) throw new Error('unknown packing');
    const r = new Blob([raw]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader(), bits = [], d = new TextDecoder();
    for (let x; !(x = await r.read()).done;) { total += x.value.length; if (total > MOST) { r.cancel(); throw Object.assign(new Error("That file is too big once it's unpacked. Split it, or paste the part you need."), { big: true }); } bits.push(d.decode(x.value, { stream: true })); }
    out.set(name, bits.join('') + d.decode());
  }
  for (const x of out.values()) if (/<!DOCTYPE/i.test(x)) throw new Error('unexpected DOCTYPE');
  return out;
}
const xml = (s) => { const d = new DOMParser().parseFromString(s, 'application/xml'); if (d.querySelector('parsererror')) throw new Error('damaged'); return d; };
const tags = (el, name) => [...el.getElementsByTagNameNS('*', name)];
function wordText(part) {
  return tags(xml(part), 'p').map((p) => tags(p, '*').map((t) => t.localName === 't' ? t.textContent : t.localName === 'tab' && ![...t.attributes].some((a) => a.localName === 'val') ? '\t' : t.localName === 'br' || t.localName === 'cr' ? '\n' : '').join(''));
}
async function docx(bytes) { // headers, footers, footnotes and comments too, so nothing private hides there
  const parts = await unzip(bytes, (n) => /^word\/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml$/.test(n)), main = 'word/document.xml';
  if (!parts.has(main)) throw new Error('no document');
  const names = [...parts.keys()], order = [...names.filter((n) => n.startsWith('word/header')), main, ...names.filter((n) => n !== main && !n.startsWith('word/header'))];
  return order.map((n) => [n, wordText(parts.get(n))]).filter(([n, ps]) => n === main || ps.some((x) => x.trim())).map(([n, ps]) => (n === main ? ps : ps.filter((x) => x.trim())).join('\n')).join('\n\n');
}
async function xlsx(bytes) {
  const p = await unzip(bytes, (n) => /^xl\/(sharedStrings|workbook|worksheets\/sheet\d+)\.xml$/.test(n)), all = (el) => tags(el, 't').map((t) => t.textContent).join('');
  const shared = p.has('xl/sharedStrings.xml') ? tags(xml(p.get('xl/sharedStrings.xml')), 'si').map(all) : [], titles = tags(xml(p.get('xl/workbook.xml')), 'sheet').map((s) => s.getAttribute('name'));
  const sheets = [...p.keys()].filter((n) => n.includes('worksheets/')).sort((a, b) => a.match(/\d+/)[0] - b.match(/\d+/)[0]);
  return sheets.map((n, i) => (titles[i] ? titles[i] + '\n' : '') + tags(xml(p.get(n)), 'row').map((r) => tags(r, 'c').map((c) => { const v = tags(c, 'v')[0]; return c.getAttribute('t') === 's' && v ? shared[+v.textContent] : c.getAttribute('t') === 'inlineStr' ? all(c) : v ? v.textContent : ''; }).join('\t').trimEnd()).join('\n')).join('\n\n');
}
export const extOf = (name) => { const m = /\.[^.]+$/.exec(name); return m ? m[0].toLowerCase() : ''; };
export function plainText(b) {
  if ((b[0] === 0xff && b[1] === 0xfe) || (b[0] === 0xfe && b[1] === 0xff)) return new TextDecoder(b[0] === 0xff ? 'utf-16le' : 'utf-16be').decode(b);
  try { return new TextDecoder('utf-8', { fatal: true }).decode(b); } catch { return new TextDecoder('windows-1252').decode(b); }
}
export async function read(name, bytes) {
  const ext = extOf(name);
  try { if (ext === '.docx') return await docx(bytes); if (ext === '.xlsx') return await xlsx(bytes); } catch (e) { if (e.big) throw e; throw new Error(`${name} looks damaged or password-protected, so Veil can't read it.`); }
  if (TEXT.includes(ext)) return plainText(bytes);
  throw new Error(`Veil reads text, Markdown, CSV, Word (.docx) and Excel (.xlsx) files, not ${ext} files.`);
}
export const isText = (ext) => TEXT.includes(ext) && ext !== '';
export function aiLink(site, text, prefill) {
  const base = { chatgpt: 'https://chatgpt.com/', claude: 'https://claude.ai/new' }[site], q = encodeURIComponent(text);
  return prefill && q.length <= 6000 ? [`${base}?q=${q}`, true] : [base, false];
}
