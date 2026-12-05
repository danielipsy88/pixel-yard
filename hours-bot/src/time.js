// חישובי זמן לפי שעון ישראל, בלי תלות בשעון של שרת ה-GitHub (שהוא UTC).
export const TZ = 'Asia/Jerusalem';

/** מחזיר את חלקי התאריך והשעה של רגע מסוים בשעון ישראל. */
export function israelParts(date = new Date()) {
  const fmt = new Intl.DateTimeFormat('en-GB', {
    timeZone: TZ,
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23', weekday: 'short',
  });
  const p = Object.fromEntries(fmt.formatToParts(date).map((x) => [x.type, x.value]));
  const weekday = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].indexOf(p.weekday);
  return {
    year: +p.year, month: +p.month, day: +p.day,
    hour: +p.hour, minute: +p.minute, weekday,
    iso: `${p.year}-${p.month}-${p.day}`,
  };
}

/** הפרש השעות בין שעון ישראל ל-UTC ברגע נתון (2 בחורף, 3 בקיץ). */
function israelOffsetHours(date) {
  const p = israelParts(date);
  const asUtc = Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute);
  return Math.round((asUtc - date.getTime()) / 3_600_000);
}

/** הופך "תאריך + שעה בשעון ישראל" לרגע אמיתי (Date). */
export function israelTimeToDate(isoDate, hour, minute = 0) {
  const [y, m, d] = isoDate.split('-').map(Number);
  const guess = new Date(Date.UTC(y, m - 1, d, hour, minute));
  return new Date(guess.getTime() - israelOffsetHours(guess) * 3_600_000);
}

function addDays(isoDate, n) {
  const [y, m, d] = isoDate.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
}

/**
 * לאיזה יום עבודה שייכת ההרצה הנוכחית.
 * חלון הפעולה: מ-START_HOUR (19:00) ועד END_HOUR שעות אחרי חצות (ברירת מחדל 01:00,
 * כדי שגם ריצה של 00:00 שהתעכבה תיספר).
 * מחזיר null אם אנחנו מחוץ לחלון או ביום שאינו א'–ה'.
 */
export function currentWorkday(now = new Date(), { startHour = 19, graceAfterMidnight = 1 } = {}) {
  const p = israelParts(now);
  let iso;
  let weekday;
  if (p.hour >= startHour) {
    iso = p.iso;
    weekday = p.weekday;
  } else if (p.hour < graceAfterMidnight) {
    iso = addDays(p.iso, -1);
    weekday = (p.weekday + 6) % 7;
  } else {
    return null;
  }
  if (weekday < 0 || weekday > 4) return null; // רק ראשון (0) עד חמישי (4)
  return { iso, weekday };
}

/** תאריך בפורמט שפריוריטי מצפה לו (ברירת מחדל DD/MM/YY). */
export function formatDate(isoDate, format = 'DD/MM/YY') {
  const [y, m, d] = isoDate.split('-');
  return format
    .replace('YYYY', y)
    .replace('YY', y.slice(2))
    .replace('MM', m)
    .replace('DD', d);
}

const HEB_DAYS = ['ראשון', 'שני', 'שלישי', 'רביעי', 'חמישי', 'שישי', 'שבת'];
export function hebrewDayName(weekday) {
  return HEB_DAYS[weekday];
}
