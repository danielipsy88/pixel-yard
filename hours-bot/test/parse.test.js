import test from 'node:test';
import assert from 'node:assert/strict';
import { parseReply } from '../src/parse.js';

test('טווח אחד עם מיקום', () => {
  const r = parseReply('9-17:30 בית');
  assert.deepEqual(r, { ok: true, skip: false, order: null, entries: [{ from: '09:00', to: '17:30', location: 'home' }] });
});

test('שני טווחים במיקומים שונים', () => {
  const r = parseReply('9-13 בית, 14-18:30 משרד');
  assert.equal(r.ok, true);
  assert.deepEqual(r.entries.map((e) => e.location), ['home', 'office']);
});

test('מספר הזמנה ידני', () => {
  const r = parseReply('08:30-17:00 משרד הזמנה 4500123');
  assert.equal(r.order, '4500123');
  assert.equal(r.entries[0].from, '08:30');
});

test('מיקום בהודעה נפרדת', () => {
  const r = parseReply('9-17\nבית');
  assert.equal(r.ok, true);
  assert.equal(r.entries[0].location, 'home');
});

test('סה"כ שעות', () => {
  assert.equal(parseReply('8.5 בית').entries[0].total, '08:30');
  assert.equal(parseReply('8:30 שעות משרד').entries[0].total, '08:30');
});

test('מיקום ברירת מחדל', () => {
  assert.equal(parseReply('9-17', { defaultLocation: 'office' }).entries[0].location, 'office');
});

test('דילוג', () => {
  assert.deepEqual(parseReply('לא עבדתי'), { ok: true, skip: true });
  assert.deepEqual(parseReply('חופש'), { ok: true, skip: true });
});

test('שגיאות', () => {
  assert.equal(parseReply('9-17').ok, false); // חסר מיקום
  assert.equal(parseReply('17-9 בית').ok, false);
  assert.equal(parseReply('9-13 בית, 12-18 בית').ok, false); // חפיפה
  assert.equal(parseReply('מה נשמע').ok, false);
  assert.equal(parseReply('25-26 בית').ok, false);
});
