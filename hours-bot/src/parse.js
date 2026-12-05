// פענוח התשובה שלך בוואטסאפ לדיווח מובנה.
//
// דוגמאות שנתמכות:
//   "9-17:30 בית"
//   "08:30-17:00 משרד"
//   "9-13 בית, 14-18:30 משרד"          (כמה שורות באותו יום)
//   "9-17 משרד הזמנה 4500123"           (מספר הזמנה אחר רק להיום)
//   "8.5 בית"  /  "8:30 שעות בית"        (סה"כ שעות, אם הטופס שלך עובד ככה)
//   "לא עבדתי" / "חופש" / "מחלה" / "דלג"  (לא ממלא כלום)

const SKIP_WORDS = ['לא עבדתי', 'חופש', 'חופשה', 'מחלה', 'דלג', 'skip', 'אין', 'לא'];

const LOCATION_WORDS = {
  home: ['בית', 'מהבית', 'home', 'wfh', 'ב'],
  office: ['משרד', 'מהמשרד', 'office', 'מ'],
};

function normalizeTime(h, m) {
  const hh = Number(h);
  const mm = m === undefined ? 0 : Number(m);
  if (!Number.isInteger(hh) || hh < 0 || hh > 23 || mm < 0 || mm > 59) return null;
  return `${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}`;
}

function minutes(t) {
  const [h, m] = t.split(':').map(Number);
  return h * 60 + m;
}

function findLocation(text) {
  const words = text.toLowerCase().split(/[\s,.;]+/).filter(Boolean);
  for (const [loc, list] of Object.entries(LOCATION_WORDS)) {
    if (words.some((w) => list.includes(w))) return loc;
  }
  return null;
}

/**
 * @param {string} raw הטקסט שהגיע מוואטסאפ
 * @param {{ defaultLocation?: 'home'|'office'|null }} opts
 * @returns {{ ok: true, skip: true } |
 *          { ok: true, skip: false, entries: Array<{from?:string,to?:string,total?:string,location:string}>, order: string|null } |
 *          { ok: false, error: string }}
 */
export function parseReply(raw, { defaultLocation = null } = {}) {
  const text = String(raw || '').trim().replace(/[–—]/g, '-');
  if (!text) return { ok: false, error: 'ההודעה ריקה' };

  const lower = text.toLowerCase();
  if (SKIP_WORDS.some((w) => lower === w || lower.startsWith(`${w} `))) {
    return { ok: true, skip: true };
  }

  // מספר הזמנה: "הזמנה 4500123" / "הז 4500123" / "order 4500123"
  let order = null;
  let rest = text.replace(/(?:הזמנה|הז'?|order)\s*[:#]?\s*([A-Za-z0-9\-/]+)/i, (_, num) => {
    order = num;
    return ' ';
  });

  // פיצול לשורות לפי פסיק / שורה חדשה / "ו" בין טווחים
  const chunks = rest.split(/[,\n;]+/).map((s) => s.trim()).filter(Boolean);
  const globalLocation = findLocation(rest) || defaultLocation;
  const entries = [];

  for (const chunk of chunks) {
    const location = findLocation(chunk) || globalLocation;
    const range = chunk.match(/(\d{1,2})(?:[:.](\d{2}))?\s*-\s*(\d{1,2})(?:[:.](\d{2}))?/);
    if (range) {
      const from = normalizeTime(range[1], range[2]);
      const to = normalizeTime(range[3], range[4]);
      if (!from || !to) return { ok: false, error: `שעה לא תקינה: "${chunk}"` };
      if (minutes(to) <= minutes(from)) {
        return { ok: false, error: `שעת הסיום לפני שעת ההתחלה: "${chunk}"` };
      }
      entries.push({ from, to, location });
      continue;
    }
    // סה"כ שעות: "8.5" / "8:30" / "8 שעות"
    const total = chunk.match(/^(\d{1,2})(?:([.:])(\d{1,2}))?\s*(?:שעות|ש'|h)?(?:\s|$)/);
    if (total) {
      let h = Number(total[1]);
      let m = 0;
      if (total[2] === '.') m = Math.round(Number(`0.${total[3]}`) * 60);
      else if (total[2] === ':') m = Number(total[3]);
      if (h > 24 || m > 59 || (h === 0 && m === 0)) {
        return { ok: false, error: `כמות שעות לא תקינה: "${chunk}"` };
      }
      entries.push({ total: `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`, location });
      continue;
    }
    // חלק שמכיל רק מילת מיקום (למשל "9-17, בית") – כבר נקלט כמיקום כללי
    if (findLocation(chunk) && chunk.split(/\s+/).length <= 2) continue;
    return { ok: false, error: `לא הבנתי את החלק: "${chunk}"` };
  }

  if (entries.length === 0) return { ok: false, error: 'לא מצאתי שעות בהודעה' };
  const missingLoc = entries.find((e) => !e.location);
  if (missingLoc) return { ok: false, error: 'חסר מיקום עבודה (בית או משרד)' };

  // בדיקת חפיפה בין טווחים
  const ranged = entries.filter((e) => e.from).sort((a, b) => minutes(a.from) - minutes(b.from));
  for (let i = 1; i < ranged.length; i++) {
    if (minutes(ranged[i].from) < minutes(ranged[i - 1].to)) {
      return { ok: false, error: 'יש חפיפה בין טווחי השעות' };
    }
  }

  return { ok: true, skip: false, entries, order };
}

export function describeEntries(entries) {
  const locName = { home: 'בית', office: 'משרד' };
  return entries
    .map((e) => (e.from ? `${e.from}–${e.to}` : `${e.total} שעות`) + ` (${locName[e.location]})`)
    .join(', ');
}
