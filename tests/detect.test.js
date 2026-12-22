import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

vm.runInThisContext(readFileSync(new URL('../extension/lib/detect.js', import.meta.url), 'utf8'));
const PG = globalThis.PasteGuard;
const types = (text, opts) => PG.detect(text, opts).map(s => `${s.type}:${s.value}`);

test('finds common sensitive data', () => {
  const t = 'Email priya.shah@acmehealth.com or call (617) 555-0142 / +44 20 7946 0958. SSN 123-45-6789. Card 4111 1111 1111 1111. Server 10.24.3.17. Key sk-proj-abcdefghijklmnopqrstuvwx12. Office at 221 Baker Street, Suite 4.';
  assert.deepEqual(types(t), [
    'EMAIL:priya.shah@acmehealth.com', 'PHONE:(617) 555-0142', 'PHONE:+44 20 7946 0958', 'SSN:123-45-6789',
    'CARD:4111 1111 1111 1111', 'IP:10.24.3.17', 'SECRET:sk-proj-abcdefghijklmnopqrstuvwx12', 'ADDRESS:221 Baker Street, Suite 4'
  ]);
});

test('avoids common false positives', () => {
  const t = 'Meeting on 2026-12-14 at 10:30, ticket ABC-1234, invoice 1234567890123 (fails Luhn), version 1.2.3.4, budget $1,250,000, call 555-01.';
  assert.deepEqual(types(t), ['IP:1.2.3.4']);
  assert.deepEqual(types('localhost is 127.0.0.1'), []);
  assert.deepEqual(types('order 0000 0000 0000 0000'), []);
});

test('custom terms win over rules and match whole words only', () => {
  const terms = PG.parseTerms('Acme Health = CLIENT\nProject Falcon = CODENAME\n# comment\nZed');
  assert.deepEqual(terms, [{ term: 'Acme Health', label: 'CLIENT' }, { term: 'Project Falcon', label: 'CODENAME' }, { term: 'Zed', label: 'TERM' }]);
  assert.deepEqual(types('acme health signed. Project Falcon slips. Zedd is not Zed.', { terms }), ['CLIENT:acme health', 'CODENAME:Project Falcon', 'TERM:Zed']);
});

test('model entities only count if they are really in the text', () => {
  const t = 'Priya Shah from Northwind asked Dev to send the deck.';
  const entities = [{ text: 'Priya Shah', type: 'PERSON' }, { text: 'Northwind', type: 'ORG' }, { text: 'Dev', type: 'PERSON' }, { text: 'Bob Jones', type: 'PERSON' }, { text: 'deck', type: 'PRODUCT' }];
  assert.deepEqual(types(t, { entities }), ['PERSON:Priya Shah', 'ORG:Northwind', 'PERSON:Dev']);
});

test('ignore list and rule toggles', () => {
  assert.deepEqual(types('mail help@example.com', { ignore: ['HELP@example.com'] }), []);
  assert.deepEqual(types('mail a@b.co or 617-555-0142', { rules: new Set(['PHONE']) }), ['PHONE:617-555-0142']);
});

test('masks consistently and restores', () => {
  const terms = PG.parseTerms('Acme Health = CLIENT');
  const text = 'Acme Health wants priya@acme.com on it. Ask ACME HEALTH again, cc priya@acme.com.';
  const m = PG.mask(text, PG.detect(text, { terms }));
  assert.equal(m.text, '[CLIENT_1] wants [EMAIL_1] on it. Ask [CLIENT_1] again, cc [EMAIL_1].');
  assert.equal(m.items.length, 2);
  // a later paste reuses the same mapping and numbering
  const m2 = PG.mask('Also loop in dev@acme.com and priya@acme.com', PG.detect('Also loop in dev@acme.com and priya@acme.com'), m.mapping);
  assert.equal(m2.text, 'Also loop in [EMAIL_2] and [EMAIL_1]');
  const reply = 'Sure. I will draft a note to [CLIENT_1] and copy [EMAIL 1] and [EMAIL_2]. [PERSON_9] stays.';
  assert.equal(PG.unmask(reply, m2.mapping), 'Sure. I will draft a note to Acme Health and copy priya@acme.com and dev@acme.com. [PERSON_9] stays.');
});

test('reads model replies', () => {
  assert.deepEqual(PG.parseEntities('<think>hmm</think>```json\n{"entities":[{"text":"A","type":"ORG"}]}\n```'), [{ text: 'A', type: 'ORG' }]);
  assert.deepEqual(PG.parseEntities('nope'), []);
  assert.equal(PG.modelMessages('x')[1].content, 'x');
});

test('no text freezes the detectors', () => {
  for (const text of ['account' + ' '.repeat(40000), 'born ' + ' '.repeat(40000), 'a.'.repeat(20000), 'x@' + 'a-'.repeat(20000)]) {
    const began = Date.now();
    PG.detect(text);
    assert.ok(Date.now() - began < 1500, text.slice(0, 8));
  }
});
