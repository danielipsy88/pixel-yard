// שכבה דקה מעל Kapso: שליחת הודעות וקריאת היסטוריה.
// המערכת "חסרת מצב": כדי לדעת אם כבר שאלנו היום / אם כבר מילאנו, היא קוראת את
// היסטוריית ההודעות ב-Kapso. לכן אין צורך במסד נתונים.
import { WhatsAppClient, buildTemplateSendPayload } from '@kapso/whatsapp-cloud-api';

// סימנים שבהם מתחילות ההודעות שהמערכת שולחת, כדי לזהות אותן בהיסטוריה
export const MARK = {
  done: '✅',      // דיווח מולא
  skipped: '👍',   // נרשם שלא עבדת
  error: '⚠️',     // משהו לא הסתדר, מחכה לתשובה מתוקנת
};

function tsMs(m) {
  const t = m.timestamp;
  if (!t) return 0;
  if (/^\d+$/.test(String(t))) {
    const n = Number(t);
    return n < 1e12 ? n * 1000 : n;
  }
  return Date.parse(t) || 0;
}

function bodyOf(m) {
  return m.text?.body ?? m.kapso?.content?.text?.body ?? '';
}

function directionOf(m, myPhone) {
  const d = m.kapso?.direction;
  if (d) return d;
  const from = String(m.from || '').replace(/\D/g, '');
  return from === myPhone ? 'inbound' : 'outbound';
}

export class Kapso {
  constructor(cfg, myPhone) {
    this.cfg = cfg;
    this.myPhone = myPhone;
    this.client = new WhatsAppClient({ baseUrl: cfg.baseUrl, kapsoApiKey: cfg.apiKey });
  }

  /** כל ההודעות בשיחה איתי מאז רגע מסוים, ממוינות מהישנה לחדשה. */
  async history(since) {
    const out = [];
    let after;
    for (let page = 0; page < 10; page++) {
      const res = await this.client.messages.query({
        phoneNumberId: this.cfg.phoneNumberId,
        since: since.toISOString(),
        limit: 100,
        after,
        fields: 'kapso(direction,content)',
      });
      out.push(...(res.data || []));
      after = res.paging?.cursors?.after;
      if (!after || !res.paging?.next) break;
    }
    return out
      .map((m) => ({
        id: m.id,
        at: tsMs(m),
        direction: directionOf(m, this.myPhone),
        type: m.type,
        templateName: m.template?.name,
        body: bodyOf(m),
        from: String(m.from || '').replace(/\D/g, ''),
        to: String(m.to || m.kapso?.phoneNumber || '').replace(/\D/g, ''),
      }))
      .filter((m) => (m.direction === 'inbound' ? m.from === this.myPhone || !m.from : true))
      .filter((m) => m.direction === 'inbound' || !m.to || m.to === this.myPhone)
      .sort((a, b) => a.at - b.at);
  }

  async sendQuestion(params) {
    const body = params.slice(0, this.cfg.templateParams).map((text) => ({ type: 'text', text }));
    return this.client.messages.sendTemplate({
      phoneNumberId: this.cfg.phoneNumberId,
      to: this.myPhone,
      template: buildTemplateSendPayload({
        name: this.cfg.templateName,
        language: this.cfg.templateLang,
        ...(body.length ? { body } : {}),
      }),
    });
  }

  async sendText(text) {
    return this.client.messages.sendText({
      phoneNumberId: this.cfg.phoneNumberId,
      to: this.myPhone,
      body: text,
    });
  }

  /** שולח צילום מסך (למשל כשהמילוי בפריוריטי נכשל), כדי שתראה מה קרה. */
  async sendImage(buffer, caption) {
    const blob = new Blob([buffer], { type: 'image/png' });
    const up = await this.client.media.upload({
      phoneNumberId: this.cfg.phoneNumberId,
      type: 'image',
      file: blob,
      fileName: 'priority.png',
    });
    return this.client.messages.sendImage({
      phoneNumberId: this.cfg.phoneNumberId,
      to: this.myPhone,
      image: { id: up.id, caption },
    });
  }
}
