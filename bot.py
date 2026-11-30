import asyncio
import json
import logging
import os
import random
from pathlib import Path
from typing import Dict, Any

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import PollType
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    PollAnswer,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

# .env faylidan BOT_TOKEN ni yuklash
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Savollarni yuklash
DATA_PATH = Path(__file__).parent / "questions.json"
with open(DATA_PATH, "r", encoding="utf-8") as f:
    TOPICS = json.load(f)

TOPICS_BY_ID = {t["id"]: t for t in TOPICS}

# Foydalanuvchilar sessiyalarini saqlash (xotirada)
# user_id -> dict(topic_title, questions, current_idx, score, answers, active_poll_id, chat_id, timeout_task)
USER_SESSIONS: Dict[int, Dict[str, Any]] = {}
# poll_id -> user_id
POLL_TO_USER: Dict[str, int] = {}

router = Router()


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for topic in TOPICS:
        q_count = len(topic["questions"])
        builder.button(
            text=f"📚 {topic['short_title']} ({q_count} ta)",
            callback_data=f"topic_{topic['id']}",
        )
    builder.adjust(2)
    builder.row(
        InlineKeyboardButton(
            text="🎲 Aralash test (20 ta tasodifiy savol)",
            callback_data="topic_random_20",
        )
    )
    builder.row(
        InlineKeyboardButton(
            text="🏆 Barcha 192 ta savoldan imtihon",
            callback_data="topic_all",
        )
    )
    return builder.as_markup()


def get_topic_start_keyboard(topic_key: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="▶️ Testni boshlash", callback_data=f"start_{topic_key}")
    builder.button(text="🔀 Savollarni aralashtirib boshlash", callback_data=f"shuffle_{topic_key}")
    builder.button(text="⬅️ Mavzular ro'yxati", callback_data="back_to_menu")
    builder.adjust(1)
    return builder.as_markup()


@router.message(CommandStart())
async def cmd_start(message: Message):
    user_id = message.from_user.id
    await cancel_user_session(user_id)

    welcome_text = (
        f"👋 Assalomu alaykum, <b>{message.from_user.full_name}</b>!\n\n"
        "📖 <b>"Ingliz adabiyoti tarixi"</b> fanidan 15 ta mavzu bo'yicha "
        "<b>192 ta</b> test savolidan iborat viktorina botiga xush kelibsiz!\n\n"
        "⏱ Har bir savol uchun <b>20 soniya</b> vaqt beriladi.\n"
        "👇 Quyidagi mavzulardan birini tanlang:"
    )
    await message.answer(welcome_text, reply_markup=get_main_menu_keyboard(), parse_mode="HTML")


@router.message(Command("stop"))
async def cmd_stop(message: Message):
    user_id = message.from_user.id
    if user_id in USER_SESSIONS:
        await cancel_user_session(user_id)
        await message.answer(
            "🛑 Joriy test to'xtatildi. Yangi mavzu tanlashingiz mumkin:",
            reply_markup=get_main_menu_keyboard(),
        )
    else:
        await message.answer(
            "Hozirda faol test yo'q. Mavzu tanlang:",
            reply_markup=get_main_menu_keyboard(),
        )


@router.callback_query(F.data == "back_to_menu")
async def cb_back_to_menu(callback: CallbackQuery):
    await cancel_user_session(callback.from_user.id)
    await callback.message.edit_text(
        "👇 Quyidagi mavzulardan birini tanlang:",
        reply_markup=get_main_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("topic_"))
async def cb_select_topic(callback: CallbackQuery):
    topic_key = callback.data.replace("topic_", "")

    if topic_key == "random_20":
        title = "🎲 Aralash test (15 ta mavzudan 20 ta tasodifiy savol)"
        count = 20
    elif topic_key == "all":
        title = "🏆 To'liq imtihon (Barcha 15 ta mavzu)"
        count = sum(len(t["questions"]) for t in TOPICS)
    else:
        t_id = int(topic_key)
        topic = TOPICS_BY_ID[t_id]
        title = f"📘 <b>{topic['title']}</b>"
        count = len(topic["questions"])

    text = (
        f"{title}\n\n"
        f"📝 Savollar soni: <b>{count} ta</b>\n"
        f"⏱ Har bir savolga vaqt: <b>20 soniya</b>\n\n"
        "Tayyor bo'lsangiz, boshlash tugmasini bosing:"
    )
    await callback.message.edit_text(
        text,
        reply_markup=get_topic_start_keyboard(topic_key),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("start_") | F.data.startswith("shuffle_"))
async def cb_start_quiz(callback: CallbackQuery, bot: Bot):
    user_id = callback.from_user.id
    await cancel_user_session(user_id)

    is_shuffle = callback.data.startswith("shuffle_")
    topic_key = callback.data.split("_", 1)[1]

    if topic_key == "random_20":
        all_q = [q for t in TOPICS for q in t["questions"]]
        questions = random.sample(all_q, min(20, len(all_q)))
        title = "Aralash test (20 ta savol)"
    elif topic_key == "all":
        questions = [q for t in TOPICS for q in t["questions"]]
        if is_shuffle:
            random.shuffle(questions)
        title = "Barcha mavzular bo'yicha imtihon"
    else:
        t_id = int(topic_key)
        topic = TOPICS_BY_ID[t_id]
        questions = list(topic["questions"])
        if is_shuffle:
            random.shuffle(questions)
        title = topic["title"]

    USER_SESSIONS[user_id] = {
        "title": title,
        "topic_key": topic_key,
        "questions": questions,
        "current_idx": 0,
        "score": 0,
        "chat_id": callback.message.chat.id,
        "active_poll_id": None,
        "timeout_task": None,
        "answered_current": False,
    }

    await callback.message.edit_text(
        f"🚀 <b>{title}</b> boshlandi!\n"
        f"Testni istalgan payt to'xtatish uchun /stop buyrug'ini yuboring.",
        parse_mode="HTML",
    )
    await callback.answer()
    await send_next_question(user_id, bot)


async def cancel_user_session(user_id: int):
    session = USER_SESSIONS.pop(user_id, None)
    if session:
        task = session.get("timeout_task")
        if task and not task.done():
            task.cancel()
        poll_id = session.get("active_poll_id")
        if poll_id and poll_id in POLL_TO_USER:
            POLL_TO_USER.pop(poll_id, None)


async def send_next_question(user_id: int, bot: Bot):
    session = USER_SESSIONS.get(user_id)
    if not session:
        return

    idx = session["current_idx"]
    questions = session["questions"]

    if idx >= len(questions):
        await finish_quiz(user_id, bot)
        return

    q_data = questions[idx]
    total = len(questions)
    question_text = f"[{idx + 1}/{total}] {q_data['question']}"
    # Telegram Quiz Poll savoli max 300 belgi bo'lishi kerak
    if len(question_text) > 300:
        question_text = question_text[:297] + "..."

    options = [opt[:100] for opt in q_data["options"]]
    correct_id = q_data["correct_index"]
    open_period = q_data.get("time_limit", 20)

    session["answered_current"] = False

    poll_msg = await bot.send_poll(
        chat_id=session["chat_id"],
        question=question_text,
        options=options,
        type=PollType.QUIZ,
        correct_option_id=correct_id,
        is_anonymous=False,
        open_period=open_period,
    )

    poll_id = poll_msg.poll.id
    session["active_poll_id"] = poll_id
    POLL_TO_USER[poll_id] = user_id

    # Vaqt tugaganda avtomatik keyingi savolga o'tish taymeri
    task = asyncio.create_task(handle_poll_timeout(user_id, poll_id, open_period + 1, bot))
    session["timeout_task"] = task


async def handle_poll_timeout(user_id: int, poll_id: str, delay: int, bot: Bot):
    try:
        await asyncio.sleep(delay)
        session = USER_SESSIONS.get(user_id)
        if not session:
            return
        if session.get("active_poll_id") == poll_id and not session.get("answered_current"):
            POLL_TO_USER.pop(poll_id, None)
            session["current_idx"] += 1
            await bot.send_message(
                chat_id=session["chat_id"],
                text="⏰ Vaqt tugadi! Keyingi savolga o'tamiz...",
            )
            await send_next_question(user_id, bot)
    except asyncio.CancelledError:
        pass


@router.poll_answer()
async def on_poll_answer(poll_answer: PollAnswer, bot: Bot):
    poll_id = poll_answer.poll_id
    user_id = POLL_TO_USER.pop(poll_id, None)
    if not user_id:
        return

    session = USER_SESSIONS.get(user_id)
    if not session or session.get("active_poll_id") != poll_id:
        return

    session["answered_current"] = True

    # Taymerni bekor qilish
    task = session.get("timeout_task")
    if task and not task.done():
        task.cancel()

    idx = session["current_idx"]
    q_data = session["questions"][idx]

    if poll_answer.option_ids and poll_answer.option_ids[0] == q_data["correct_index"]:
        session["score"] += 1

    session["current_idx"] += 1

    # Foydalanuvchi natija animatsiyasini ko'rishi uchun 1.2 soniya kutish
    await asyncio.sleep(1.2)
    await send_next_question(user_id, bot)


async def finish_quiz(user_id: int, bot: Bot):
    session = USER_SESSIONS.pop(user_id, None)
    if not session:
        return

    score = session["score"]
    total = len(session["questions"])
    percent = round((score / total) * 100, 1) if total > 0 else 0

    if percent >= 86:
        grade = "🌟 A'lo! Ingliz adabiyotini juda chuqur bilasiz!"
    elif percent >= 71:
        grade = "👍 Yaxshi natija! Biroz takrorlasangiz a'lo bo'ladi."
    elif percent >= 56:
        grade = "📘 Qoniqarli. Mavzuni yana bir bor ko'rib chiqing."
    else:
        grade = "💪 Tushkunlikka tushmang! Darslikni o'qib, qayta urinib ko'ring."

    result_text = (
        f"🏁 <b>Test yakunlandi!</b>\n\n"
        f"📚 Mavzu: <b>{session['title']}</b>\n"
        f"✅ To'g'ri javoblar: <b>{score} / {total}</b>\n"
        f"📊 Natija: <b>{percent}%</b>\n\n"
        f"{grade}"
    )

    builder = InlineKeyboardBuilder()
    builder.button(text="🔄 Qayta ishlash", callback_data=f"start_{session['topic_key']}")
    builder.button(text="📚 Boshqa mavzu tanlash", callback_data="back_to_menu")
    builder.adjust(1)

    await bot.send_message(
        chat_id=session["chat_id"],
        text=result_text,
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
    )


async def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN topilmadi! .env fayliga BOT_TOKEN=... ko'rinishida yozing.")
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    logger.info("Bot ishga tushdi...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
