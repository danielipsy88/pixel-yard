import test from 'node:test';
import assert from 'node:assert/strict';
import { currentWorkday, israelTimeToDate, formatDate } from '../src/time.js';

test('ראשון 19:05 בחורף (UTC+2)', () => {
  const wd = currentWorkday(new Date('2026-12-06T17:05:00Z'));
  assert.deepEqual(wd, { iso: '2026-12-06', weekday: 0 });
});

test('חצות שאחרי חמישי שייכת לחמישי', () => {
  const wd = currentWorkday(new Date('2026-12-10T22:10:00Z')); // שישי 00:10 שעון ישראל
  assert.deepEqual(wd, { iso: '2026-12-10', weekday: 4 });
});

test('שישי בערב ושבת מחוץ לחלון', () => {
  assert.equal(currentWorkday(new Date('2026-12-11T18:00:00Z')), null);
  assert.equal(currentWorkday(new Date('2026-12-12T18:00:00Z')), null);
});

test('לפני 19:00 מחוץ לחלון', () => {
  assert.equal(currentWorkday(new Date('2026-12-06T15:00:00Z')), null);
});

test('קיץ (UTC+3)', () => {
  assert.equal(israelTimeToDate('2026-07-05', 19).toISOString(), '2026-07-05T16:00:00.000Z');
  assert.equal(israelTimeToDate('2026-12-06', 19).toISOString(), '2026-12-06T17:00:00.000Z');
});

test('פורמט תאריך', () => {
  assert.equal(formatDate('2026-12-06'), '06/12/26');
  assert.equal(formatDate('2026-12-06', 'DD/MM/YYYY'), '06/12/2026');
});
