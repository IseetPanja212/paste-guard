// Veil service worker: default settings, and the only place that talks to
// the local model (content scripts can't reach localhost under the chat sites' CSP).

const LATER = ['DOB', 'IBAN', 'ID']; // added after version 1.0, when they were found but never hidden
const DEFAULTS = {
  enabled: true,
  mode: 'review',            // 'review' shows a panel before pasting, 'auto' masks straight away
  reveal: false,             // writing real values into the page lets the chat site's own code read them, so it's a choice
  rules: ['SECRET', 'EMAIL', 'SSN', 'CARD', 'PHONE', 'IP', 'ADDRESS', ...LATER],
  rulesSeen: 2,
  terms: '',
  ignore: '',
  model: { on: false, url: 'http://localhost:1234/v1', name: '' }
};

const LOCAL = /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/i;

async function openSession() {
  // Let the content script read the placeholder map. It lives in memory only and is wiped when Chrome closes.
  try { await chrome.storage.session.setAccessLevel({ accessLevel: 'TRUSTED_AND_UNTRUSTED_CONTEXTS' }); } catch { /* older Chrome */ }
}

chrome.runtime.onInstalled.addListener(async () => {
  const { settings } = await chrome.storage.local.get('settings');
  const next = { ...DEFAULTS, ...(settings || {}), model: { ...DEFAULTS.model, ...(settings?.model || {}) } };
  if (settings && settings.rulesSeen !== 2) {
    if (Array.isArray(settings.rules)) next.rules = [...new Set([...settings.rules, ...LATER])];
    next.reveal = false;
    next.rulesSeen = 2;
  }
  await chrome.storage.local.set({ settings: next });
  await openSession();
});
chrome.runtime.onStartup.addListener(openSession);
openSession();

async function call(url, body, timeoutMs) {
  if (!LOCAL.test(url)) throw new Error('Veil only talks to a model on this computer.');
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), redirect: 'error', signal: ctrl.signal } : { redirect: 'error', signal: ctrl.signal });
    const text = await res.text();
    if (!res.ok) { const e = new Error(`Model server answered ${res.status}`); e.status = res.status; throw e; }
    return JSON.parse(text);
  } catch (e) {
    if (e.name === 'AbortError') throw new Error('The local model took too long.');
    if (e.status) throw e;
    throw new Error("Couldn't reach the local model. Is LM Studio or Ollama running?");
  } finally { clearTimeout(timer); }
}

const base = url => String(url || '').trim().replace(/\/+$/, '');

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  (async () => {
    if (msg.type === 'list-models') {
      const data = await call(`${base(msg.url)}/models`, null, 6000);
      return { models: (data.data || []).map(m => m.id).filter(id => id && !/embed/i.test(id)) };
    }
    if (msg.type === 'find-names') {
      const { settings } = await chrome.storage.local.get('settings');
      const m = settings?.model || {};
      const body = { model: m.name, messages: msg.messages, temperature: 0, stream: false };
      const url = `${base(m.url)}/chat/completions`;
      let data;
      try {
        data = await call(url, { ...body, response_format: { type: 'json_schema', json_schema: { name: 'names', strict: true, schema: msg.schema } } }, 60000);
      } catch (e) {
        if (!e.status) throw e;
        data = await call(url, body, 60000);
      }
      return { content: data.choices?.[0]?.message?.content || '' };
    }
    throw new Error('Unknown request');
  })().then(reply, e => reply({ error: e.message }));
  return true;
});
