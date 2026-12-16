import asyncio
import sqlite3
from datetime import date

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart
from aiogram.utils.keyboard import InlineKeyboardBuilder

TOKEN = "9066414782:AAHekmjKEPY5JbyqPUkKA9rZenNxIqjsvSU"
ADMIN_ID = 6391763887

bot = Bot(token=TOKEN)
dp = Dispatcher()

db = sqlite3.connect("game.db")
db.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    coins INTEGER DEFAULT 100,
    bonus TEXT
)
""")
db.commit()


def menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="🎰 Играть", callback_data="play")
    kb.button(text="👤 Профиль", callback_data="profile")
    kb.button(text="🎁 Бонус", callback_data="bonus")
    kb.button(text="🏆 Рейтинг", callback_data="rating")
    kb.adjust(2)
    return kb.as_markup()


@dp.message(CommandStart())
async def start(message: Message):
    uid = message.from_user.id
    db.execute(
        "INSERT OR IGNORE INTO users (id) VALUES (?)", (uid,)
    )
    db.commit()

    await message.answer(
        "🎮 Добро пожаловать в Лудилку Шефрейна!\n"
        "Здесь тебя ждут мини-игры и виртуальные монеты.",
        reply_markup=menu()
    )


@dp.callback_query(F.data == "profile")
async def profile(call: CallbackQuery):
    uid = call.from_user.id
    row = db.execute(
        "SELECT coins FROM users WHERE id=?", (uid,)
    ).fetchone()

    await call.message.answer(
        f"👤 Твой профиль\n🪙 Монеты: {row[0]}"
    )
    await call.answer()


@dp.callback_query(F.data == "bonus")
async def bonus(call: CallbackQuery):
    uid = call.from_user.id
    today = str(date.today())

    row = db.execute(
        "SELECT bonus FROM users WHERE id=?", (uid,)
    ).fetchone()

    if row[0] == today:
        await call.answer("Бонус уже получен!", show_alert=True)
        return

    db.execute(
        "UPDATE users SET coins=coins+100, bonus=? WHERE id=?",
        (today, uid)
    )
    db.commit()

    await call.message.answer("🎁 Ты получил 100 виртуальных монет!")
    await call.answer()


@dp.callback_query(F.data == "play")
async def play(call: CallbackQuery):
    kb = InlineKeyboardBuilder()
    kb.button(text="🎲 Бросить кубик", callback_data="dice")
    await call.message.answer(
        "Выбирай мини-игру:",
        reply_markup=kb.as_markup()
    )
    await call.answer()


@dp.callback_query(F.data == "dice")
async def dice(call: CallbackQuery):
    import random

    result = random.randint(1, 6)
    uid = call.from_user.id

    db.execute(
        "UPDATE users SET coins=coins+10 WHERE id=?", (uid,)
    )
    db.commit()

    await call.message.answer(
        f"🎲 Выпало число: {result}\n"
        "🪙 Ты получил 10 виртуальных монет!"
    )
    await call.answer()


@dp.callback_query(F.data == "rating")
async def rating(call: CallbackQuery):
    rows = db.execute(
        "SELECT id, coins FROM users ORDER BY coins DESC LIMIT 10"
    ).fetchall()

    result = "🏆 ТОП ИГРОКОВ\n\n"
    for i, row in enumerate(rows, 1):
        result += f"{i}. Игрок {row[0]} — {row[1]} монет\n"

    await call.message.answer(result)
    await call.answer()


@dp.message(F.text == "/admin")
async def admin(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    count = db.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    await message.answer(
        f"⚙️ Панель администратора\nИгроков: {count}"
    )


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
  