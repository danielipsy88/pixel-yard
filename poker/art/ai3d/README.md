# תמונה לתלת-ממד (חינמי, רץ מקומית על CPU)

1. `prep.py`: חותך את גיליון הסיבוב של Gemini לשלושה מבטים (חזית, צד, גב) ומסיר רקע (rembg, isnet).
2. `run.py`: מריץ Hunyuan3D-2mv turbo (Tencent, קוד פתוח) ובונה מהמבטים מודל תלת-ממד. לוקח בערך 5 דקות על CPU.
   דורש transformers==4.46.3, diffusers==0.31.0, huggingface_hub<0.27, ועוד תיקון dtype קטן ב-pipelines.py (latents ל-dtype של ה-VAE).
3. `paint.py` (בלנדר): מנקה שברים, מצפף את הרשת וצובע אותה מהמבטים, עם בדיקת הסתרה. אחר כך מרנדר.

רישיון: Tencent Hunyuan Community License. לא תקף באיחוד האירופי, בבריטניה ובדרום קוריאה.
