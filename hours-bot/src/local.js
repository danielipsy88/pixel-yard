// המחשב שלך: רץ כשהמחשב נדלק וכל שעה אחר כך.
// קורא מוואטסאפ (Kapso) את כל הימים שנקלטו (📝) ועוד לא מולאו (✅), וממלא אותם בפריוריטי.
//
//   npm run fill        – מילוי רגיל
//   npm run calibrate   – רק נכנס ומצלם את המסך לתיקייה debug, לא ממלא כלום
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadLocalConfig } from './config.js';
import { Kapso } from './kapso.js';
import { MARK, parseReceipt, parseFilled, filledText } from './messages.js';
import { PriorityBot } from './priority.js';
import { formatDate, israelParts } from './time.js';

const STATE_FILE = 'state.json';
const LOCK_FILE = path.join(os.tmpdir(), 'hours-bot.lock');
const log = (...a) => console.log(new Date().toLocaleString('he-IL'), ...a);

// ---------- מצב מקומי: גיבוי למקרה שהודעת ✅ לא נשלחה (למשל כי עברו 24 שעות מההודעה האחרונה שלך) ----------
function loadState() {
  try { return JSON.parse(fs.readFileSync(STATE_FILE, 'utf8')); } catch { return { filled: {} }; }
}
function markFilled(state, iso, result) {
  state.filled[iso] = { result, at: new Date().toISOString() };
  fs.writeFileSync(STATE_FILE, JSON.stringify(state, null, 2));
}

function acquireLock() {
  try {
    const st = fs.statSync(LOCK_FILE);
    if (Date.now() - st.mtimeMs < 30 * 60_000) return false; // ריצה אחרת באמצע
  } catch { /* אין נעילה */ }
  fs.writeFileSync(LOCK_FILE, String(process.pid));
  return true;
}
const releaseLock = () => fs.rmSync(LOCK_FILE, { force: true });

/** מחשב אילו ימים מחכים למילוי, לפי היסטוריית ההודעות. */
export function pendingDays(hist, state) {
  const latest = new Map(); // iso -> { at, receipt | null(דילוג) }
  const filledAt = new Map();
  for (const m of hist) {
    if (m.direction !== 'outbound') continue;
    const r = parseReceipt(m.body);
    if (r) latest.set(r.iso, { at: m.at, receipt: r });
    if (m.body.startsWith(MARK.skipped)) {
      const d = m.body.match(/(\d{2})\/(\d{2})\/(\d{2})/);
      if (d) latest.set(`20${d[3]}-${d[2]}-${d[1]}`, { at: m.at, receipt: null });
    }
    const f = parseFilled(m.body);
    if (f) filledAt.set(f, m.at);
  }
  return [...latest.entries()]
    .filter(([iso, v]) => v.receipt && !state.filled[iso] && !(filledAt.get(iso) > v.at))
    .map(([, v]) => v.receipt)
    .sort((a, b) => a.iso.localeCompare(b.iso));
}

async function notify(kapso, text, shot) {
  log(text);
  try {
    await kapso.sendText(text);
    if (shot) await kapso.sendImage(shot.buf, shot.label);
  } catch (err) {
    // מחוץ לחלון 24 השעות וואטסאפ לא מאפשר הודעה חופשית. זה בסדר: המצב נשמר מקומית.
    log('לא הצלחתי לשלוח הודעה בוואטסאפ:', err.message);
  }
}

async function fill(cfg, kapso) {
  const state = loadState();
  const since = new Date(Date.now() - cfg.lookbackDays * 86_400_000);
  const pending = pendingDays(await kapso.history(since), state);
  if (pending.length === 0) { log('אין ימים שמחכים למילוי.'); return; }
  log(`ימים למילוי: ${pending.map((p) => formatDate(p.iso)).join(', ')}`);

  const bot = new PriorityBot(cfg.priority);
  await bot.start();
  try {
    await bot.login();
    await bot.openForm();
    for (const day of pending) {
      const date = formatDate(day.iso);
      try {
        const res = await bot.reportDay(day.iso, day.entries, day.order, { dryRun: cfg.dryRun });
        if (cfg.dryRun) {
          await notify(kapso, `🧪 מצב ניסיון: ל-${date} לא נשמר כלום. הצילום בתיקייה debug.`, bot.shots.at(-1));
          continue;
        }
        markFilled(state, day.iso, res);
        await notify(kapso, res === 'filled'
          ? filledText(day.iso, day.entries, day.order)
          : `${MARK.filled} ל-${date} כבר היה דיווח בפריוריטי, לא נגעתי בו.`);
      } catch (err) {
        const shot = await bot.shot(`שגיאה ${day.iso}`).catch(() => null);
        await notify(kapso,
          `${MARK.error} המילוי בפריוריטי ל-${date} נכשל: ${err.message.split('\n')[0]}\n` +
          'אנסה שוב בהרצה הבאה. כדאי לבדוק בפריוריטי שלא נשארה שורה חלקית.',
          shot && { buf: shot, label: 'כך נראה המסך ברגע הכישלון' });
        process.exitCode = 1;
        break; // לא ממשיכים לימים הבאים כשמשהו לא תקין
      }
    }
  } catch (err) {
    const shot = await bot.shot('שגיאה').catch(() => null);
    await notify(kapso, `${MARK.error} לא הצלחתי להיכנס לפריוריטי: ${err.message.split('\n')[0]}`,
      shot && { buf: shot, label: 'המסך ברגע הכישלון' });
    process.exitCode = 1;
  } finally {
    await bot.stop();
  }
}

async function calibrate(cfg) {
  const bot = new PriorityBot({ ...cfg.priority, headless: false });
  await bot.start();
  try {
    const p = israelParts();
    const files = await bot.calibrate(p.iso);
    log('נשמרו קבצים בתיקייה debug:\n' + files.join('\n'));
  } catch (err) {
    await bot.shot('שגיאה בכיול').catch(() => {});
    log('הכיול נעצר:', err.message.split('\n')[0], '\nהצילומים בתיקייה debug');
    process.exitCode = 1;
  } finally {
    await bot.stop();
  }
}

async function main() {
  // מריצים מתוך תיקיית hours-bot, כדי שהקבצים (state.json, debug, פרופיל) יישמרו שם
  process.chdir(path.dirname(path.dirname(fileURLToPath(import.meta.url))));
  const cfg = loadLocalConfig();
  if (process.argv[2] === 'calibrate') return calibrate(cfg);
  if (!acquireLock()) { log('ריצה אחרת כבר פועלת.'); return; }
  try {
    await fill(cfg, new Kapso(cfg.kapso, cfg.myPhone));
  } finally {
    releaseLock();
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((err) => { console.error(err.message); process.exitCode = 1; });
}
