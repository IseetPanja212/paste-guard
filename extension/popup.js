const PG = globalThis.PasteGuard;
const $ = id => document.getElementById(id);
const RULE_TYPES = ['EMAIL', 'PHONE', 'SECRET', 'SSN', 'CARD', 'IP', 'ADDRESS', 'DOB', 'IBAN', 'ID'];

let settings;
let savedTimer;

async function save(patch) {
  settings = { ...settings, ...patch };
  await chrome.storage.local.set({ settings });
  $('saved').textContent = 'Saved';
  clearTimeout(savedTimer);
  savedTimer = setTimeout(() => { $('saved').textContent = ''; }, 1200);
}

function renderMap(mapping) {
  const entries = Object.entries(mapping?.byPlaceholder || {});
  $('count').textContent = entries.length;
  $('map').replaceChildren(...(entries.length ? entries.map(([ph, v]) => {
    const row = document.createElement('div');
    const c = document.createElement('code'); c.textContent = ph;
    const s = document.createElement('span'); s.textContent = v; s.title = v;
    row.append(c, s);
    return row;
  }) : [Object.assign(document.createElement('p'), { className: 'empty', textContent: 'Nothing hidden yet.' })]));
  $('clear').disabled = !entries.length;
}

const APPS = [['LM Studio', 'http://localhost:1234/v1'], ['Ollama', 'http://localhost:11434/v1']];

async function connect() {
  $('model-msg').textContent = 'Looking for LM Studio and Ollama...';
  const tries = $('preset').value === 'auto' ? APPS : APPS.filter(a => a[1] === $('preset').value);
  let found = null, empty = null;
  for (const [name, url] of tries) {
    const res = await chrome.runtime.sendMessage({ type: 'list-models', url });
    if (res && !res.error) { if (res.models.length) { found = { name, url, models: res.models }; break; } empty = empty || name; }
  }
  const sel = $('model');
  if (!found) {
    sel.disabled = $('model-on').disabled = true;
    $('model-msg').textContent = empty
      ? `${empty} is running, but no chat model is loaded. Load one and click Connect again.`
      : "Couldn't find LM Studio or Ollama. In LM Studio, open the Developer tab and switch the server on. For Ollama, make sure it's running.";
    return;
  }
  sel.replaceChildren(...found.models.map(m => new Option(m, m)));
  sel.disabled = $('model-on').disabled = false;
  if (found.models.includes(settings.model.name)) sel.value = settings.model.name;
  $('model-msg').textContent = `Connected to ${found.name}. Tick "Use it" to start finding names.`;
  save({ model: { ...settings.model, url: found.url, name: sel.value } });
}

async function init() {
  ({ settings } = await chrome.storage.local.get('settings'));
  settings = settings || {};
  settings.model = settings.model || { on: false, url: 'http://localhost:1234/v1', name: '' };
  $('enabled').checked = settings.enabled !== false;
  document.querySelector(`input[name=mode][value=${settings.mode === 'auto' ? 'auto' : 'review'}]`).checked = true;
  $('reveal').checked = settings.reveal === true;
  $('terms').value = settings.terms || '';
  $('ignore').value = settings.ignore || '';
  $('preset').value = settings.model.url || 'auto';
  if (!$('preset').value) $('preset').value = 'auto';
  if (settings.model.name) { $('model').replaceChildren(new Option(settings.model.name)); $('model').disabled = false; $('model-on').disabled = false; }
  $('model-on').checked = !!settings.model.on;

  const active = new Set(Array.isArray(settings.rules) ? settings.rules : RULE_TYPES);
  $('rules').replaceChildren(...RULE_TYPES.map(t => {
    const l = document.createElement('label'); l.className = 'opt';
    const cb = Object.assign(document.createElement('input'), { type: 'checkbox', checked: active.has(t) });
    cb.addEventListener('change', () => save({ rules: [...document.querySelectorAll('#rules input')].map((c, i) => c.checked && RULE_TYPES[i]).filter(Boolean) }));
    l.append(cb, ' ' + PG.LABELS[t]);
    return l;
  }));

  $('enabled').addEventListener('change', e => save({ enabled: e.target.checked }));
  document.querySelectorAll('input[name=mode]').forEach(r => r.addEventListener('change', e => save({ mode: e.target.value })));
  $('reveal').addEventListener('change', e => save({ reveal: e.target.checked }));
  $('terms').addEventListener('change', e => save({ terms: e.target.value }));
  $('ignore').addEventListener('change', e => save({ ignore: e.target.value }));
  $('connect').addEventListener('click', connect);
  $('model').addEventListener('change', e => save({ model: { ...settings.model, name: e.target.value } }));
  $('model-on').addEventListener('change', e => save({ model: { ...settings.model, name: $('model').value, on: e.target.checked } }));

  const { mapping } = await chrome.storage.session.get('mapping').catch(() => ({}));
  renderMap(mapping);
  $('clear').addEventListener('click', async () => { await chrome.storage.session.remove('mapping'); renderMap(null); });
  $('restore').addEventListener('click', async () => {
    const { mapping: m } = await chrome.storage.session.get('mapping').catch(() => ({}));
    $('restore-out').value = PG.unmask($('restore-in').value, m);
    $('restore-out').hidden = false; $('copy').hidden = false;
  });
  $('copy').addEventListener('click', () => navigator.clipboard.writeText($('restore-out').value));
}

init();
