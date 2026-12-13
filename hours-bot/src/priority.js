// מילוי דיווח שעות בפריוריטי Web, במסך "משטח דווח שעות לפרוייקט".
// רץ על המחשב שלך (לא בענן), עם הדפדפן שמותקן אצלך ופרופיל קבוע משלו.
//
// במסך יש שתי טבלאות:
//   למעלה – שורה לכל תאריך. בוחרים את השורה של היום.
//   למטה  – "דווח שעות לפרוייקט". מוסיפים שורה: משעה, עד שעה, הזמנה, מקום ביצוע העבודה.
//
// הקוד מאתר עמודות לפי הכותרת שלהן ולוחץ על התא שמתחתיה, כך שהוא לא תלוי
// במבנה הפנימי של הדף. אם משהו לא מסתדר, הרץ "npm run calibrate" ושלח את הצילומים.
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright';
import { formatDate } from './time.js';

const STEP_TIMEOUT = 30_000;
const DEBUG_DIR = 'debug';

export class PriorityBot {
  constructor(cfg) {
    this.cfg = cfg;
    this.shots = [];
  }

  async start() {
    const opts = {
      headless: this.cfg.headless,
      locale: 'he-IL',
      timezoneId: 'Asia/Jerusalem',
      viewport: { width: 1500, height: 950 },
      ...(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {}),
    };
    try {
      this.context = await chromium.launchPersistentContext(this.cfg.profileDir, {
        ...opts, ...(this.cfg.channel ? { channel: this.cfg.channel } : {}),
      });
    } catch (err) {
      if (!this.cfg.channel) throw err;
      // אין Chrome/Edge מותקן – משתמשים בדפדפן של Playwright
      this.context = await chromium.launchPersistentContext(this.cfg.profileDir, opts);
    }
    this.page = this.context.pages()[0] || await this.context.newPage();
    this.page.setDefaultTimeout(STEP_TIMEOUT);
  }

  async stop() {
    await this.context?.close();
  }

  async shot(label) {
    fs.mkdirSync(DEBUG_DIR, { recursive: true });
    const file = path.join(DEBUG_DIR, `${Date.now()}-${label.replace(/[^\p{L}\d]+/gu, '_')}.png`);
    const buf = await this.page.screenshot({ path: file });
    this.shots.push({ label, buf, file });
    return buf;
  }

  async settle(ms = 800) {
    await this.page.waitForLoadState('networkidle', { timeout: 10_000 }).catch(() => {});
    await this.page.waitForTimeout(ms);
  }

  // ---------- כניסה ----------
  async login() {
    const { page } = this;
    await page.goto(this.cfg.url, { waitUntil: 'domcontentloaded' });
    await this.settle(1500);

    if (await page.getByText(/you have been blocked/i).isVisible().catch(() => false)) {
      throw new Error('Cloudflare של החברה חסם את הגישה גם מהמחשב הזה');
    }

    const pass = page.locator('input[type="password"]').first();
    const loggedIn = page.getByPlaceholder(/חיפוש לקוחות/).first();
    await Promise.race([
      pass.waitFor({ state: 'visible', timeout: 45_000 }),
      loggedIn.waitFor({ state: 'visible', timeout: 45_000 }),
    ]).catch(() => {});

    if (await pass.isVisible().catch(() => false)) {
      const user = page.locator('input:not([type="password"]):not([type="hidden"]):not([type="checkbox"])').first();
      await user.fill(this.cfg.username);
      await pass.fill(this.cfg.password);
      await pass.press('Enter');
    }

    await loggedIn.waitFor({ state: 'visible', timeout: 90_000 }).catch(() => {
      throw new Error('הכניסה לפריוריטי לא הצליחה (סיסמה שגויה, אימות דו-שלבי או מסך לא מוכר)');
    });
    await this.settle();
  }

  // ---------- פתיחת המסך ----------
  async openForm() {
    const { page } = this;
    const name = this.cfg.formName;
    // במסך הבית יש קיצור / "בשימוש לאחרונה" עם שם המסך
    const shortcut = page.getByText(name, { exact: true }).first();
    if (await shortcut.isVisible().catch(() => false)) {
      await shortcut.click();
    } else {
      const search = page.getByPlaceholder(/חיפוש לקוחות/).first();
      await search.fill(name);
      await this.settle(1500);
      await page.getByText(name, { exact: true }).last().click();
    }
    // המסך נפתח כשהכותרת של הטבלה התחתונה מופיעה
    await page.getByText('דווח שעות לפרוייקט', { exact: true }).first()
      .waitFor({ state: 'visible', timeout: 60_000 })
      .catch(() => { throw new Error(`המסך "${name}" לא נפתח`); });
    await this.settle(1500);
  }

  // ---------- טבלה עליונה: בחירת התאריך ----------
  async selectDate(isoDate) {
    const { page } = this;
    const d = formatDate(isoDate, this.cfg.dateFormat);
    const cell = page.getByText(d, { exact: true }).first();
    if (await cell.isVisible().catch(() => false)) {
      await cell.click();
    } else {
      // התא הפעיל מוצג כשדה קלט ולא כטקסט
      const input = page.locator(`input[value="${d}"]`).first();
      if (!(await input.isVisible().catch(() => false))) {
        throw new Error(`לא מצאתי בטבלה העליונה שורה לתאריך ${d} (אולי הוא מחוץ לחודש שמוצג)`);
      }
      await input.click();
    }
    await this.settle(1500);
  }

  // ---------- טבלה תחתונה ----------
  /** מיקום הכותרת של עמודה בטבלה התחתונה (מתחת לכותרת "דווח שעות לפרוייקט"). */
  async columnHeader(label) {
    const tab = await this.page.getByText('דווח שעות לפרוייקט', { exact: true }).first().boundingBox();
    const all = this.page.getByText(label, { exact: true });
    const n = await all.count();
    for (let i = 0; i < n; i++) {
      const box = await all.nth(i).boundingBox();
      if (box && tab && box.y > tab.y) return box;
    }
    throw new Error(`לא מצאתי בטבלה התחתונה את העמודה "${label}"`);
  }

  /** קורא את הטקסט שבתא שנמצא בנקודה (x,y) על המסך. */
  async textAt(x, y) {
    return this.page.evaluate(([px, py]) => {
      const el = document.elementFromPoint(px, py);
      if (!el) return null;
      const input = el.closest('input,textarea') || el.querySelector?.('input,textarea');
      return ((input && input.value) || el.innerText || '').trim();
    }, [x, y]);
  }

  /** כל השורות בטבלה התחתונה, לפי עמודת "משעה": [{ y, text }]. השורה הריקה הראשונה מסיימת. */
  async lowerRows() {
    const fromHdr = await this.columnHeader(this.cfg.columns.from);
    const x = fromHdr.x + fromHdr.width / 2;
    const rows = await this.page.evaluate(([px, startY]) => {
      const out = [];
      let y = startY;
      for (let i = 0; i < 40 && y < window.innerHeight - 5; i++) {
        const el = document.elementFromPoint(px, y);
        if (!el) break;
        const cell = el.closest('td,[role="gridcell"],[role="cell"]') || el;
        const r = cell.getBoundingClientRect();
        const input = cell.querySelector?.('input,textarea') || el.closest('input,textarea');
        const text = ((input && input.value) || cell.innerText || '').trim();
        const h = Math.max(r.height, 12);
        out.push({ y: r.top + h / 2, text });
        if (!text) break;
        y = r.top + h + 2;
      }
      return out;
    }, [x, fromHdr.y + fromHdr.height + 4]);
    return { x, rows };
  }

  async throwIfPriorityError(context) {
    const dialog = this.page.locator('[role="alertdialog"], [role="dialog"]').filter({ hasText: /.+/ }).last();
    if (await dialog.isVisible().catch(() => false)) {
      const text = (await dialog.innerText().catch(() => '')).trim().slice(0, 300);
      if (text) throw new Error(`פריוריטי הציג הודעה (${context}): ${text}`);
    }
  }

  async typeInto(label, y, value) {
    const hdr = await this.columnHeader(label);
    await this.page.mouse.click(hdr.x + hdr.width / 2, y);
    await this.page.waitForTimeout(400);
    await this.page.keyboard.press('Control+A');
    await this.page.keyboard.type(String(value), { delay: 40 });
    await this.page.keyboard.press('Tab'); // פריוריטי מאמת את השדה ביציאה ממנו
    await this.settle(900);
    await this.throwIfPriorityError(`עמודה "${label}"`);
  }

  /**
   * ממלא יום אחד.
   * מחזיר 'filled' | 'already' (כבר היו שורות לאותו יום – לא נוגעים, כדי לא ליצור כפילויות).
   */
  async reportDay(isoDate, entries, order, { dryRun = false } = {}) {
    const c = this.cfg.columns;
    await this.selectDate(isoDate);

    const before = await this.lowerRows();
    const existing = before.rows.filter((r) => r.text);
    if (existing.length > 0) {
      await this.shot(`כבר קיים דיווח ${isoDate}`);
      return 'already';
    }

    for (const e of entries) {
      if (!e.from) throw new Error('במסך הזה צריך שעת התחלה ושעת סיום, לא סה"כ שעות');
      const { rows } = await this.lowerRows();
      const target = rows.find((r) => !r.text);
      if (!target) throw new Error('לא מצאתי שורה ריקה בטבלה התחתונה');

      if (dryRun) {
        await this.page.mouse.move(before.x, target.y);
        await this.shot(`ניסיון ${isoDate} - כאן הייתי ממלא`);
        continue;
      }
      await this.typeInto(c.from, target.y, e.from);
      await this.typeInto(c.to, target.y, e.to);
      await this.typeInto(c.order, target.y, order);
      await this.typeInto(c.location, target.y, this.cfg.locationValues[e.location]);
      // שמירה: יציאה מהשורה שומרת אותה בפריוריטי. לוחצים שוב על התאריך בטבלה העליונה.
      await this.selectDate(isoDate);
      await this.throwIfPriorityError('שמירה');
    }

    if (!dryRun) {
      const after = await this.lowerRows();
      const saved = after.rows.filter((r) => r.text);
      if (saved.length < entries.length) {
        throw new Error('אחרי המילוי לא רואים את השורות בטבלה. ייתכן שהשמירה לא עברה');
      }
      await this.shot(`מולא ${isoDate}`);
    }
    return 'filled';
  }

  /** כיול: נכנס, פותח את המסך, שומר צילומים ואת ה-HTML לתיקייה debug. לא ממלא כלום. */
  async calibrate(sampleIso) {
    await this.login();
    await this.shot('1 אחרי הכניסה');
    await this.openForm();
    await this.shot('2 המסך');
    if (sampleIso) {
      await this.selectDate(sampleIso).catch(() => {});
      await this.shot('3 אחרי בחירת תאריך');
      const { rows } = await this.lowerRows().catch(() => ({ rows: [] }));
      console.log('שורות בטבלה התחתונה:', rows);
    }
    fs.writeFileSync(path.join(DEBUG_DIR, 'page.html'), await this.page.content());
    return this.shots.map((s) => s.file);
  }
}
