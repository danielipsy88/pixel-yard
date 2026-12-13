// פורמט ההודעות שהבוט שולח. ההודעות האלה הן גם "מסד הנתונים" של המערכת:
// הענן כותב אישור קבלה (📝) עם התאריך והשעות, והמחשב שלך קורא אותו מהיסטוריית
// Kapso, ממלא בפריוריטי ושולח ✅ עם אותו תאריך.
import { parseReply } from './parse.js';
import { formatDate } from './time.js';

export const MARK = {
  received: '📝', // נקלט בענן, מחכה למילוי
  filled: '✅',   // מולא בפריוריטי
  skipped: '👍',  // לא עבדת
  error: '⚠️',
};

const LOC = { home: 'בית', office: 'משרד' };

/** "09:00-18:10 בית, 14:00-16:00 משרד" – פורמט שגם parseReply יודע לקרוא בחזרה. */
export function encodeEntries(entries) {
  return entries.map((e) => `${e.from ? `${e.from}-${e.to}` : `${e.total} שעות`} ${LOC[e.location]}`).join(', ');
}

const DATE_RE = /(\d{2})\/(\d{2})\/(\d{2})/;
const isoFrom = (m) => `20${m[3]}-${m[2]}-${m[1]}`;

export function receiptText(isoDate, entries, order) {
  return `${MARK.received} נרשם ל-${formatDate(isoDate)}: ${encodeEntries(entries)}, הזמנה ${order}\n` +
    'ימולא בפריוריטי בפעם הבאה שהמחשב שלך יידלק. אפשר לתקן עד אז: פשוט שלח שוב.';
}

/** מפענח הודעת 📝 בחזרה ל-{ iso, entries, order }, או null. */
export function parseReceipt(body) {
  if (!body?.startsWith(MARK.received)) return null;
  const firstLine = body.split('\n')[0];
  const m = firstLine.match(DATE_RE);
  if (!m) return null;
  const rest = firstLine.slice(firstLine.indexOf(':', m.index) + 1);
  const p = parseReply(rest);
  if (!p.ok || p.skip || !p.order) return null;
  return { iso: isoFrom(m), entries: p.entries, order: p.order };
}

export function filledText(isoDate, entries, order) {
  return `${MARK.filled} מולא בפריוריטי ל-${formatDate(isoDate)}: ${encodeEntries(entries)}, הזמנה ${order}`;
}

/** מחזיר את התאריך (iso) מהודעת ✅, או null. */
export function parseFilled(body) {
  if (!body?.startsWith(MARK.filled)) return null;
  const m = body.match(DATE_RE);
  return m ? isoFrom(m) : null;
}
