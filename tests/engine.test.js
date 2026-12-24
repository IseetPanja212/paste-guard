// The online version must hide exactly what the Windows app hides. Answers come from: python3 tests/make_answers.py
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as E from '../web/engine.js';
const want = JSON.parse(readFileSync(new URL('./fixtures/app-answers.json', import.meta.url)));
want.hide.forEach((c, i) => test(`hides what the Windows app hides, text ${i + 1}`, () => { const r = E.hide(c.text, c.terms, c.keep, c.client); assert.equal(r.safe, c.want.safe); assert.deepEqual(r, c.want); }));
test('puts details back the same way', () => { for (const c of want.restore) { assert.deepEqual(E.restore(c.text, c.mapping), c.want); assert.deepEqual(E.standIns(c.text, c.mapping), c.known); assert.deepEqual(E.standIns(c.text), c.any); } });
