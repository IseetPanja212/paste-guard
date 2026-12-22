// Veil window. Inside the app it talks to Python through window.pywebview.api.
// In a plain browser it runs a small stand-in so the screens can be previewed and tested.
'use strict';
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const still = matchMedia('(prefers-reduced-motion:reduce)').matches;
const S = { lifted: false, clients: [], client: '', r: null, name: '', keep: [], pref: 'system', system: 'night', view: 'hide', keys: [], key: null };

// ---------- browser stand-in for the Python side
const mock = (() => {
  const T = `Kickoff call, Tuesday\n\nCall with Northwind Health about Project Falcon. Dana Whitfield (dana.w@northwindhealth.org, (201) 555-0148) wants the data migration signed off before go-live.\n\nInvoices go to 41 Harbor Street, Jersey City, for the Harborview Yards site. Northwind Health pays on 30-day terms.`;
  const items = [['CLIENT_1', 'Northwind Health', 'Names and your terms'], ['PROJECT_1', 'Project Falcon', 'Names and your terms'], ['PERSON_1', 'Dana Whitfield', 'Names and your terms'],
    ['EMAIL_1', 'dana.w@northwindhealth.org', 'Contact details'], ['PHONE_1', '(201) 555-0148', 'Contact details'], ['ADDRESS_1', '41 Harbor Street', 'Contact details']];
  let maybe = ['Harborview Yards'];
  function hide(keep) {
    const use = items.filter((i) => !keep.includes(i[1])); let safe = T; const marks = [];
    for (const [ph, v] of use) { let at = -1; while ((at = T.indexOf(v, at + 1)) >= 0) marks.push({ start: at, end: at + v.length, ph }); safe = safe.split(v).join(`[${ph}]`); }
    marks.sort((a, b) => a.start - b.start);
    return { maybe, name: 'kickoff-notes.docx', original: T, safe, marks, total: marks.length, items: use.map(([ph, value, group]) => ({ ph, value, group, label: group, count: marks.filter((m) => m.ph === ph).length })) };
  }
  let clients = [{ id: 'northwind-health', name: 'Northwind Health', count: 6 }], client = '';
  let keep = [], terms = 'Northwind Health = CLIENT\nProject Falcon = PROJECT\nDana Whitfield = PERSON';
  return {
    async get_state() { return { theme: 'system', system: 'night', clients, client, terms, keys: [{ path: 'kickoff-notes.key.json', file: 'kickoff-notes.docx', saved: '2026-12-21T19:40:00', count: 6 }], first: new URLSearchParams(location.search).has('first') }; },
    async toured() { return true; },
    async open_dialog() { keep = []; return hide(keep); }, async open_path() { keep = []; return hide(keep); }, async open_sample() { keep = []; return hide(keep); },
    async hide_text(t) { keep = []; return hide(keep); }, async keep_visible(v) { keep.push(v); return hide(keep); }, async hide_again(v) { keep = keep.filter((x) => x !== v); return hide(keep); },
    async copy_safe() { return { ok: false, text: hide(keep).safe }; }, async save_safe() { return { safe: 'Documents\\Veil\\kickoff-notes.safe.txt', key: 'Documents\\Veil\\kickoff-notes.key.json' }; },
    async save_terms(t) { terms = t; return { count: t.split('\n').filter(Boolean).length }; },
    async restore(text) { const map = Object.fromEntries(items.map(([p, v]) => [p, v])); let out = '', marks = [], pos = 0; text.replace(/\[([A-Z][A-Z0-9_]*?_\d+)\]/g, (m, ph, i) => { out += text.slice(pos, i); if (map[ph]) { marks.push({ start: out.length, end: out.length + map[ph].length, ph }); out += map[ph]; } else out += m; pos = i + m.length; }); out += text.slice(pos); return { text: out, marks, count: marks.length, missing: [] }; },
    async edit_text(t) { const r = hide(keep); return { ...r, original: t, safe: t === T ? r.safe : t.replace(/Dana Whitfield/g, '[PERSON_1]'), marks: t === T ? r.marks : [] }; },
    async clients() { return { clients, client }; },
    async open_dropped(n) { return { ...hide(keep), name: n }; }, async key_dropped() { return { error: 'Preview only' }; },
    async hide_also(v) { maybe = maybe.filter((x) => x !== v); return { ...hide(keep), terms }; },
    async add_client(n) { clients.push({ id: n.toLowerCase(), name: n, count: 0 }); client = n.toLowerCase(); return { clients, client, result: null }; },
    async set_client(c) { client = c; return { clients, client, result: null }; },
    async open_ai(site, q) { return { filled: !!q }; },
    async clipboard_check() { return { count: 0 }; },
    async restore_clipboard() { return { error: 'The clipboard has no stand-ins like [PERSON_1] in it. Copy the AI\'s reply first.' }; },
    async open_key() { return null; }, async copy_text(t) { return false; }, async set_theme() { return true; }, async reveal() { return true; },
  };
})();
// Inside the app (WebView2) this waits for Python. The stand-in is only for looking at the page in an ordinary browser.
const inApp = !!(window.chrome && window.chrome.webview);
const bridge = () => !!(window.pywebview && window.pywebview.api && window.pywebview.api.get_state);
const api = () => (inApp || bridge() ? window.pywebview.api : mock);

function toast(msg, action) {
  const t = $('toast'); t.innerHTML = esc(msg) + (action ? ` <a id="ta">${esc(action.label)}</a>` : '');
  if (action) $('ta').onclick = action.run;
  t.classList.add('show'); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove('show'), action ? 6000 : 3500);
}
async function copy(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { return api().copy_text(text); }
}

// ---------- theme and views
function applyTheme() { document.body.className = S.pref === 'system' ? S.system : S.pref; document.querySelectorAll('.themes button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.t === S.pref))); }
document.querySelectorAll('.themes button').forEach((b) => (b.onclick = () => { S.pref = b.dataset.t; applyTheme(); api().set_theme(S.pref); }));
function go(v) {
  S.view = v; document.querySelector('.app').className = 'app v-' + v;
  document.querySelectorAll('[data-view]').forEach((el) => (el.hidden = el.dataset.view !== v));
  document.querySelectorAll('.side a[data-v]').forEach((a) => a.classList.toggle('on', a.dataset.v === v));
  if (v === 'restore') renderKeys();
}
document.querySelectorAll('.side a[data-v]').forEach((a) => (a.onclick = () => go(a.dataset.v)));

// ---------- hiding
function showEmpty() {
  if (S.lifted) { S.lifted = false; $('odoc').classList.remove('lifted'); $('lift').setAttribute('aria-pressed', 'false'); $('lift').textContent = 'Lift the frost to edit'; }
  $('lift').hidden = true; $('oedit').hidden = true; $('to-chatgpt').disabled = $('to-claude').disabled = true;
  S.r = null; renderKeys(); $('drop').hidden = false; $('pastebox').hidden = true; $('otx').hidden = $('frost').hidden = $('lens').hidden = true;
  $('another').hidden = true; $('paste-go').hidden = $('paste-cancel').hidden = true; $('o-note').textContent = ''; $('o-hint').textContent = 'Stays on this computer';
  $('stx').innerHTML = '<p class="muted-p">The safe copy shows up here.</p>'; $('copy').disabled = $('save').disabled = true;
  $('l-title').textContent = 'Nothing hidden yet'; $('l-sub').textContent = 'Open a file to see what Veil finds.'; $('items').innerHTML = ''; $('maybe').hidden = true;
}
async function run(p, sweep = true) {
  try {
    const r = await p; if (!r) return;
    if (r.error) { toast(r.error); return; }
    show(r, sweep);
  } catch (e) { toast(`Something went wrong: ${e.message || e}`); }
}
function show(r, sweep) {
  S.r = r; S.name = r.name; renderKeys();
  $('drop').hidden = true; $('pastebox').hidden = true; $('paste-go').hidden = $('paste-cancel').hidden = true;
  $('another').hidden = false; $('lift').hidden = false; $('o-note').textContent = r.name;
  if (!S.lifted) { $('otx').hidden = $('frost').hidden = $('lens').hidden = false; $('oedit').hidden = true; $('o-hint').textContent = 'Frosted. Hover to peek.'; }
  // original, with each hidden detail marked
  let h = '', at = 0;
  for (const m of r.marks) { h += esc(r.original.slice(at, m.start)) + `<mark data-k="${esc(m.ph)}">${esc(r.original.slice(m.start, m.end))}</mark>`; at = m.end; }
  $('otx').innerHTML = h + esc(r.original.slice(at));
  // safe copy, with stand-ins as chips
  $('stx').innerHTML = esc(r.safe).replace(/\[([A-Z][A-Z0-9_]*?_\d+(?:_(?:FIRST|LAST|SHORT))?)\]/g, (_, ph) => `<span class="chip" tabindex="0" data-k="${ph}">${ph}</span>`);
  $('copy').disabled = $('save').disabled = $('to-chatgpt').disabled = $('to-claude').disabled = false;
  const n = r.items.length;
  $('l-title').textContent = r.total ? `${r.total} detail${r.total === 1 ? '' : 's'} hidden` : 'Nothing to hide';
  $('l-sub').textContent = r.total ? `${n} stand-in${n === 1 ? '' : 's'}. Hover one to see where it was.` : 'Veil found no names, contact details, numbers or keys. Read it through, and add anything it should catch under Always hide.';
  const groups = [...new Set(r.items.map((i) => i.group))];
  $('items').innerHTML = groups.map((g) => { const list = r.items.filter((i) => i.group === g);
    return `<div class="g"><span>${esc(g)}</span><span>${list.length}</span></div>` + list.map((i) => `<div class="it" tabindex="0" data-k="${esc(i.ph)}"><span class="chip">${esc(i.ph)}</span><span class="r">${esc(i.value)}</span><span class="c">${i.count}×</span><button class="keep" data-v="${esc(i.value)}" title="Leave this one visible">Show</button></div>`).join(''); }).join('') +
    (S.keep.length ? `<div class="kept">Left visible: ${S.keep.map((v) => `<button data-v="${esc(v)}" title="Hide it again">${esc(v)} ✕</button>`).join('')}</div>` : '');
  const mb = r.maybe || [];
  $('maybe').hidden = !mb.length;
  $('maybe').innerHTML = mb.length ? `<h3>Still visible. Private?</h3><p>Veil wasn't sure about ${mb.length === 1 ? 'this' : 'these'}.</p>${mb.map((v) => `<div class="mb"><span>${esc(v)}</span><button class="btn sm" data-v="${esc(v)}">Hide</button><button class="link" data-v="${esc(v)}" data-always="1" title="Hide it in every file from now on">Always</button></div>`).join('')}` : '';
  $('maybe').querySelectorAll('button').forEach((b) => (b.onclick = () => run(api().hide_also(b.dataset.v, !!b.dataset.always).then((x) => { if (x && x.terms !== undefined) { $('terms').value = x.terms; $('n-terms').textContent = x.terms.split('\n').filter((l) => l.trim() && !l.trim().startsWith('#')).length || ''; } return x; }), false)));
  $('items').querySelectorAll('.keep').forEach((b) => (b.onclick = (e) => { e.stopPropagation(); S.keep.push(b.dataset.v); run(api().keep_visible(b.dataset.v), false); }));
  $('items').querySelectorAll('.kept button').forEach((b) => (b.onclick = () => { S.keep = S.keep.filter((v) => v !== b.dataset.v); run(api().hide_again(b.dataset.v), false); }));
  wire();
  if (S.lifted) return;
  const fr = $('frost'); fr.classList.remove('sweep'); if (sweep && !still) { void fr.offsetWidth; fr.classList.add('sweep'); }
  put(0.62, 0.3, true);
}

// lifting the frost to edit the original; the safe copy follows as you type
function lift(on) {
  if (!S.r) return;
  S.lifted = on; $('lift').setAttribute('aria-pressed', String(on));
  $('lift').textContent = on ? 'Frost it again' : 'Lift the frost to edit';
  $('odoc').classList.toggle('lifted', on);
  if (on) {
    $('oedit').value = S.r.original; $('oedit').hidden = false; $('otx').hidden = $('frost').hidden = $('lens').hidden = true;
    $('o-hint').textContent = 'Editing. The safe copy follows.'; $('oedit').focus();
  } else { show(S.r, false); }
}
$('lift').onclick = () => lift(!S.lifted);
$('otx').addEventListener('dblclick', () => lift(true));
$('oedit').addEventListener('input', () => { clearTimeout(lift.t); lift.t = setTimeout(() => run(api().edit_text($('oedit').value), false), 350); });

// lens
const doc = $('odoc');
function put(x, y, rel) { const r = doc.getBoundingClientRect(); doc.style.setProperty('--x', (rel ? x * r.width : x) + 'px'); doc.style.setProperty('--y', (rel ? y * r.height : y) + 'px'); }
doc.addEventListener('pointermove', (e) => { if (!S.r) return; const r = doc.getBoundingClientRect(); put(e.clientX - r.left, e.clientY - r.top); });
function focus(k) {
  document.querySelectorAll('.lit').forEach((n) => n.classList.remove('lit'));
  if (!k) return;
  document.querySelectorAll(`[data-k="${CSS.escape(k)}"]`).forEach((n) => n.classList.add('lit'));
  const m = $('otx').querySelector(`mark[data-k="${CSS.escape(k)}"]`);
  if (m) { const tx = $('otx'), tr = tx.getBoundingClientRect(), b0 = m.getBoundingClientRect();
    if (b0.top < tr.top || b0.bottom > tr.bottom) tx.scrollTop += b0.top - tr.top - tr.height / 2;
    const r = doc.getBoundingClientRect(), b = m.getBoundingClientRect(); put(b.left - r.left + b.width / 2, b.top - r.top + b.height / 2); }
}
function wire() {
  document.querySelectorAll('#stx .chip, #items .it').forEach((n) => { n.onpointerenter = n.onfocus = () => focus(n.dataset.k); n.onpointerleave = n.onblur = () => focus(null); });
}
$('otx').addEventListener('scroll', () => {});

// opening
$('open').onclick = () => { S.keep = []; run(api().open_dialog()); };
$('sample').onclick = () => { S.keep = []; run(api().open_sample()); };
$('another').onclick = showEmpty;
$('paste').onclick = () => { $('drop').hidden = true; $('pastebox').hidden = false; $('paste-go').hidden = $('paste-cancel').hidden = false; $('pastebox').focus(); };
$('paste-cancel').onclick = showEmpty;
$('paste-go').onclick = () => { const t = $('pastebox').value; if (!t.trim()) return; S.keep = []; run(api().hide_text(t)); };
const drop = $('drop');
drop.addEventListener('click', (e) => { if (!e.target.closest('button')) $('open').click(); });
drop.addEventListener('keydown', (e) => { if (e.key === 'Enter') $('open').click(); });
document.body.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
document.body.addEventListener('dragleave', () => drop.classList.remove('over'));
document.body.addEventListener('drop', (e) => {
  e.preventDefault(); drop.classList.remove('over');
  const f = [...e.dataTransfer.files][0];
  if (!f) { const t = e.dataTransfer.getData('text/plain'); if (t.trim()) { go('hide'); if (S.lifted) lift(false); S.keep = []; run(api().hide_text(t)); } return; }
  if (f.size > 25e6) { toast(`${f.name} is over 25 MB. Split it up first.`); return; }
  // the page gets the file's contents but not where it lives, so the contents are what goes to Python
  const rd = new FileReader();
  rd.onerror = () => toast(`Couldn't read ${f.name}.`);
  rd.onload = () => {
    const b64 = rd.result.slice(rd.result.indexOf(',') + 1);
    if (/\.key\.json$|\.map\.json$/i.test(f.name)) { go('restore'); useKeyFile(null, api().key_dropped(f.name, b64)); return; }
    go('hide'); if (S.lifted) lift(false); S.keep = []; run(api().open_dropped(f.name, b64));
  };
  rd.readAsDataURL(f);
});
async function openAi(site, name) {
  const q = $('ask').value.trim(), r = await api().open_ai(site, q);
  if (r.error) { toast(r.error); return; }
  toast(r.filled ? `Opened ${name} with your question and the safe text. Check it, then send.` : `Safe text copied. In ${name}, press Ctrl+V to paste it${q ? '' : ', then ask your question'}.`);
}
$('to-chatgpt').onclick = () => openAi('chatgpt', 'ChatGPT');
$('to-claude').onclick = () => openAi('claude', 'Claude');
$('copy').onclick = async () => { const r = await api().copy_safe(); const ok = r.ok || await copy(r.text); toast(ok ? 'Safe text copied. Paste it into your AI.' : 'Couldn\'t reach the clipboard. Use Save safe copy instead.'); };
$('save').onclick = async () => { const r = await api().save_safe(); if (r.error) toast(r.error); else { toast(`Saved the safe copy in Documents\\Veil. Its key stays in a private folder on this PC`, { label: 'Show in folder', run: () => api().reveal(r.safe) }); loadKeys(); } };

// ---------- putting details back
function keyOptions() {
  const o = [];
  if (S.r) o.push(['session', `This file: ${S.r.name}`]);
  for (const c of S.clients) o.push([`client:${c.id}`, `Client: ${c.name}`]);
  for (const k of S.keys) o.push([k.path, `${k.file}${k.saved ? `, ${k.saved.slice(0, 10)}` : ''}`]);
  return o;
}
function renderKeys() {
  const o = keyOptions(), cur = $('keysel').value;
  $('keysel').innerHTML = o.length ? o.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join('') : '<option value="">No keys saved yet</option>';
  if (o.some(([v]) => v === cur)) $('keysel').value = cur;
  $('keys').innerHTML = S.keys.slice(0, 6).map((k, i) => `<a data-i="${i}" title="${esc(k.path)}"><svg class="ic" viewBox="0 0 24 24"><circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3"/></svg><span class="t">${esc(k.file)}</span><span class="n">${k.count}</span></a>`).join('') || '<p class="muted-p" style="padding:4px 10px;font-size:12.5px">Keys you save show up here</p>';
  $('keys').querySelectorAll('a').forEach((a) => (a.onclick = () => { go('restore'); $('keysel').value = S.keys[+a.dataset.i].path; check(); }));
  check();
}
function renderClients() {
  $('clients').innerHTML = [{ id: '', name: 'No client' }, ...S.clients].map((c) => `<a data-c="${esc(c.id)}" class="${c.id === S.client ? 'on' : ''}" title="${c.id ? 'Same stand-ins for this client in every file and chat' : 'Stand-ins start from 1 in each file'}"><span class="dot"></span><span class="t">${esc(c.name)}</span>${c.count ? `<span class="n">${c.count}</span>` : ''}</a>`).join('');
  $('clients').querySelectorAll('a').forEach((a) => (a.onclick = async () => applyClient(await api().set_client(a.dataset.c))));
}
function applyClient(r) {
  if (r.error) { toast(r.error); return; }
  S.clients = r.clients; S.client = r.client; renderClients(); renderKeys();
  if (r.result) show(r.result, false);
  const c = S.clients.find((x) => x.id === S.client);
  toast(c ? `Using ${c.name}'s key. Details seen before keep the same stand-ins.` : 'No client. Stand-ins start from 1 in each file.');
}
$('add-client').onclick = () => { $('client-form').hidden = false; $('add-client').hidden = true; $('client-name').focus(); };
$('client-form').onsubmit = async (e) => { e.preventDefault(); const n = $('client-name').value.trim(); if (!n) return; $('client-name').value = ''; $('client-form').hidden = true; $('add-client').hidden = false; applyClient(await api().add_client(n)); };
$('client-name').onkeydown = (e) => { if (e.key === 'Escape') { $('client-form').hidden = true; $('add-client').hidden = false; } };
async function loadKeys() { const st = await api().get_state(); S.keys = st.keys || []; renderKeys(); }
function check() { $('putback').disabled = !($('reply').value.trim() && $('keysel').value); }
$('reply').addEventListener('input', check);
async function useKeyFile(path, given) { const r = await (given || api().open_key(path || null)); if (!r) return; if (r.error) { toast(r.error); return; } S.keys = r.keys; renderKeys(); $('keysel').value = r.keys[0].path; check(); toast(`Using the key for ${r.keys[0].file}`); }
$('keyfile').onclick = () => useKeyFile(null);
function showBack(r) {
  let h = '', at = 0; for (const m of r.marks) { h += esc(r.text.slice(at, m.start)) + `<span class="back" title="${esc(m.ph)}">${esc(r.text.slice(m.start, m.end))}</span>`; at = m.end; }
  $('rtx').innerHTML = h + esc(r.text.slice(at)); S.restored = r.text; $('rcopy').disabled = false;
  $('r-hint').textContent = `${r.count} detail${r.count === 1 ? '' : 's'} put back` + (r.missing.length ? `. ${r.missing.length} stand-in${r.missing.length === 1 ? ' isn\'t' : 's aren\'t'} in this key: ${r.missing.join(', ')}` : '');
}
$('putback').onclick = async () => {
  const k = $('keysel').value; if (!k) return;
  const r = await api().restore($('reply').value, k); if (r.error) { toast(r.error); return; }
  showBack(r);
};
async function fromClipboard() {
  $('backbar').hidden = true;
  const r = await api().restore_clipboard(); if (r.error) { toast(r.error); return; }
  go('restore'); $('reply').value = r.reply; if (S.r) $('keysel').value = 'session'; check(); showBack(r);
}
$('fromclip').onclick = fromClipboard;
$('back-go').onclick = fromClipboard;
$('back-x').onclick = () => { $('backbar').hidden = true; };
addEventListener('focus', async () => {
  if (!window.pywebview || !S.r) return;
  const r = await api().clipboard_check();
  if (r.count) { $('back-t').textContent = `The reply you copied has ${r.count} stand-in${r.count === 1 ? '' : 's'} from this file.`; $('backbar').hidden = false; }
});
$('rcopy').onclick = async () => toast((await copy(S.restored)) ? 'Copied.' : 'Couldn\'t reach the clipboard.');

// ---------- always hide
$('tsave').onclick = async () => { const r = await api().save_terms($('terms').value); $('n-terms').textContent = r.count || ''; toast(`Saved. Veil will always hide ${r.count} name${r.count === 1 ? '' : 's'}.`); };

// ---------- start
async function start() {
  if (start.done) return; start.done = true;
  const st = await api().get_state();
  S.pref = st.theme || 'system'; S.system = st.system === 'light' ? 'day' : 'night'; applyTheme();
  $('terms').value = st.terms || ''; $('n-terms').textContent = (st.terms || '').split('\n').filter((l) => l.trim() && !l.trim().startsWith('#')).length || '';
  S.keys = st.keys || []; S.clients = st.clients || []; S.client = st.client || ''; renderClients(); renderKeys(); go('hide'); showEmpty();
  if (st.first) { Intro.play(() => Tour.welcome()); api().toured(); }
  if (st.start) run(Promise.resolve(st.start));
  else if (new URLSearchParams(location.search).has('sample')) $('sample').click();
}
// Start once Python's side is really there, however long that takes, and try again if the first call fails
(function boot() {
  if (typeof Tour === 'undefined' || (inApp && !bridge())) { setTimeout(boot, 50); return; }
  start().then(() => { window.appReady = true; window.appReadyAt = Date.now(); }).catch((e) => { console.error(e); start.done = false; setTimeout(boot, 500); });
})();
