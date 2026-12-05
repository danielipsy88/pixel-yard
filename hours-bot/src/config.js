// כל ההגדרות מגיעות ממשתני סביבה (GitHub Secrets / Variables). אין סיסמאות בקוד.

function req(name) {
  const v = process.env[name];
  if (!v || !v.trim()) throw new Error(`חסר משתנה סביבה: ${name}`);
  return v.trim();
}
function opt(name, fallback) {
  const v = process.env[name];
  return v && v.trim() ? v.trim() : fallback;
}

export function loadConfig() {
  return {
    dryRun: opt('DRY_RUN', 'false') === 'true',

    kapso: {
      apiKey: req('KAPSO_API_KEY'),
      baseUrl: opt('KAPSO_BASE_URL', 'https://api.kapso.ai/meta/whatsapp'),
      phoneNumberId: req('KAPSO_PHONE_NUMBER_ID'),
      templateName: opt('KAPSO_TEMPLATE_NAME', 'daily_hours'),
      templateLang: opt('KAPSO_TEMPLATE_LANG', 'he'),
      // כמה פרמטרים יש בגוף התבנית: 0 = בלי, 1 = {{1}} תאריך, 2 = {{1}} תאריך + {{2}} מספר הזמנה
      templateParams: Number(opt('KAPSO_TEMPLATE_PARAMS', '2')),
    },

    // המספר שלך בוואטסאפ, בפורמט בינלאומי בלי + (למשל 972501234567)
    myPhone: req('MY_PHONE').replace(/\D/g, ''),

    report: {
      orderNumber: req('ORDER_NUMBER'),
      defaultLocation: opt('DEFAULT_LOCATION', '') || null, // home / office / ריק = חובה לציין
      startHour: Number(opt('ASK_HOUR', '19')),
    },

    priority: {
      url: req('PRIORITY_URL'),
      username: req('PRIORITY_USER'),
      password: req('PRIORITY_PASSWORD'),
      company: opt('PRIORITY_COMPANY', ''),
      // שם המסך כפי שמקלידים אותו בחיפוש התפריט בפריוריטי
      formName: opt('PRIORITY_FORM', 'דיווח שעות'),
      dateFormat: opt('PRIORITY_DATE_FORMAT', 'DD/MM/YY'),
      // כותרות העמודות במסך (בדיוק כפי שהן מופיעות). עמודה ריקה = לא ממלאים.
      columns: {
        date: opt('PRIORITY_COL_DATE', 'תאריך'),
        from: opt('PRIORITY_COL_FROM', 'משעה'),
        to: opt('PRIORITY_COL_TO', 'עד שעה'),
        total: opt('PRIORITY_COL_TOTAL', ''),
        order: opt('PRIORITY_COL_ORDER', 'הזמנה'),
        location: opt('PRIORITY_COL_LOCATION', 'מיקום עבודה'),
      },
      // הערך שנכתב בשדה המיקום
      locationValues: {
        home: opt('PRIORITY_LOCATION_HOME', 'בית'),
        office: opt('PRIORITY_LOCATION_OFFICE', 'משרד'),
      },
    },
  };
}
