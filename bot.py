import asyncio
import os
from datetime import date

import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
DB_PATH = "game.db"

if not TOKEN:
    raise RuntimeError("Не найден BOT_TOKEN. Создай файл .env и добавь токен BotFather.")

bot = Bot(TOKEN)
dp = Dispatcher()


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                coins INTEGER NOT NULL DEFAULT 1000,
                games INTEGER NOT NULL DEFAULT 0,
                joined TEXT NOT NULL,
                last_bonus TEXT
            )
        """)
        await db.commit()


async def register_user(user_id: int, username: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users(user_id, username, joined) VALUES (?, ?, ?)",
            (user_id, username, date.today().isoformat()),
        )
        await db.execute(
            "UPDATE users SET username = ? WHERE user_id = ?",
            (username, user_id),
        )
        await db.commit()


def menu():
    kb = InlineKeyboardBuilder()
    buttons = [
        ("🎮 Играть", "games"),
        ("👤 Профиль", "profile"),
        ("🎁 Ежедневный бонус", "bonus"),
        ("🏆 Рейтинг", "rating"),
        ("🎟 Промокоды", "promo"),
    ]
    for label, data in buttons:
        kb.button(text=label, callback_data=data)
    kb.adjust(2, 2, 1)
    return kb.as_markup()


def games_menu():
    kb = InlineKeyboardBuilder()
    for label, data in [
        ("🎰 Слоты", "slots"),
        ("🎲 Кости", "dice"),
        ("🎯 Угадай число", "guess"),
        ("🚀 Ракета", "rocket"),
        ("⬅️ Назад", "home"),
    ]:
        kb.button(text=label, callback_data=data)
    kb.adjust(2, 2, 1)
    return kb.as_markup()


def admin_menu():
    kb = InlineKeyboardBuilder()
    for label, data in [
        ("📊 Статистика", "admin_stats"),
        ("👥 Игроки", "admin_players"),
        ("⬅️ Главное меню", "home"),
    ]:
        kb.button(text=label, callback_data=data)
    kb.adjust(2, 1)
    return kb.as_markup()


async def profile_data(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT coins, games, joined FROM users WHERE user_id = ?",
            (user_id,),
        )
        row = await cur.fetchone()
    return row


async def add_coins(user_id: int, amount: int, count_game: bool = False):
    async with aiosqlite.connect(DB_PATH) as db:
        if count_game:
            await db.execute(
                "UPDATE users SET coins = coins + ?, games = games + 1 WHERE user_id = ?",
                (amount, user_id),
            )
        else:
            await db.execute(
                "UPDATE users SET coins = coins + ? WHERE user_id = ?",
                (amount, user_id),
            )
        await db.commit()


@dp.message(CommandStart())
async def start(message: Message):
    await register_user(message.from_user.id, message.from_user.username or "")
    await message.answer(
        "🎰 Добро пожаловать в «Лудилку Шефрейна»!\n\n"
        "Играй в мини-игры, собирай виртуальные монеты и поднимайся в рейтинге.",
        reply_markup=menu(),
    )


@dp.message(Command("admin"))
async def admin(message: Message):
    if message.from_user.id != ADMIN_ID or ADMIN_ID == 0:
        await message.answer("⛔ Доступ запрещён.")
        return
    await message.answer("👑 Панель создателя", reply_markup=admin_menu())


@dp.callback_query(F.data == "home")
async def home(call: CallbackQuery):
    await call.message.edit_text("🎰 Главное меню", reply_markup=menu())
    await call.answer()


@dp.callback_query(F.data == "games")
async def games(call: CallbackQuery):
    await call.message.edit_text("🎮 Выбери мини-игру:", reply_markup=games_menu())
    await call.answer()


@dp.callback_query(F.data == "profile")
async def profile(call: CallbackQuery):
    row = await profile_data(call.from_user.id)
    if row:
        coins, games_count, joined = row
        text = (
            "👤 Твой профиль\n\n"
            f"🪙 Монеты: {coins}\n"
            f"🎮 Игр сыграно: {games_count}\n"
            f"📅 В боте с: {joined}"
        )
    else:
        text = "Профиль не найден. Нажми /start."
    await call.message.answer(text)
    await call.answer()


@dp.callback_query(F.data == "bonus")
async def bonus(call: CallbackQuery):
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT last_bonus FROM users WHERE user_id = ?",
            (call.from_user.id,),
        )
        row = await cur.fetchone()
        if not row:
            await register_user(call.from_user.id, call.from_user.username or "")
            row = (None,)
        if row[0] == today:
            result = "⏳ Ты уже получил бонус сегодня. Возвращайся завтра!"
        else:
            await db.execute(
                "UPDATE users SET coins = coins + 100, last_bonus = ? WHERE user_id = ?",
                (today, call.from_user.id),
            )
            await db.commit()
            result = "🎁 Ежедневный бонус получен: +100 виртуальных монет!"
    await call.message.answer(result)
    await call.answer()


@dp.callback_query(F.data == "rating")
async def rating(call: CallbackQuery):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT username, coins FROM users ORDER BY coins DESC LIMIT 10"
        )
        rows = await cur.fetchall()
    if rows:
        lines = [
            f"{index}. {username or 'Игрок'} — {coins} 🪙"
            for index, (username, coins) in enumerate(rows, 1)
        ]
        text = "🏆 ТОП-10 игроков\n\n" + "\n".join(lines)
    else:
        text = "Пока рейтинг пуст."
    await call.message.answer(text)
    await call.answer()


@dp.callback_query(F.data == "promo")
async def promo(call: CallbackQuery):
    await call.message.answer("🎟 Раздел промокодов добавим следующим этапом.")
    await call.answer()


@dp.callback_query(F.data.in_({"slots", "dice", "guess", "rocket"}))
async def arcade_game(call: CallbackQuery):
    # Без ставок и потери монет: это безопасные мини-игры с фиксированной наградой.
    rewards = {"slots": 20, "dice": 15, "guess": 25, "rocket": 20}
    names = {
        "slots": "🎰 Слоты",
        "dice": "🎲 Кости",
        "guess": "🎯 Угадай число",
        "rocket": "🚀 Ракета",
    }
    reward = rewards[call.data]
    await add_coins(call.from_user.id, reward, count_game=True)
    await call.message.answer(
        f"{names[call.data]}\n\nРаунд завершён! Начислено +{reward} виртуальных монет."
    )
    await call.answer()


@dp.callback_query(F.data == "admin_stats")
async def admin_stats(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID or ADMIN_ID == 0:
        await call.answer("Доступ запрещён", show_alert=True)
        return
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT COUNT(*), COALESCE(SUM(coins), 0), COALESCE(SUM(games), 0) FROM users"
        )
        users, coins, games_count = await cur.fetchone()
    await call.message.answer(
        f"📊 Статистика\nИгроков: {users}\nМонет на балансах: {coins}\nСыграно раундов: {games_count}"
    )
    await call.answer()


@dp.callback_query(F.data == "admin_players")
async def admin_players(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID or ADMIN_ID == 0:
        await call.answer("Доступ запрещён", show_alert=True)
        return
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT COUNT(*) FROM users")
        count = (await cur.fetchone())[0]
    await call.message.answer(f"👥 Зарегистрировано игроков: {count}")
    await call.answer()


async def main():
    await init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
