import os, asyncio, logging, secrets, tempfile
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, Update, FSInputFile
from aiogram.filters import CommandStart
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from video_editor import process_video

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("video-bot")

TOKEN = os.environ["BOT_TOKEN"]
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "change-this-secret")
PUBLIC_URL = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
MAX_MB = int(os.environ.get("MAX_UPLOAD_MB", "19"))

bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())

class EditFlow(StatesGroup):
    waiting_video = State()
    waiting_music = State()
    waiting_logo = State()

@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🎬 <b>AI Video Editor</b>\n\n"
        "Videongizni yuboring. Men uni 9:16 formatga moslayman, "
        "nutqni aniqlab subtitr qo‘shaman va xohlasangiz musiqa/logo joylayman.\n\n"
        "Video yuborish uchun pastdagi tugma shart emas — videoni shu yerga jo‘nating."
    )
    await state.set_state(EditFlow.waiting_video)

async def download_telegram_file(file_id: str, suffix: str) -> str:
    f = await bot.get_file(file_id)
    path = tempfile.mktemp(suffix=suffix)
    await bot.download_file(f.file_path, destination=path)
    return path

@dp.message(EditFlow.waiting_video, F.video)
async def got_video(message: Message, state: FSMContext):
    if message.video.file_size and message.video.file_size > MAX_MB * 1024 * 1024:
        await message.answer(f"Video {MAX_MB} MB dan kichik bo‘lishi kerak.")
        return
    await message.answer("⏳ Video qabul qilindi. Montaj boshlanmoqda...")
    video_path = await download_telegram_file(message.video.file_id, ".mp4")
    out_path = tempfile.mktemp(suffix="_edited.mp4")
    try:
        await asyncio.to_thread(process_video, video_path, out_path, None, None)
        await message.answer_video(FSInputFile(out_path), caption="✅ Tayyor! 9:16 formatdagi video.")
    except Exception as e:
        log.exception("Video processing failed")
        await message.answer("❌ Montajda xatolik yuz berdi. Qisqaroq video bilan qayta urinib ko‘ring.")
    finally:
        for p in (video_path, out_path):
            try: os.remove(p)
            except OSError: pass
    await state.set_state(EditFlow.waiting_video)

@dp.message(EditFlow.waiting_video, F.document)
async def document_video(message: Message, state: FSMContext):
    doc = message.document
    if not (doc.mime_type or "").startswith("video/"):
        await message.answer("Iltimos, video fayl yuboring.")
        return
    if doc.file_size and doc.file_size > MAX_MB * 1024 * 1024:
        await message.answer(f"Video {MAX_MB} MB dan kichik bo‘lishi kerak.")
        return
    await message.answer("⏳ Video qabul qilindi. Montaj boshlanmoqda...")
    video_path = await download_telegram_file(doc.file_id, ".mp4")
    out_path = tempfile.mktemp(suffix="_edited.mp4")
    try:
        await asyncio.to_thread(process_video, video_path, out_path, None, None)
        await message.answer_video(FSInputFile(out_path), caption="✅ Tayyor!")
    except Exception:
        log.exception("Video processing failed")
        await message.answer("❌ Montajda xatolik. Boshqa video yuborib ko‘ring.")
    finally:
        for p in (video_path, out_path):
            try: os.remove(p)
            except OSError: pass

@dp.message()
async def fallback(message: Message):
    await message.answer("Boshlash uchun /start bosing, keyin video yuboring.")

@asynccontextmanager
async def lifespan(app: FastAPI):
    if not PUBLIC_URL:
        log.warning("RENDER_EXTERNAL_URL is not set; webhook not registered")
    else:
        await bot.set_webhook(f"{PUBLIC_URL}/webhook", secret_token=WEBHOOK_SECRET, drop_pending_updates=True)
        log.info("Webhook registered")
    yield
    await bot.delete_webhook()
    await bot.session.close()

app = FastAPI(lifespan=lifespan)

@app.get("/")
async def home():
    return {"status": "running", "bot": "AI Video Editor"}

@app.post("/webhook")
async def webhook(request: Request):
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Forbidden")
    data = await request.json()
    update = Update.model_validate(data, context={"bot": bot})
    await dp.feed_update(bot, update)
    return {"ok": True}
