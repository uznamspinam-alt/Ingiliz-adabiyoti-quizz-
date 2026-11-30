# Ingliz adabiyoti tarixi — Telegram Quiz Bot

Ushbu Telegram bot `"Kahoot_testlar_15_mavzu (1).xlsx"` faylidagi **15 ta mavzu** va **192 ta savol** asosida yaratilgan.

## Imkoniyatlari
- 📚 **15 ta alohida mavzu** bo'yicha test ishlash (1-mavzuda 10 ta, 2–15-mavzularda 13 tadan savol).
- 🎲 **Aralash test** — barcha mavzulardan tasodifiy 20 ta savol.
- 🏆 **To'liq imtihon** — barcha 192 ta savol ketma-ket yoki aralashtirilgan holda.
- ⏱ **20 soniyalik taymer** — Telegram'ning asl **Quiz Poll** viktorina rejimida ishlaydi (vaqt tugasa avtomatik keyingi savolga o'tadi).
- 📊 Yakuniy natija, foiz va baholash tizimi.

## Ishga tushirish qo'llanmasi

1. **Telegramda bot ochish:**
   - Telegram'da `@BotFather` ga kiring.
   - `/newbot` buyrug'ini yuboring, botga nom va username bering.
   - Berilgan **API Token** ni nusxalab oling.

2. **Kutubxonalarni o'rnatish (Python 3.10+):**
   ```bash
   pip install -r requirements.txt
   ```

3. **Tokenni kiritish:**
   - `.env.example` faylidan nusxa olib `.env` nomli fayl yarating.
   - Ichiga o'z tokeningizni yozing:
     ```env
     BOT_TOKEN=SIZNING_TELEGRAM_BOT_TOKENINGIZ
     ```

4. **Botni ishga tushirish:**
   ```bash
   python bot.py
   ```
