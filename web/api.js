// Stands in for the Windows side of Veil. Everything stays in this tab's memory and is gone when it closes.
import * as E from './engine.js';
import { reword, download, pick } from './inside.js';
reword([[/Saved the safe copy.*/, 'Saved the safe copy to your downloads. Its key stays in this tab until you close it']]);

let text = '', name = '', keep = [], extra = '', terms = '', client = '', copied = '', result = null, n = 0;
const clients = new Map(), keys = [];
const ofClient = () => (client ? clients.get(client).mapping : null);
const listed = () => [...clients].map(([id, c]) => ({ id, name: c.name, count: Object.keys(c.mapping.byPlaceholder).length })).sort((a, b) => (a.name.toLowerCase() < b.name.toLowerCase() ? -1 : 1));
const shown = () => keys.map((k) => ({ path: k.path, file: k.file, saved: k.saved, count: Object.keys(k.mapping.byPlaceholder).length }));
const now = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 19); };
const hide = () => { result = E.hide(text, `${terms}\n${extra}`, keep, ofClient()); const { mapping, ...r } = result; return { ...r, name, client }; };
const open = (t, f) => { text = t; name = f; keep = []; extra = ''; return hide(); };
const leaving = (t) => { copied = t; if (client && result) E.learn(clients.get(client).mapping, result.mapping); };
const bytes = async (f) => new Uint8Array(await f.arrayBuffer()), unb64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
async function file(f, b) { if (b.length > 25e6) return { error: `${f} is over 25 MB. Split it up first.` }; try { return open(await E.read(f, b), f); } catch (e) { return { error: e.message }; } }
function key(f, b) {
  let k; try { k = E.checkKey(JSON.parse(new TextDecoder().decode(b))); } catch { return { error: `${f} isn't a Veil key file.` }; }
  keys.unshift({ ...k, file: k.file || f, path: `key${++n}` }); return { keys: shown() };
}
function mapping(id) {
  if (id !== 'session') return id.startsWith('client:') ? clients.get(id.slice(7)).mapping : keys.find((k) => k.path === id).mapping;
  if (!result) throw new Error("There's no file open in this session.");
  const m = structuredClone(result.mapping), c = ofClient(); if (c) for (const [k, v] of Object.entries(c.byPlaceholder)) m.byPlaceholder[k] ??= v; return m;
}
const copy = async (t) => { try { await navigator.clipboard.writeText(t); return true; } catch { return false; } };

window.pywebview = { api: {
  async get_state() { return { theme: 'night', system: 'dark', terms, keys: shown(), clients: listed(), client, start: result ? null : await this.open_sample(), first: false }; },
  async toured() { return true; },
  async open_dialog() { const [f] = await pick('.txt,.md,.csv,.docx,.xlsx,.json,.log'); return f ? file(f.name, await bytes(f)) : null; },
  async open_dropped(f, b) { return file(f, unb64(b)); },
  async key_dropped(f, b) { return key(f, unb64(b)); },
  async open_key() { const [f] = await pick('.json'); return f ? key(f.name, await bytes(f)) : null; },
  async open_sample() { open(E.SAMPLE_TEXT, 'kickoff-notes (sample).txt'); extra = E.SAMPLE_TERMS; return hide(); },
  async hide_text(t) { return open(t, 'pasted text.txt'); },
  async edit_text(t) { text = t; return hide(); },
  async keep_visible(v) { keep.push(v); return hide(); },
  async hide_again(v) { keep = keep.filter((x) => x !== v); return hide(); },
  async hide_also(v, always) { const line = `${v.trim().replace(/\s+/g, ' ')} = NAME`; if (always) terms = `${terms.trimEnd()}\n${line}`.trim() + '\n'; else extra += `\n${line}`; return { ...hide(), terms }; },
  async save_terms(t) { terms = t; return { count: E.countTerms(t) }; },
  async clients() { return { clients: listed(), client }; },
  async add_client(c) {
    c = c.trim().slice(0, 80); if (!c) return { error: 'Give the client a name.' };
    const same = listed().find((x) => x.name.toLowerCase() === c.toLowerCase()), id = same ? same.id : `c${++n}`;
    if (!same) clients.set(id, { name: c, mapping: E.emptyMapping() }); return this.set_client(id);
  },
  async set_client(id) { client = id || ''; return { clients: listed(), client, result: text ? hide() : null }; },
  async open_ai(site, q) {
    if (!result) return { error: 'Open a file first.' };
    q = q.trim(); const t = q ? `${q}\n\n${result.safe}` : result.safe, [url, filled] = E.aiLink(site, t, !!q), copying = copy(t);
    window.open(url, '_blank', 'noopener'); leaving(t); await copying; return { filled };
  },
  async clipboard_check() { return { count: 0 }; }, // a web page shouldn't read the clipboard until someone asks it to
  async restore_clipboard() {
    let t; try { t = await navigator.clipboard.readText(); } catch { return { error: "Your browser didn't share the clipboard. Paste the reply into the box instead." }; }
    const m = result ? mapping('session') : { byPlaceholder: {} };
    if (!E.standIns(t, m).length && !E.standIns(t).length) return { error: "The clipboard has no stand-ins like [PERSON_1] in it. Copy the AI's reply first." };
    return { ...E.restore(t, m), reply: t };
  },
  async copy_safe() { const t = result ? result.safe : ''; leaving(t); return { ok: await copy(t), text: t }; },
  async copy_text(t) { return copy(t); },
  async save_safe() {
    if (!result) return { error: 'Open a file first.' };
    leaving(copied || result.safe); const ext = E.extOf(name), stem = name.slice(0, name.length - ext.length), out = `${stem}.safe${E.isText(ext) ? ext : '.txt'}`;
    download(out, new TextEncoder().encode(result.safe), 'text/plain'); keys.unshift({ path: `key${++n}`, file: name, saved: now(), mapping: structuredClone(result.mapping) }); return { safe: out, key: '' };
  },
  async restore(t, id) { try { return E.restore(t, mapping(id)); } catch (e) { return { error: `Couldn't read that key: ${e.message}` }; } },
  async set_theme() { return true; }, async reveal() { return true; },
} };
