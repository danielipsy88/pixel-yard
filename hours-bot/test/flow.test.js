import test from 'node:test';
import assert from 'node:assert/strict';
import { run } from '../src/cloud.js';
import { pendingDays } from '../src/local.js';
import { receiptText, parseReceipt, filledText, parseFilled } from '../src/messages.js';

const cfg = {
  kapso: { templateName: 'daily_hours' },
  report: { orderNumber: 'SO26AM02323', defaultLocation: null, startHour: 19 },
};
// ראשון 13/12/26, 20:07 שעון ישראל
const NOW = new Date('2026-12-13T18:07:00Z');

function fakeKapso(hist) {
  const sent = [];
  return {
    sent,
    history: async () => hist,
    sendQuestion: async (p) => sent.push({ q: p }),
    sendText: async (t) => sent.push({ t }),
  };
}
const Q = { direction: 'outbound', type: 'template', at: NOW - 3600_000, body: '' };
const IN = (body, ago = 1000) => ({ direction: 'inbound', at: NOW - ago, body });

test('ענן: שולח שאלה כשעוד לא נשאלה', async () => {
  const k = fakeKapso([]);
  await run(cfg, k, { now: NOW });
  assert.deepEqual(k.sent, [{ q: ['יום ראשון 13/12', 'SO26AM02323'] }]);
});

test('ענן: אין תשובה – לא שולח כלום', async () => {
  const k = fakeKapso([Q]);
  await run(cfg, k, { now: NOW });
  assert.equal(k.sent.length, 0);
});

test('ענן: תשובה תקינה → 📝 שהמחשב יודע לקרוא', async () => {
  const k = fakeKapso([Q, IN('9-18:10 בית')]);
  await run(cfg, k, { now: NOW });
  const r = parseReceipt(k.sent[0].t);
  assert.deepEqual(r, { iso: '2026-12-13', order: 'SO26AM02323', entries: [{ from: '09:00', to: '18:10', location: 'home' }] });
});

test('ענן: סה"כ שעות נדחה', async () => {
  const k = fakeKapso([Q, IN('8 בית')]);
  await run(cfg, k, { now: NOW });
  assert.match(k.sent[0].t, /^⚠️/);
});

test('ענן: תיקון אחרי 📝 יוצר 📝 חדש', async () => {
  const receipt = { direction: 'outbound', at: NOW - 5000, body: receiptText('2026-12-13', [{ from: '09:00', to: '17:00', location: 'home' }], 'SO26AM02323') };
  const k = fakeKapso([Q, IN('9-17 בית', 6000), receipt, IN('9-18 משרד')]);
  await run(cfg, k, { now: NOW });
  assert.equal(parseReceipt(k.sent[0].t).entries[0].to, '18:00');
});

test('מחשב: הימים הממתינים, אחרון קובע, ומה שמולא יוצא', () => {
  const e = (to) => [{ from: '09:00', to, location: 'office' }];
  const out = (at, body) => ({ direction: 'outbound', at, body });
  const hist = [
    out(1, receiptText('2026-12-07', e('17:00'), 'SO1')),
    out(2, filledText('2026-12-07', e('17:00'), 'SO1')),
    out(3, receiptText('2026-12-08', e('17:00'), 'SO1')),
    out(4, receiptText('2026-12-08', e('18:00'), 'SO1')), // תיקון
    out(5, receiptText('2026-12-09', e('17:00'), 'SO1')),
    out(6, '👍 רשמתי שלא עבדת ב-09/12/26. לא ימולא כלום בפריוריטי.'),
    out(7, receiptText('2026-12-10', e('17:00'), 'SO1')),
  ];
  const p = pendingDays(hist, { filled: { '2026-12-10': {} } });
  assert.deepEqual(p.map((d) => [d.iso, d.entries[0].to]), [['2026-12-08', '18:00']]);
});

test('פורמט ✅', () => {
  assert.equal(parseFilled(filledText('2026-12-08', [{ from: '09:00', to: '18:00', location: 'home' }], 'SO1')), '2026-12-08');
});
