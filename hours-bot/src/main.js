// נקודת הכניסה. GitHub Actions מריץ את זה כל שעה בערב בימים א'–ה'.
//
// מצבים (MODE):
//   run        – ברירת המחדל: שולח שאלה אם עוד לא נשלחה היום, ובודק אם ענית.
//   calibrate  – נכנס לפריוריטי ושולח לך צילומי מסך לוואטסאפ, בלי למלא כלום.
//   ask        – שולח את שאלת היום עכשיו, בלי קשר לשעה (לבדיקה).
import { loadConfig } from './config.js';
import { Kapso, MARK } from './kapso.js';
import { parseReply, describeEntries } from './parse.js';
import { PriorityBot } from './priority.js';
import { currentWorkday, israelParts, israelTimeToDate, formatDate, hebrewDayName } from './time.js';

const EXAMPLE = 'למשל: 9-17:30 בית\nאו: 9-13 בית, 14-18 משרד\nמספר הזמנה אחר להיום: 9-17 משרד הזמנה 12345\nלא עבדת? כתוב: לא עבדתי';

function log(...a) {
  // בכוונה לא מדפיסים שעות, סיסמאות או תוכן הודעות: ה-log ב-GitHub עלול להיות ציבורי.
  console.log(new Date().toISOString(), ...a);
}

async function withPriority(cfg, kapso, fn) {
  const bot = new PriorityBot(cfg.priority);
  await bot.start();
  try {
    return await fn(bot);
  } catch (err) {
    const shot = await bot.shot('שגיאה').catch(() => null);
    err.screenshot = shot;
    throw err;
  } finally {
    await bot.stop();
  }
}

async function sendShots(kapso, shots) {
  for (const s of shots) {
    await kapso.sendImage(s.buf, s.label).catch((e) => log('שליחת צילום נכשלה:', e.message));
  }
}

async function askQuestion(cfg, kapso, wd) {
  const dayLabel = `יום ${hebrewDayName(wd.weekday)} ${formatDate(wd.iso, 'DD/MM')}`;
  await kapso.sendQuestion([dayLabel, cfg.report.orderNumber]);
  log('נשלחה שאלת היום');
}

async function run(cfg, kapso, { force = false } = {}) {
  const now = new Date();
  let wd = currentWorkday(now, { startHour: cfg.report.startHour });
  if (!wd) {
    if (!force) { log('מחוץ לחלון הזמן (א\'–ה\', 19:00–01:00). יוצא.'); return; }
    const p = israelParts(now);
    wd = { iso: p.iso, weekday: p.weekday };
  }

  const since = israelTimeToDate(wd.iso, Math.max(0, cfg.report.startHour - 1));
  const hist = await kapso.history(since);
  const isQuestion = (m) => m.direction === 'outbound'
    && (m.type === 'template' || m.templateName === cfg.kapso.templateName);
  const question = hist.find(isQuestion);

  if (!question) {
    await askQuestion(cfg, kapso, wd);
    return;
  }

  const afterQ = hist.filter((m) => m.at >= question.at);
  const outbound = afterQ.filter((m) => m.direction === 'outbound');
  if (outbound.some((m) => m.body.startsWith(MARK.done) || m.body.startsWith(MARK.skipped))) {
    log('הדיווח של היום כבר טופל.');
    return;
  }

  const lastBot = outbound[outbound.length - 1];
  const replies = afterQ.filter((m) => m.direction === 'inbound' && m.at > lastBot.at && m.body);
  if (replies.length === 0) {
    log('עוד אין תשובה. אבדוק שוב בשעה הבאה.');
    return;
  }

  const text = replies.map((m) => m.body).join('\n');
  const parsed = parseReply(text, { defaultLocation: cfg.report.defaultLocation });
  log('התקבלה תשובה, תוצאת פענוח:', parsed.ok ? (parsed.skip ? 'דילוג' : `${parsed.entries.length} שורות`) : 'שגיאה');

  if (!parsed.ok) {
    await kapso.sendText(`${MARK.error} לא הצלחתי להבין: ${parsed.error}\n\n${EXAMPLE}`);
    return;
  }
  if (parsed.skip) {
    await kapso.sendText(`${MARK.skipped} רשמתי שלא עבדת היום. לא מילאתי כלום בפריוריטי.`);
    return;
  }

  const order = parsed.order || cfg.report.orderNumber;
  const summary = `${describeEntries(parsed.entries)}, הזמנה ${order}`;
  try {
    const shots = await withPriority(cfg, kapso, async (bot) => {
      await bot.login();
      await bot.openForm();
      await bot.report(wd.iso, parsed.entries, order, { dryRun: cfg.dryRun });
      return bot.shots;
    });
    if (cfg.dryRun) {
      await kapso.sendText(`🧪 מצב ניסיון (DRY_RUN): מילאתי ולא שמרתי – ${summary}. מצורף צילום מסך.`);
      await sendShots(kapso, shots.slice(-1));
    } else {
      await kapso.sendText(`${MARK.done} הדיווח ל-${formatDate(wd.iso, 'DD/MM')} מולא בפריוריטי: ${summary}`);
    }
    log('המילוי הסתיים.');
  } catch (err) {
    log('המילוי בפריוריטי נכשל:', err.message);
    await kapso.sendText(
      `${MARK.error} המילוי בפריוריטי נכשל: ${err.message.split('\n')[0]}\n` +
      'כדאי לבדוק בפריוריטי שלא נשמרה שורה חלקית. אחר כך שלח שוב את השעות כדי לנסות שוב.',
    );
    if (err.screenshot) await sendShots(kapso, [{ buf: err.screenshot, label: 'כך נראה המסך ברגע הכישלון' }]);
    process.exitCode = 1;
  }
}

async function calibrate(cfg, kapso) {
  await kapso.sendText('🔧 מצב כיול: נכנס לפריוריטי ושולח צילומי מסך. לא ממלא כלום.');
  try {
    const { labels, shots } = await withPriority(cfg, kapso, async (bot) => {
      const l = await bot.calibrate();
      return { labels: l, shots: bot.shots };
    });
    await sendShots(kapso, shots);
    await kapso.sendText(`🔧 כותרות שמצאתי במסך:\n${labels.join(' | ') || '(לא נמצאו)'}`);
  } catch (err) {
    await kapso.sendText(`🔧 הכיול נעצר: ${err.message.split('\n')[0]}`);
    if (err.screenshot) await sendShots(kapso, [{ buf: err.screenshot, label: 'המסך ברגע העצירה' }]);
    process.exitCode = 1;
  }
}

async function main() {
  const cfg = loadConfig();
  const kapso = new Kapso(cfg.kapso, cfg.myPhone);
  const mode = process.env.MODE || 'run';
  if (mode === 'calibrate') return calibrate(cfg, kapso);
  if (mode === 'ask') {
    const p = israelParts();
    return askQuestion(cfg, kapso, { iso: p.iso, weekday: p.weekday });
  }
  return run(cfg, kapso, { force: process.env.FORCE === 'true' });
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
