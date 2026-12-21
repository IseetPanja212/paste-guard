const PG = globalThis.PasteGuard;
const $ = id => document.getElementById(id);

const SAMPLE = `Hi, can you help me tighten this update for the client?

Acme Health's go-live for Project Falcon is slipping two weeks. Priya Shah (priya.shah@acmehealth.com, 617-555-0142) wants a revised plan by Friday. The test server at 10.24.3.17 is still down and the vendor key sk-proj-a8F2kLm9QwErTy7UiOp3AsDf has been rotated twice.

Send the revised plan to their office at 221 Brook Street, Suite 400.`;
const TERMS = 'Acme Health = CLIENT\nProject Falcon = CODENAME';
const REPLY = 'Here is a tighter version. "[CODENAME_1] go-live for [CLIENT_1] will move two weeks. I\'ll send the revised plan to [EMAIL_1] by Friday and copy the office at [ADDRESS_1]." You may also want to confirm the new key with the vendor before [PERSON_1] signs off.';

let entities = [];
let modelUrl = 'http://localhost:1234/v1';

const frag = (text, re, wrap) => {
  const out = document.createDocumentFragment();
  let last = 0;
  for (const m of text.matchAll(re)) {
    out.append(text.slice(last, m.index), wrap(m));
    last = m.index + m[0].length;
  }
  out.append(text.slice(last));
  return out;
};
const phSpan = m => Object.assign(document.createElement('span'), { className: 'ph', textContent: m[0] });

function update() {
  const text = $('input').value;
  const spans = PG.detect(text, { terms: PG.parseTerms($('terms').value), entities });
  const res = PG.mask(text, spans);
  $('masked').replaceChildren(frag(res.text, PG.PH_RE, phSpan));
  $('n').textContent = res.items.length;
  $('items').replaceChildren(...res.items.map(i => {
    const li = document.createElement('li');
    const v = Object.assign(document.createElement('span'), { className: 'val', textContent: i.value });
    v.append(Object.assign(document.createElement('small'), { textContent: PG.LABELS[i.type] || 'From your list' }));
    li.append(v, Object.assign(document.createElement('span'), { className: 'ph', textContent: i.placeholder }));
    return li;
  }));
  $('reply-raw').replaceChildren(frag(REPLY, PG.PH_RE, phSpan));
  $('reply-real').replaceChildren(frag(REPLY, PG.PH_RE, m => {
    const real = PG.unmask(m[0], res.mapping);
    return real === m[0] ? phSpan(m) : Object.assign(document.createElement('mark'), { textContent: real });
  }));
}

async function connect() {
  modelUrl = $('preset').value;
  $('model-msg').textContent = 'Connecting...';
  try {
    const res = await fetch(`${modelUrl}/models`);
    const data = await res.json();
    const models = (data.data || []).map(m => m.id).filter(id => !/embed/i.test(id));
    $('model').replaceChildren(...models.map(m => new Option(m, m)));
    $('model').disabled = $('find').disabled = !models.length;
    $('model-msg').textContent = models.length ? 'Connected.' : 'Connected, but no chat model is loaded.';
  } catch {
    $('model-msg').textContent = "Couldn't reach it. Start the server and turn on CORS (LM Studio), or set OLLAMA_ORIGINS to this site's address (Ollama).";
  }
}

async function findNames() {
  $('model-msg').textContent = 'Asking your model. This can take a few seconds...';
  $('find').disabled = true;
  try {
    const res = await fetch(`${modelUrl}/chat/completions`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model: $('model').value, messages: PG.modelMessages($('input').value), temperature: 0, stream: false })
    });
    const data = await res.json();
    entities = PG.parseEntities(data.choices?.[0]?.message?.content);
    $('model-msg').textContent = `Your model found ${entities.length} name${entities.length === 1 ? '' : 's'}.`;
    update();
  } catch {
    $('model-msg').textContent = 'The model request failed.';
  } finally { $('find').disabled = false; }
}

$('input').value = SAMPLE;
$('terms').value = TERMS;
$('input').addEventListener('input', update);
$('terms').addEventListener('input', update);
$('connect').addEventListener('click', connect);
$('find').addEventListener('click', findNames);
update();
