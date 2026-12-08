import sqlite3
import asyncio
import aiohttp
import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram_stars import Checkout, MemoryStorage, Payment, StarsPayments

# ============================================================
# НАСТРОЙКИ (ЗАМЕНИ ТОКЕН!)
# ============================================================
BOT_TOKEN = "9181693070:AAGcjHqUCUZNQ7yIKAAPsgw8Smc9WusmqOc"   # <-- СЮДА ВСТАВЬ НОВЫЙ ТОКЕН ОТ @BotFather
ADMIN_ID = 5262638059              # <-- ТВОЙ ID

# ============================================================
# БАЗА ДАННЫХ
# ============================================================
conn = sqlite3.connect('ivacevichi_pets.db')
cursor = conn.cursor()

cursor.execute('''
    CREATE TABLE IF NOT EXISTS pets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        type TEXT,
        kind TEXT,
        photo_id TEXT,
        breed TEXT,
        description TEXT,
        contact TEXT,
        status TEXT DEFAULT 'active',
        points INTEGER DEFAULT 0,
        date_added TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
''')

cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        points INTEGER DEFAULT 0,
        name TEXT,
        subscribed_kind TEXT
    )
''')
conn.commit()

# ============================================================
# БОТ И ПЛАТЕЖИ
# ============================================================
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

STARS_SECRET = "my_super_secret_123"

async def check_payment(checkout: Checkout):
    pass

async def on_payment(payment: Payment, message: types.Message):
    await message.answer(f"🙏 Спасибо за поддержку! Вы отправили {payment.amount} ⭐")

stars = StarsPayments(MemoryStorage(), secret=STARS_SECRET, check=check_payment, on_paid=on_payment)
stars.setup(dp)

# ============================================================
# СОСТОЯНИЯ
# ============================================================
class Form(StatesGroup):
    choosing_type = State()
    choosing_kind = State()
    waiting_for_photo = State()
    waiting_for_description = State()
    waiting_for_contact = State()

# ============================================================
# КЛАВИАТУРЫ
# ============================================================
def get_main_menu():
    kb = [
        [InlineKeyboardButton(text="🔴 Я ПОТЕРЯЛ ПИТОМЦА", callback_data="type_lost", style="danger")],
        [InlineKeyboardButton(text="🟢 Я НАШЕЛ ЖИВОТНОЕ", callback_data="type_found", style="success")],
        [InlineKeyboardButton(text="🏆 Моя карма", callback_data="my_points")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton(text="⭐ Поддержать проект", callback_data="donate")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

def get_pet_kind_menu():
    kb = [
        [InlineKeyboardButton(text="🐱 Котик", callback_data="kind_cat")],
        [InlineKeyboardButton(text="🐶 Собачка", callback_data="kind_dog")],
        [InlineKeyboardButton(text="❓ Другое", callback_data="kind_other")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

def get_skip_menu():
    kb = [
        [InlineKeyboardButton(text="📸 Отправить фото", callback_data="send_photo")],
        [InlineKeyboardButton(text="⏭ Пропустить фото", callback_data="skip_photo")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

# ============================================================
# ХЕНДЛЕРЫ
# ============================================================
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    cursor.execute("INSERT OR IGNORE INTO users (user_id, name) VALUES (?, ?)", 
                   (message.from_user.id, message.from_user.first_name))
    conn.commit()
    
    welcome_text = (
        f"👋 Здравствуйте, {message.from_user.first_name}!\n\n"
        f"🐾 Это бот для помощи животным Ивацевичского района.\n\n"
        f"Здесь вы можете:\n"
        f"🔴 Сообщить о пропаже питомца\n"
        f"🟢 Сообщить о найденном животном\n"
        f"📋 Посмотреть все объявления (команда /list)\n"
        f"🏆 Заработать баллы кармы за добрые дела\n"
        f"⭐ Поддержать проект\n\n"
        f"Выберите действие на клавиатуре ниже 👇"
    )
    await message.answer(welcome_text, reply_markup=get_main_menu())
    await state.set_state(Form.choosing_type)

@dp.callback_query(Form.choosing_type, F.data.startswith("type_"))
async def process_type(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    if callback.data == "type_lost":
        await state.update_data(type="lost")
        text = "😔 Примите наши соболезнования. Кто потерялся?"
    else:
        await state.update_data(type="found")
        text = "🙏 Спасибо, что не прошли мимо! Кого вы нашли?"
    await callback.message.edit_text(text, reply_markup=get_pet_kind_menu())
    await state.set_state(Form.choosing_kind)

@dp.callback_query(Form.choosing_kind, F.data.startswith("kind_"))
async def process_kind(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    kind_map = {"kind_cat": "cat", "kind_dog": "dog", "kind_other": "other"}
    await state.update_data(kind=kind_map[callback.data])
    kind_text = {"cat": "котик 🐱", "dog": "собачка 🐶", "other": "животное"}[kind_map[callback.data]]
    await callback.message.edit_text(
        f"Записали: {kind_text}.\n\nПришлите ФОТО или пропустите шаг.",
        reply_markup=get_skip_menu()
    )
    await state.set_state(Form.waiting_for_photo)

@dp.callback_query(F.data == "skip_photo")
async def skip_photo(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.update_data(photo_id=None, breed="Не указана")
    await callback.message.edit_text("Хорошо, без фото. Напишите описание (приметы, где потеряли/нашли).")
    await state.set_state(Form.waiting_for_description)

@dp.message(Form.waiting_for_photo, F.photo)
async def process_photo(message: types.Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    await state.update_data(photo_id=photo_id, breed="Собака/Кошка")
    await message.answer("📸 Фото принято! Напишите описание (приметы, где потеряли/нашли).")
    await state.set_state(Form.waiting_for_description)

@dp.message(Form.waiting_for_description)
async def process_description(message: types.Message, state: FSMContext):
    await state.update_data(description=message.text)
    await message.answer("📞 Напишите контакты для связи (телефон или @username).")
    await state.set_state(Form.waiting_for_contact)

@dp.message(Form.waiting_for_contact)
async def process_contact(message: types.Message, state: FSMContext):
    user_data = await state.get_data()
    contact = message.text
    pet_type = user_data['type']
    pet_kind = user_data.get('kind', 'other')
    
    cursor.execute(
        "INSERT INTO pets (user_id, type, kind, photo_id, breed, description, contact, status) VALUES (?, ?, ?, ?, ?, ?, ?, 'active')",
        (message.from_user.id, pet_type, pet_kind, user_data.get('photo_id'), 
         user_data.get('breed', 'Не указана'), user_data['description'], contact)
    )
    pet_id = cursor.lastrowid
    conn.commit()
    
    cursor.execute("UPDATE users SET points = points + 10 WHERE user_id = ?", (message.from_user.id,))
    conn.commit()
    
    await message.answer("✅ Объявление опубликовано! +10 баллов кармы 🏆")
    await state.clear()
    
    cursor.execute("SELECT user_id FROM users WHERE subscribed_kind = ? OR subscribed_kind = 'all'", (pet_kind,))
    subscribers = cursor.fetchall()
    for (sub_id,) in subscribers:
        if sub_id != message.from_user.id:
            try:
                await bot.send_message(sub_id, f"🔔 Новое объявление по вашему фильтру! Проверьте /list")
            except:
                pass

# ============================================================
# СПИСОК
# ============================================================
@dp.message(Command("list"))
async def cmd_list(message: types.Message):
    kb = [
        [InlineKeyboardButton(text="📋 Все активные", callback_data="filter_all")],
        [InlineKeyboardButton(text="🐱 Котики", callback_data="filter_cat")],
        [InlineKeyboardButton(text="🐶 Собачки", callback_data="filter_dog")],
        [InlineKeyboardButton(text="🔔 Следить за котиками", callback_data="sub_cat")],
        [InlineKeyboardButton(text="🔔 Следить за собачками", callback_data="sub_dog")]
    ]
    await message.answer("Выберите действие:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))

@dp.callback_query(F.data.startswith("filter_"))
async def process_filter(callback: CallbackQuery):
    await callback.answer()
    filter_type = callback.data.split("_")[1]
    
    if filter_type == "all":
        cursor.execute("SELECT id, type, kind, photo_id, breed, description, contact FROM pets WHERE status = 'active' ORDER BY type DESC, date_added DESC")
    else:
        cursor.execute(
            "SELECT id, type, kind, photo_id, breed, description, contact FROM pets WHERE status = 'active' AND kind = ? ORDER BY type DESC, date_added DESC",
            (filter_type,)
        )
    
    rows = cursor.fetchall()
    if not rows:
        await callback.message.edit_text("По этому фильтру пока нет активных объявлений.")
        return
    
    await callback.message.edit_text(f"📋 Найдено объявлений: {len(rows)}")
    
    for pet_id, pet_type, pet_kind, photo_id, breed, desc, contact in rows:
        type_text = "🔴 ПОТЕРЯЛСЯ" if pet_type == "lost" else "🟢 НАЙДЕН"
        kind_emoji = "🐱" if pet_kind == "cat" else "🐶" if pet_kind == "dog" else "🐾"
        caption = f"{type_text} {kind_emoji}\n🐾 Порода: {breed}\n📝 {desc}\n📞 Контакты: {contact}"
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Питомец нашёлся / Хозяин найден", callback_data=f"resolve_{pet_id}")],
            [InlineKeyboardButton(text="⚠️ Пожаловаться", callback_data=f"report_{pet_id}")]
        ])
        
        if photo_id:
            await callback.message.answer_photo(photo=photo_id, caption=caption, reply_markup=kb)
        else:
            await callback.message.answer(caption, reply_markup=kb)

# ============================================================
# РЕШЕНО / ЖАЛОБА
# ============================================================
@dp.callback_query(F.data.startswith("resolve_"))
async def resolve_pet(callback: CallbackQuery):
    pet_id = int(callback.data.split("_")[1])
    cursor.execute("SELECT user_id FROM pets WHERE id = ?", (pet_id,))
    row = cursor.fetchone()
    if row and row[0] == callback.from_user.id:
        cursor.execute("UPDATE pets SET status = 'resolved' WHERE id = ?", (pet_id,))
        conn.commit()
        await callback.message.edit_caption(caption=callback.message.caption + "\n\n✅ РЕШЕНО (архивировано)")
        await callback.answer("Объявление архивировано! Спасибо, что сообщили.")
    else:
        await callback.answer("Только автор объявления может отметить его как решённое.")

@dp.callback_query(F.data.startswith("report_"))
async def report_pet(callback: CallbackQuery):
    pet_id = int(callback.data.split("_")[1])
    await bot.send_message(ADMIN_ID, f"⚠️ Жалоба на объявление ID {pet_id}. Пользователь: {callback.from_user.id}")
    await callback.answer("Жалоба отправлена администратору. Спасибо!")

# ============================================================
# ПОДПИСКА
# ============================================================
@dp.callback_query(F.data.startswith("sub_"))
async def subscribe(callback: CallbackQuery):
    kind = callback.data.split("_")[1]
    cursor.execute("UPDATE users SET subscribed_kind = ? WHERE user_id = ?", (kind, callback.from_user.id))
    conn.commit()
    await callback.answer(f"Вы подписались на уведомления о {'котиках' if kind == 'cat' else 'собачках'}!")
    await callback.message.edit_text(f"🔔 Вы будете получать уведомления о новых объявлениях: {'котики' if kind == 'cat' else 'собачки'}.")

# ============================================================
# СТАТИСТИКА
# ============================================================
@dp.callback_query(F.data == "stats")
async def show_stats(callback: CallbackQuery):
    await callback.answer()
    cursor.execute("SELECT COUNT(*) FROM pets WHERE status = 'active'")
    total = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM pets WHERE status = 'active' AND kind = 'cat'")
    cats = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM pets WHERE status = 'active' AND kind = 'dog'")
    dogs = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM pets WHERE status = 'resolved'")
    resolved = cursor.fetchone()[0]
    
    text = (f"📊 Статистика проекта:\n\n"
            f"📝 Всего активных объявлений: {total}\n"
            f"🐱 Котиков: {cats}\n"
            f"🐶 Собачек: {dogs}\n"
            f"✅ Уже нашли хозяев: {resolved}\n\n"
            f"Спасибо, что помогаете животным Ивацевичского района!")
    await callback.message.answer(text)

# ============================================================
# КАРМА
# ============================================================
@dp.callback_query(F.data == "my_points")
async def my_points(callback: CallbackQuery):
    await callback.answer()
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (callback.from_user.id,))
    row = cursor.fetchone()
    points = row[0] if row else 0
    await callback.message.answer(f"🏆 Ваша карма: {points} баллов.\n\nЗа каждое объявление вы получаете +10 баллов.")

# ============================================================
# ДОНАТ
# ============================================================
@dp.callback_query(F.data == "donate")
async def process_donate(callback: CallbackQuery):
    await callback.answer()
    await stars.send_invoice(
        bot, 
        chat_id=callback.message.chat.id, 
        order_id=f"donate_{callback.from_user.id}_{callback.message.message_id}",
        amount=10,
        title="Поддержка проекта",
        description="Спасибо, что помогаете животным Ивацевичского района!"
    )
    await callback.message.answer("Счёт отправлен! Проверьте сообщение выше ⭐")

# ============================================================
# ЗАПУСК
# ============================================================
async def main():
    print("=" * 50)
    print("🐾 Бот 'Помощь животным Ивацевичского района' запущен!")
    print("📅 Дата запуска:", datetime.datetime.now().strftime("%d.%m.%Y %H:%M"))
    print("=" * 50)
    await dp.start_polling(bot)

# ... (весь твой код бота выше) ...

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import os

# Этот класс нужен только для того, чтобы Render видел "живой" сайт
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running")

def run_health_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(('0.0.0.0', port), HealthCheckHandler)
    server.serve_forever()

if __name__ == "__main__":
    # Запускаем сайт-заглушку в отдельном потоке
    threading.Thread(target=run_health_server, daemon=True).start()
    # Запускаем твоего бота
    asyncio.run(main())