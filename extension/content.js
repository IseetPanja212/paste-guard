// Veil content script: catches pastes into the chat box, hides sensitive
// values behind placeholders, and shows the real values back on the page.
(() => {
  'use strict';
  const PG = globalThis.PasteGuard;
  if (!PG || window.__pasteGuard) return;
  window.__pasteGuard = true;

  let settings = null;
  let mapping = PG.emptyMapping();

  const load = async () => {
    const [{ settings: s }, { mapping: m }] = await Promise.all([chrome.storage.local.get('settings'), chrome.storage.session.get('mapping').catch(() => ({}))]);
    settings = s || { enabled: true, mode: 'review', reveal: false, rules: true, terms: '', ignore: '', model: { on: false } };
    mapping = m || PG.emptyMapping();
    scheduleReveal();
  };
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local' && changes.settings) settings = changes.settings.newValue;
    if (area === 'session' && changes.mapping) mapping = changes.mapping.newValue || PG.emptyMapping();
    scheduleReveal();
  });
  const ready = load();

  // ---------- paste ----------
  const editableOf = node => {
    const el = node?.nodeType === 1 ? node : node?.parentElement;
    if (!el || host?.contains(el)) return null;
    if (el.closest('textarea')) return el.closest('textarea');
    if (el.tagName === 'INPUT' && /^(text|search)?$/.test(el.type)) return el;
    return el.closest('[contenteditable="true"], [contenteditable=""], [contenteditable="plaintext-only"]');
  };

  function saveSelection(target) {
    if (target.tagName === 'TEXTAREA' || target.tagName === 'INPUT') return { start: target.selectionStart, end: target.selectionEnd };
    const sel = getSelection();
    return sel.rangeCount ? sel.getRangeAt(0).cloneRange() : null;
  }
  function restoreSelection(target, saved) {
    target.focus();
    if (!saved) return;
    if (target.tagName === 'TEXTAREA' || target.tagName === 'INPUT') { target.setSelectionRange(saved.start, saved.end); return; }
    const sel = getSelection(); sel.removeAllRanges(); sel.addRange(saved);
  }
  function insert(target, saved, text) {
    restoreSelection(target, saved);
    // insertText goes through the editor's own input handling, so React, ProseMirror and Quill all see it.
    if (document.execCommand('insertText', false, text)) return;
    if (target.setRangeText) {
      target.setRangeText(text, target.selectionStart, target.selectionEnd, 'end');
      target.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: text }));
    }
  }

  const ruleSet = () => (Array.isArray(settings.rules) ? new Set(settings.rules) : true);
  const ignoreList = () => String(settings.ignore || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean);

  async function findSpans(text) {
    const base = { rules: ruleSet(), terms: PG.parseTerms(settings.terms), ignore: ignoreList() };
    if (!settings.model?.on || !settings.model?.name) return { spans: PG.detect(text, base) };
    toast('Checking names with your local model...', 0);
    const res = await chrome.runtime.sendMessage({ type: 'find-names', messages: PG.modelMessages(text), schema: PG.MODEL_SCHEMA }).catch(e => ({ error: e.message }));
    hideToast();
    if (res?.error) return { spans: PG.detect(text, base), warning: `Local model skipped: ${res.error}` };
    return { spans: PG.detect(text, { ...base, entities: PG.parseEntities(res.content) }) };
  }

  async function saveMapping(m) {
    mapping = m;
    try { await chrome.storage.session.set({ mapping: m }); } catch { /* keep it in memory for this page */ }
  }

  window.addEventListener('paste', async e => {
    if (!e.isTrusted || settings?.enabled === false) return; // only the person's own paste, never one the page makes up
    const target = editableOf(e.target);
    const data = e.clipboardData;
    if (!target || !data || data.files?.length) return;
    const text = data.getData('text/plain');
    if (!text || text.length < 3) return;

    e.preventDefault();
    e.stopImmediatePropagation();
    const saved = saveSelection(target);
    await ready; // a paste in the first moments waits for the settings instead of slipping through
    if (settings.enabled === false) { insert(target, saved, text); return; }
    const { spans, warning } = await findSpans(text);

    if (!spans.length) {
      insert(target, saved, text);
      if (warning) toast(warning);
      return;
    }
    if (settings.mode === 'auto') {
      const m = PG.mask(text, spans, structuredClone(mapping));
      await saveMapping(m.mapping);
      insert(target, saved, m.text);
      toast(`Veil hid ${m.items.length} item${m.items.length > 1 ? 's' : ''}: ${m.items.map(i => i.placeholder).join(', ')}`);
      return;
    }
    review(text, spans, warning, async choice => {
      if (choice === 'cancel') { restoreSelection(target, saved); return; }
      if (choice === 'original') { insert(target, saved, text); return; }
      const m = PG.mask(text, choice, structuredClone(mapping));
      await saveMapping(m.mapping);
      insert(target, saved, m.text);
    });
  }, true);

  // ---------- panel and toast (closed Shadow DOM: the panel lists the private details, so the chat site must not be able to look inside) ----------
  let host, shadow;
  function ensureHost() {
    if (host?.isConnected) return;
    host = document.createElement('paste-guard-ui');
    host.style.cssText = 'all: initial; position: fixed; z-index: 2147483647; right: 20px; bottom: 96px;';
    shadow = host.attachShadow({ mode: 'closed' });
    const style = document.createElement('style');
    style.textContent = `
      .box, .toast { font: 14px/1.45 ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #141a22; text-align: left; }
      .box *, .toast * { font-family: inherit; }
      .box { width: 410px; max-width: calc(100vw - 40px); background: #fff; border: 1px solid #d4dbe3; border-radius: 12px; box-shadow: 0 12px 40px rgba(16,32,48,.22); overflow: hidden; }
      .head { background: #141a22; color: #fff; padding: 11px 14px; display: flex; gap: 8px; align-items: center; }
      .head b { font-size: 14px; } .head span { color: #c4d4e4; font-size: 12px; margin-left: auto; }
      .body { padding: 10px 14px; max-height: 300px; overflow: auto; }
      .warn { background: #fff6dd; color: #6b5200; font-size: 12px; padding: 6px 8px; border-radius: 6px; margin-bottom: 8px; }
      label { display: grid; grid-template-columns: 18px 1fr auto; gap: 8px; align-items: start; padding: 6px 0; border-bottom: 1px solid #eef1f4; cursor: pointer; }
      label:last-child { border-bottom: 0; }
      input { margin: 3px 0 0; accent-color: #2c4f93; }
      .val { word-break: break-word; } .kind { display: block; font-size: 11px; color: #66737f; }
      .ph { font: 12px ui-monospace, Menlo, monospace; color: #fbfcfd; background: #141a22; padding: 1px 6px; border-radius: 4px; white-space: nowrap; }
      .foot { display: flex; gap: 8px; padding: 10px 14px; border-top: 1px solid #e3e8ed; background: #f8fafb; }
      button { font: inherit; font-size: 13px; font-weight: 600; border-radius: 7px; padding: 7px 12px; cursor: pointer; border: 1px solid #141a22; background: #fff; color: #141a22; white-space: nowrap; }
      button.go { background: #2c4f93; border-color: #2c4f93; color: #fff; margin-right: auto; }
      button:focus-visible { outline: 2px solid #2c4f93; outline-offset: 2px; }
      .toast { background: #141a22; color: #fff; padding: 10px 14px; border-radius: 10px; box-shadow: 0 8px 28px rgba(16,32,48,.25); max-width: 380px; font-size: 13px; }`;
    shadow.append(style);
    document.documentElement.append(host);
  }
  const el = (tag, props = {}, ...kids) => { const n = document.createElement(tag); Object.assign(n, props); n.append(...kids); return n; };

  function review(text, spans, warning, done) {
    ensureHost();
    shadow.querySelectorAll('.box, .toast').forEach(n => n.remove());
    const preview = PG.mask(text, spans, structuredClone(mapping)).items;
    const unique = []; // one row per distinct value
    for (const s of spans) if (!unique.some(u => u.type === s.type && u.value.toLowerCase() === s.value.toLowerCase())) unique.push(s);
    const rows = unique.map(s => {
      const ph = preview.find(p => p.type === s.type && p.value.toLowerCase() === s.value.toLowerCase())?.placeholder || '';
      const cb = el('input', { type: 'checkbox', checked: true });
      cb.dataset.key = s.type + '|' + s.value.toLowerCase();
      return el('label', {}, cb, el('span', { className: 'val' }, s.value, el('span', { className: 'kind', textContent: PG.LABELS[s.type] || 'From your list' })), el('span', { className: 'ph', textContent: ph }));
    });
    const finish = choice => { box.remove(); document.removeEventListener('keydown', onKey, true); done(choice); };
    const go = el('button', { className: 'go', textContent: 'Paste with these hidden' });
    go.onclick = () => {
      const keep = new Set([...shadow.querySelectorAll('input:checked')].map(c => c.dataset.key));
      const chosen = spans.filter(s => keep.has(s.type + '|' + s.value.toLowerCase()));
      finish(chosen.length ? chosen : 'original');
    };
    const orig = el('button', { textContent: 'Paste original' }); orig.onclick = () => finish('original');
    const cancel = el('button', { textContent: 'Cancel' }); cancel.onclick = () => finish('cancel');
    const onKey = ev => { if (ev.key === 'Escape') { ev.stopPropagation(); finish('cancel'); } };
    document.addEventListener('keydown', onKey, true);
    const box = el('div', { className: 'box', role: 'dialog', ariaLabel: 'Veil review' },
      el('div', { className: 'head' }, el('b', { textContent: 'Veil' }), el('span', { textContent: `${unique.length} item${unique.length > 1 ? 's' : ''} to hide` })),
      el('div', { className: 'body' }, ...(warning ? [el('div', { className: 'warn', textContent: warning })] : []), ...rows),
      el('div', { className: 'foot' }, go, orig, cancel));
    shadow.append(box);
    go.focus();
  }

  let toastTimer;
  function toast(text, ms = 4000) {
    ensureHost();
    hideToast();
    shadow.append(el('div', { className: 'toast', role: 'status', textContent: text }));
    if (ms) toastTimer = setTimeout(hideToast, ms);
  }
  function hideToast() { clearTimeout(toastTimer); shadow?.querySelectorAll('.toast').forEach(n => n.remove()); }

  // ---------- reveal: swap placeholders for real values in what you see ----------
  let revealTimer;
  const SKIP = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'INPUT', 'NOSCRIPT']);
  function scheduleReveal() { clearTimeout(revealTimer); revealTimer = setTimeout(reveal, 120); }
  function reveal() {
    if (!settings?.reveal || !Object.keys(mapping.byPlaceholder || {}).length || !document.body) return;
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
      acceptNode: n => {
        const p = n.parentElement;
        if (!p || SKIP.has(p.tagName) || p.isContentEditable || p.closest('[contenteditable="true"]')) return NodeFilter.FILTER_REJECT;
        PG.PH_RE.lastIndex = 0;
        return PG.PH_RE.test(n.nodeValue) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
      }
    });
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    // The site's own code can read what's written here, which is why this is off until someone asks for it.
    // Only the text changes, never the page structure, so the chat app keeps working.
    for (const n of nodes) { const v = PG.unmask(n.nodeValue, mapping); if (v !== n.nodeValue) n.nodeValue = v; }
  }
  new MutationObserver(scheduleReveal).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
})();
