# AI Video Editor Telegram Bot

## Render sozlamalari
1. ZIP ichidagi barcha fayllarni GitHub repository ildiziga yuklang (papka ichiga joylamang).
2. Render'da **New > Web Service** orqali repository'ni ulang.
3. Runtime Docker bo'lsin. `render.yaml` Blueprint sifatida ishlatilsa, kerakli muhit o'zgaruvchilarini kiriting.
4. `BOT_TOKEN` va `GROQ_API_KEY` ni Render Environment bo'limida kiriting.
5. Deploy tugagach `https://SIZNING-SERVISINGIZ.onrender.com/` manzilida `{"status":"running"...}` chiqishi kerak.
6. Telegram botga `/start` yuboring va 19 MB dan kichik video yuboring.

## Muhim
- Bu boshlang'ich ishlaydigan versiya: videoni 9:16 formatga moslaydi va Groq Whisper orqali nutqni aniqlasa subtitr qo'shadi.
- Render Free uzoq video montajida vaqt/xotira cheklovlariga duch kelishi mumkin.
- API tokenlarini GitHub'ga yoki chatga joylamang; faqat Render Environment'da saqlang.
