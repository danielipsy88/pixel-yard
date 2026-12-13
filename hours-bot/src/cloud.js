// הענן (GitHub Actions): שולח את השאלה ב-19:00 וקולט את התשובה שלך.
// לא נוגע בפריוריטי. כל תשובה תקינה נשמרת כהודעת 📝 בוואטסאפ, והמחשב שלך ממלא לפיה.
//
// MODE=run (ברירת מחדל) | MODE=ask (שלח שאלה עכשיו, לבדיקה)
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadCloudConfig } from './config.js';
import { Kapso } from './kapso.js';
import { parseReply } from './parse.js';
import { MARK, receiptText, parseFilled } from './messages.js';
import { currentWorkday, israelParts, israelTimeToDate, formatDate, hebrewDayName } from './time.js';

const EXAMPLE = 'למשל: 9-18:10 בית\nאו: 9-13 בית, 14-18 משרד\nמספר הזמנה אחר להיום: 9-17 משרד הזמנה SO26AM09999\nלא עבדת? כתוב: לא עבדתי';

// בכוונה לא מדפיסים שעות או תוכן הודעות: ה-log ב-GitHub עלול להיות גלוי לאחרים.
const log = (...a) => console.log(new Date().toISOString(), ...a);

async function askQuestion(cfg, kapso, wd) {
  const dayLabel = `יום ${hebrewDayName(wd.weekday)} ${formatDate(wd.iso, 'DD/MM')}`;
  await kapso.sendQuestion([dayLabel, cfg.report.orderNumber]);
  log('נשלחה שאלת היום');
}

export async function run(cfg, kapso, { now = new Date(), force = false } = {}) {
  let wd = currentWorkday(now, { startHour: cfg.report.startHour });
  if (!wd) {
    if (!force) { log('מחוץ לחלון הזמן (א\'–ה\', 19:00–01:00). יוצא.'); return; }
    const p = israelParts(now);
    wd = { iso: p.iso, weekday: p.weekday };
  }

  const since = israelTimeToDate(wd.iso, Math.max(0, cfg.report.startHour - 1));
  const hist = await kapso.history(since);
  const question = hist.find((m) => m.direction === 'outbound'
    && (m.type === 'template' || m.templateName === cfg.kapso.templateName));

  if (!question) {
    await askQuestion(cfg, kapso, wd);
    return;
  }

  const afterQ = hist.filter((m) => m.at >= question.at);
  const outbound = afterQ.filter((m) => m.direction === 'outbound');
  const lastBot = outbound[outbound.length - 1];
  const replies = afterQ.filter((m) => m.direction === 'inbound' && m.at > lastBot.at && m.body);
  if (replies.length === 0) {
    log('אין תשובה חדשה. אבדוק שוב בשעה הבאה.');
    return;
  }

  const date = formatDate(wd.iso);
  if (outbound.some((m) => parseFilled(m.body) === wd.iso)) {
    await kapso.sendText(`${MARK.error} הדיווח ל-${date} כבר מולא בפריוריטי. אם צריך לתקן, תקן ידנית בפריוריטי.`);
    return;
  }

  const parsed = parseReply(replies.map((m) => m.body).join('\n'), { defaultLocation: cfg.report.defaultLocation });
  log('התקבלה תשובה:', parsed.ok ? (parsed.skip ? 'דילוג' : `${parsed.entries.length} שורות`) : 'לא תקינה');

  if (!parsed.ok) {
    await kapso.sendText(`${MARK.error} לא הצלחתי להבין: ${parsed.error}\n\n${EXAMPLE}`);
    return;
  }
  if (parsed.skip) {
    await kapso.sendText(`${MARK.skipped} רשמתי שלא עבדת ב-${date}. לא ימולא כלום בפריוריטי.`);
    return;
  }
  if (parsed.entries.some((e) => !e.from)) {
    await kapso.sendText(`${MARK.error} בפריוריטי צריך שעת התחלה ושעת סיום, לא סה"כ שעות.\n\n${EXAMPLE}`);
    return;
  }

  await kapso.sendText(receiptText(wd.iso, parsed.entries, parsed.order || cfg.report.orderNumber));
  log('נשלח אישור קבלה.');
}

async function main() {
  const cfg = loadCloudConfig();
  const kapso = new Kapso(cfg.kapso, cfg.myPhone);
  if ((process.env.MODE || 'run') === 'ask') {
    const p = israelParts();
    return askQuestion(cfg, kapso, { iso: p.iso, weekday: p.weekday });
  }
  return run(cfg, kapso, { force: process.env.FORCE === 'true' });
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((err) => { console.error(err.message); process.exitCode = 1; });
}
