// מילוי דיווח שעות בפריוריטי Web באמצעות דפדפן אוטומטי (Playwright).
//
// ⚠️ זה החלק השביר במערכת: הוא תלוי באיך שהמסך שלך נראה. כל השמות (שם המסך,
// כותרות השדות) מוגדרים במשתני סביבה, ויש מצב "כיול" ששולח לך צילומי מסך
// לוואטסאפ בכל שלב, כדי לכוונן בלי מחשב.
import { chromium } from 'playwright';
import { formatDate } from './time.js';

const STEP_TIMEOUT = 30_000;

function xpathText(text) {
  // מחרוזת XPath בטוחה גם לטקסט עם גרשיים
  if (!text.includes("'")) return `'${text}'`;
  return `concat('${text.split("'").join(`', "'", '`)}')`;
}

export class PriorityBot {
  constructor(cfg, { onScreenshot } = {}) {
    this.cfg = cfg;
    this.onScreenshot = onScreenshot || (async () => {});
    this.shots = [];
  }

  async start() {
    this.browser = await chromium.launch(
      process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {},
    );
    this.context = await this.browser.newContext({
      locale: 'he-IL',
      timezoneId: 'Asia/Jerusalem',
      viewport: { width: 1440, height: 900 },
    });
    this.page = await this.context.newPage();
    this.page.setDefaultTimeout(STEP_TIMEOUT);
  }

  async stop() {
    await this.browser?.close();
  }

  async shot(label) {
    const buf = await this.page.screenshot({ fullPage: false });
    this.shots.push({ label, buf });
    return buf;
  }

  // ---------- כניסה ----------
  async login() {
    const { page } = this;
    await page.goto(this.cfg.url, { waitUntil: 'domcontentloaded' });
    const pass = page.locator('input[type="password"]').first();
    await pass.waitFor({ state: 'visible' });
    // שדה שם המשתמש = שדה הטקסט הגלוי הראשון לפני שדה הסיסמה
    const user = page.locator('input:not([type="password"]):not([type="hidden"]):not([type="checkbox"])').first();
    await user.fill(this.cfg.username);
    await pass.fill(this.cfg.password);
    await pass.press('Enter');

    // מחכים שמסך הכניסה ייעלם
    await page.waitForFunction(() => !document.querySelector('input[type="password"]'), null, { timeout: 60_000 })
      .catch(async () => {
        throw new Error('הכניסה לפריוריטי לא הצליחה (סיסמה שגויה, אימות דו-שלבי או מסך כניסה לא מוכר)');
      });
    await page.waitForLoadState('networkidle').catch(() => {});

    if (this.cfg.company) await this.chooseCompany(this.cfg.company);
  }

  async chooseCompany(company) {
    const el = this.page.getByText(company, { exact: true }).first();
    if (await el.isVisible().catch(() => false)) {
      await el.click();
      await this.page.waitForLoadState('networkidle').catch(() => {});
    }
  }

  // ---------- פתיחת המסך ----------
  async openForm() {
    const { page } = this;
    const name = this.cfg.formName;
    // בפריוריטי Web יש שדה חיפוש בתפריט. מנסים כמה מועמדים נפוצים.
    const candidates = [
      page.getByPlaceholder(/חיפוש|חפש|Search/i).first(),
      page.locator('input[type="search"]').first(),
    ];
    let search = null;
    for (const c of candidates) {
      if (await c.isVisible().catch(() => false)) { search = c; break; }
    }
    if (!search) throw new Error('לא מצאתי את שדה החיפוש בתפריט של פריוריטי');
    await search.fill(name);
    await page.waitForTimeout(1500);
    const hit = page.getByText(name, { exact: true });
    // התוצאה הראשונה שאינה שדה החיפוש עצמו
    await hit.last().click();
    await page.waitForLoadState('networkidle').catch(() => {});
    await page.waitForTimeout(2500);
  }

  // ---------- מילוי שדות ----------
  /** מאתר שדה קלט לפי הכותרת שלו במסך. */
  fieldByLabel(label) {
    const t = xpathText(label);
    return this.page.locator(
      `xpath=(//*[normalize-space(text())=${t}]/following::input[not(@type="hidden")][1]` +
      ` | //input[@aria-label=${t} or @title=${t}])[1]`,
    );
  }

  async fill(label, value) {
    if (!label || value === undefined || value === null || value === '') return;
    const input = this.fieldByLabel(label);
    await input.waitFor({ state: 'visible' }).catch(() => {
      throw new Error(`לא מצאתי במסך את השדה "${label}"`);
    });
    await input.click();
    await input.fill('');
    await input.type(String(value), { delay: 30 });
    await input.press('Tab'); // פריוריטי מאמת שדה כשיוצאים ממנו
    await this.page.waitForTimeout(700);
    await this.throwIfPriorityError(`שדה "${label}"`);
  }

  /** פריוריטי מציג שגיאות בחלון קופץ. אם יש כזה – זורקים שגיאה עם הטקסט שלו. */
  async throwIfPriorityError(context) {
    const dialog = this.page.locator('[role="alertdialog"], [role="dialog"]').filter({ hasText: /.+/ }).last();
    if (await dialog.isVisible().catch(() => false)) {
      const text = (await dialog.innerText().catch(() => '')).trim().slice(0, 300);
      if (/שגיאה|error|לא תקין|חובה|אינו קיים|לא קיים/i.test(text)) {
        throw new Error(`פריוריטי החזיר שגיאה (${context}): ${text}`);
      }
    }
  }

  async newRecord() {
    // פריוריטי Web: רשומה חדשה. מנסים כפתור, ואם אין – קיצור מקלדת.
    const btn = this.page.locator('[title*="רשומה חדשה"], [title*="New Record"], [aria-label*="רשומה חדשה"]').first();
    if (await btn.isVisible().catch(() => false)) await btn.click();
    else await this.page.keyboard.press('F6');
    await this.page.waitForTimeout(1000);
  }

  async save() {
    const btn = this.page.locator('[title*="שמירה"], [title*="שמור"], [title*="Save"], [aria-label*="שמור"]').first();
    if (await btn.isVisible().catch(() => false)) await btn.click();
    else await this.page.keyboard.press('Control+S');
    await this.page.waitForTimeout(2000);
    await this.throwIfPriorityError('שמירה');
  }

  /**
   * ממלא את כל השורות של יום אחד.
   * @param {string} isoDate
   * @param {Array} entries
   * @param {string} order
   * @param {{dryRun?: boolean}} opts
   */
  async report(isoDate, entries, order, { dryRun = false } = {}) {
    const c = this.cfg.columns;
    for (const e of entries) {
      await this.newRecord();
      await this.fill(c.date, formatDate(isoDate, this.cfg.dateFormat));
      await this.fill(c.order, order);
      if (e.from) {
        await this.fill(c.from, e.from);
        await this.fill(c.to, e.to);
      } else {
        await this.fill(c.total, e.total);
      }
      await this.fill(c.location, this.cfg.locationValues[e.location]);
      if (dryRun) {
        await this.shot('מצב ניסיון: השדות מולאו ולא נשמרו');
      } else {
        await this.save();
      }
    }
    await this.shot(dryRun ? 'מצב ניסיון – לא נשמר' : 'אחרי השמירה');
  }

  /** מצב כיול: נכנס, פותח את המסך ומצלם כל שלב. לא ממלא ולא שומר. */
  async calibrate() {
    await this.page.goto(this.cfg.url, { waitUntil: 'domcontentloaded' });
    await this.shot('1. מסך הכניסה');
    await this.login();
    await this.shot('2. אחרי הכניסה');
    await this.openForm();
    await this.shot(`3. המסך "${this.cfg.formName}"`);
    const labels = await this.page.locator('label, th, [role="columnheader"]').allInnerTexts().catch(() => []);
    return [...new Set(labels.map((s) => s.trim()).filter(Boolean))].slice(0, 60);
  }
}
