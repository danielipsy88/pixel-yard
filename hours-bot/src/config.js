// כל ההגדרות מגיעות ממשתני סביבה. אין סיסמאות בקוד.
// בענן: GitHub Secrets / Variables.  במחשב: קובץ .env בתיקייה hours-bot (לא עולה לגיט).

function req(name) {
  const v = process.env[name];
  if (!v || !v.trim()) throw new Error(`חסרה הגדרה: ${name}`);
  return v.trim();
}
function opt(name, fallback) {
  const v = process.env[name];
  return v && v.trim() ? v.trim() : fallback;
}

/** מה שצריך גם לענן וגם למחשב: וואטסאפ דרך Kapso. */
export function loadKapsoConfig() {
  return {
    kapso: {
      apiKey: req('KAPSO_API_KEY'),
      baseUrl: opt('KAPSO_BASE_URL', 'https://api.kapso.ai/meta/whatsapp'),
      phoneNumberId: req('KAPSO_PHONE_NUMBER_ID'),
      templateName: opt('KAPSO_TEMPLATE_NAME', 'daily_hours'),
      templateLang: opt('KAPSO_TEMPLATE_LANG', 'he'),
      // כמה פרמטרים יש בגוף התבנית: 0 = בלי, 1 = {{1}} יום, 2 = {{1}} יום + {{2}} מספר הזמנה
      templateParams: Number(opt('KAPSO_TEMPLATE_PARAMS', '2')),
    },
    // המספר שלך בוואטסאפ, בפורמט בינלאומי בלי + (למשל 972501234567)
    myPhone: req('MY_PHONE').replace(/\D/g, ''),
  };
}

/** ענן: שאלה יומית וקליטת תשובות. */
export function loadCloudConfig() {
  return {
    ...loadKapsoConfig(),
    report: {
      orderNumber: req('ORDER_NUMBER'),
      defaultLocation: opt('DEFAULT_LOCATION', '') || null, // home / office / ריק = חובה לציין
      startHour: Number(opt('ASK_HOUR', '19')),
    },
  };
}

/** מחשב: מילוי בפריוריטי. */
export function loadLocalConfig() {
  return {
    ...loadKapsoConfig(),
    dryRun: opt('DRY_RUN', 'false') === 'true',
    lookbackDays: Number(opt('LOOKBACK_DAYS', '21')),
    priority: {
      url: opt('PRIORITY_URL', 'https://priority.aman.co.il/'),
      username: req('PRIORITY_USER'),
      password: req('PRIORITY_PASSWORD'),
      formName: opt('PRIORITY_FORM', 'משטח דווח שעות לפרוייקט'),
      dateFormat: opt('PRIORITY_DATE_FORMAT', 'DD/MM/YY'),
      // כותרות העמודות בטבלה התחתונה ("דווח שעות לפרוייקט"), בדיוק כמו במסך
      columns: {
        from: opt('PRIORITY_COL_FROM', 'משעה'),
        to: opt('PRIORITY_COL_TO', 'עד שעה'),
        order: opt('PRIORITY_COL_ORDER', 'הזמנה'),
        location: opt('PRIORITY_COL_LOCATION', 'מקום ביצוע העבודה'),
      },
      // הערך שנכתב בעמודה "מקום ביצוע העבודה"
      locationValues: {
        home: opt('PRIORITY_LOCATION_HOME', 'Home'),
        office: opt('PRIORITY_LOCATION_OFFICE', 'Main Offices'),
      },
      // headless=false: חלון הדפדפן נראה בזמן המילוי (מומלץ בהתחלה)
      headless: opt('HEADLESS', 'false') === 'true',
      // דפדפן מותקן במחשב: chrome / msedge. ריק = הדפדפן של Playwright
      channel: opt('BROWSER_CHANNEL', 'chrome'),
      profileDir: opt('BROWSER_PROFILE_DIR', '.browser-profile'),
    },
  };
}
