import sqlite3
import asyncio
import aiohttp
import datetime
import random
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram_stars import Checkout, MemoryStorage, Payment, StarsPayments

# ============================================================
# НАСТРОЙКИ
# ============================================================
BOT_TOKEN = "9181693070:AAGcjHqUCUZNQ7yIKAAPsgw8Smc9WusmqOc"   
ADMIN_ID = 5262638059                    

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
        subscribed_kind TEXT,
        pet_name TEXT,
        pet_type TEXT,
        pet_char TEXT,
        pet_hunger INTEGER DEFAULT 100,
        pet_mood INTEGER DEFAULT 100,
        pet_item TEXT,
        diary_entry TEXT,
        last_tip_index INTEGER DEFAULT 0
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
    waiting_for_pet_name = State()
    waiting_for_pet_char = State()
    waiting_for_diary = State()

# ============================================================
# КЛАВИАТУРЫ
# ============================================================
def get_main_menu():
    kb = [
        [InlineKeyboardButton(text="🔴 Я ПОТЕРЯЛ ПИТОМЦА", callback_data="type_lost", style="danger")],
        [InlineKeyboardButton(text="🟢 Я НАШЕЛ ЖИВОТНОЕ", callback_data="type_found", style="success")],
        [InlineKeyboardButton(text="🎮 Игровой центр", callback_data="game_center")],
        [InlineKeyboardButton(text="📔 Дневник питомца", callback_data="diary")],
        [InlineKeyboardButton(text="🏥 Полезные адреса", callback_data="addresses")],
        [InlineKeyboardButton(text="💡 Совет дня", callback_data="tip_of_day")],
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

def get_game_menu():
    kb = [
        [InlineKeyboardButton(text="🕵️ Квест: Спаси друга", callback_data="game_quest")],
        [InlineKeyboardButton(text="🐱 Тамагочи", callback_data="game_tamagotchi")],
        [InlineKeyboardButton(text="🧠 Правда или Миф", callback_data="game_myth")],
        [InlineKeyboardButton(text="⚡ Онлайн-викторина", callback_data="game_quiz")],
        [InlineKeyboardButton(text="🔙 Назад в меню", callback_data="back_to_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

# ============================================================
# ХЕНДЛЕРЫ (СТАРТ, АНКЕТЫ)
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
        f"🎮 Поиграть в игры и заработать карму\n"
        f"📔 Вести дневник питомца\n"
        f"🏥 Найти полезные адреса\n"
        f"📋 Посмотреть все объявления (команда /list)\n\n"
        f"Выберите действие на клавиатуре ниже 👇"
    )
    await message.answer(welcome_text, reply_markup=get_main_menu())
    await state.set_state(Form.choosing_type)

@dp.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.edit_text("Главное меню:", reply_markup=get_main_menu())
    await state.clear()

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
    conn.commit()
    
    cursor.execute("UPDATE users SET points = points + 10 WHERE user_id = ?", (message.from_user.id,))
    conn.commit()
    
    await message.answer("✅ Объявление опубликовано! +10 баллов кармы 🏆", reply_markup=get_main_menu())
    await state.clear()

# ============================================================
# ДНЕВНИК ПИТОМЦА
# ============================================================
@dp.callback_query(F.data == "diary")
async def diary_start(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    user_id = callback.from_user.id
    cursor.execute("SELECT diary_entry FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    diary_text = row[0] if row and row[0] else ""
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✍️ Новая запись", callback_data="diary_new")],
        [InlineKeyboardButton(text="📖 Читать дневник", callback_data="diary_read")],
        [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]
    ])
    
    if diary_text:
        entries = diary_text.strip().split("\n\n")
        last_entry = entries[0] if entries else "Пока нет записей."
        text = (
            f"📔 **Мой дневник питомца**\n"
            f"━━━━━━━━━━━━━━━━━━\n\n"
            f"📝 Последняя запись:\n_{last_entry}_\n\n"
            f"Всего записей: {len(entries)}"
        )
    else:
        text = (
            "📔 **Мой дневник питомца**\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            "Здесь ты можешь записывать забавные моменты из жизни твоего любимца!\n"
            "Каждая запись сохраняется с датой."
        )
        
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "diary_new")
async def diary_new(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.edit_text(
        "✍️ **Новая запись**\n\n"
        "Напиши, что произошло сегодня. Это может быть забавный случай, важное событие или просто твои мысли.\n\n"
        "📝 _Пример: 'Сегодня Барсик впервые поймал мышку и был очень горд собой!'_",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Отмена", callback_data="diary")]]),
        parse_mode="Markdown"
    )
    await state.set_state(Form.waiting_for_diary)

@dp.message(Form.waiting_for_diary)
async def process_diary(message: types.Message, state: FSMContext):
    entry = message.text.strip()[:1000]
    date_str = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    full_entry = f"📅 **{date_str}**\n{entry}"
    
    cursor.execute("SELECT diary_entry FROM users WHERE user_id = ?", (message.from_user.id,))
    row = cursor.fetchone()
    old_entries = row[0] if row and row[0] else ""
    
    new_entries = full_entry + ("\n\n" + old_entries if old_entries else "")
    
    cursor.execute("UPDATE users SET diary_entry = ? WHERE user_id = ?", (new_entries, message.from_user.id))
    conn.commit()
    await state.clear()
    await message.answer(
        "✅ Запись добавлена в твой дневник! 📔",
        reply_markup=get_main_menu()
    )

@dp.callback_query(F.data == "diary_read")
async def diary_read(callback: CallbackQuery):
    await callback.answer()
    user_id = callback.from_user.id
    cursor.execute("SELECT diary_entry FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    diary_text = row[0] if row and row[0] else ""
    
    if not diary_text:
        await callback.message.edit_text(
            "📖 Твой дневник пока пуст. Добавь первую запись!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✍️ Написать", callback_data="diary_new")]])
        )
        return
    
    entries = diary_text.strip().split("\n\n")
    recent_entries = entries[:5]
    
    text = "📖 **Твои последние записи:**\n━━━━━━━━━━━━━━━━━━\n\n"
    text += "\n\n".join(recent_entries)
    
    if len(entries) > 5:
        text += f"\n\n_...и еще {len(entries) - 5} записей_"
        
    await callback.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="diary")]]),
        parse_mode="Markdown"
    )

# ============================================================
# ПОЛЕЗНЫЕ АДРЕСА
# ============================================================
@dp.callback_query(F.data == "addresses")
async def addresses(callback: CallbackQuery):
    await callback.answer()
    text = (
        "🏥 **Полезные адреса в Ивацевичах**\n\n"
        "**Ветклиники:**\n"
        "1. Ивацевичская районная ветеринарная станция\n"
        "📍 ул. Лесная, 3\n"
        "🕐 Пн-Пт 08:00–17:00\n\n"
        "2. Ветеринарная клиника на Медовой\n"
        "📍 ул. Медовая, 11\n"
        "🕐 Круглосуточно\n"
        "📞 +375 33 330-15-58\n\n"
        "**Зоомагазины:**\n"
        "• Зообазар — ул. Депутатская, 47\n"
        "• Айболит — ул. Ленина, 15\n\n"
        "**Приют для животных:**\n"
        "🏠 Приют в Ивацевичах (при ЖКХ)\n"
        "📞 Волонтёры: Ольга 8033-323-44-40, Светлана 8029-525-44-15"
    )
    await callback.message.edit_text(
        text, 
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]]),
        parse_mode="Markdown"
    )

# ============================================================
# СОВЕТ ДНЯ (Последовательные, без повторов)
# ============================================================
FACTS = [
    "Не кормите кошек молоком — оно плохо усваивается у взрослых животных.",
    "Собакам нужны прогулки не менее 2 раз в день для поддержания здоровья.",
    "Шоколад смертельно опасен для собак! Никогда не давайте его питомцам.",
    "Регулярно проверяйте уши и глаза питомца на наличие выделений.",
    "Игрушки помогают собакам снимать стресс и не грызть мебель.",
    "Кошки мурлычут не только от удовольствия, но и для самоуспокоения.",
    "Собаки чувствуют запах человеческого страха и могут реагировать на него.",
    "У кошек потеют только подушечки лап.",
    "Собаки видят мир в основном в синем и жёлтом спектре.",
    "Многие растения опасны для кошек (например, лилии).",
    "Собак нельзя оставлять в машине в жаркую погоду даже на 10 минут.",
    "Кошки спят около 16 часов в сутки.",
    "Собаки могут запоминать до 250 команд и жестов.",
    "У кошек есть уникальный рисунок на носу, как отпечаток пальца у человека.",
    "Собакам нельзя давать виноград и изюм — они токсичны.",
    "Кошки могут издавать около 100 различных звуков, а собаки — около 10.",
    "Собаки различают запахи в 1000 раз лучше человека.",
    "Кошки не чувствуют сладкий вкус.",
    "Собак нужно обрабатывать от клещей весной и осенью.",
    "Кошки могут пить морскую воду (в небольших количествах).",
    "Собаки видят сны, как и люди.",
    "У кошек 230 костей, а у человека — 206.",
    "Собаки могут понимать до 200 слов.",
    "Кошки боятся воды, но некоторые породы (например, мейн-кун) любят её.",
    "Собакам нельзя давать кости трубчатые — они могут поранить кишечник.",
    "Кошки используют усы для навигации в пространстве.",
    "Собаки потеют через подушечки лап.",
    "У кошек есть третье веко.",
    "Собаки могут чувствовать землетрясения за несколько минут до начала.",
    "Кошки могут лечить своих хозяев (мурлыканье успокаивает).",
    "Собак нельзя кормить жирной пищей — это может вызвать панкреатит.",
    "Кошки метят территорию, чтобы чувствовать себя в безопасности.",
    "Собаки могут улыбаться, но не так, как люди.",
    "У кошек отличное ночное зрение.",
    "Собаки могут различать цвета, но не так ярко, как люди.",
    "Кошки могут спать до 20 часов в сутки.",
    "Собакам нужна социализация с раннего возраста.",
    "Кошки могут жить до 20 лет при хорошем уходе.",
    "Собаки могут чувствовать запах болезней у человека.",
    "Кошки не любят шум и громкие звуки.",
    "Собаки могут быть обучены помогать людям с инвалидностью.",
    "Кошки могут стать отличными компаньонами для одиноких людей.",
    "Собакам нужно чистить зубы, как и людям.",
    "Кошки могут испытывать стресс при переезде.",
    "Собаки могут запоминать лица людей.",
    "Кошки могут быть ласковыми, но не любят, когда их тискают.",
    "Собаки могут выучить команду 'нельзя' за пару дней.",
    "Кошки могут быть привередливы в еде.",
    "Собаки могут защитить хозяина в опасной ситуации.",
    "Кошки могут стать лучшими друзьями для детей."
]

@dp.callback_query(F.data == "tip_of_day")
async def tip_of_day(callback: CallbackQuery):
    await callback.answer()
    user_id = callback.from_user.id
    
    # Получаем текущий индекс совета для пользователя
    cursor.execute("SELECT last_tip_index FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    current_index = row[0] if row and row[0] is not None else 0
    
    # Если дошли до конца списка, начинаем сначала
    if current_index >= len(FACTS):
        current_index = 0
        
    fact = FACTS[current_index]
    
    # Сохраняем следующий индекс (чтобы в следующий раз был следующий совет)
    next_index = current_index + 1
    cursor.execute("UPDATE users SET last_tip_index = ? WHERE user_id = ?", (next_index, user_id))
    conn.commit()
    
    await callback.message.edit_text(
        f"💡 **Совет дня** (№{current_index + 1} из {len(FACTS)})\n\n{fact}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]]),
        parse_mode="Markdown"
    )

# ============================================================
# ИГРОВОЙ ЦЕНТР
# ============================================================
@dp.callback_query(F.data == "game_center")
async def process_game_center(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.edit_text(
        "🎮 Добро пожаловать в Игровой центр!\n\n"
        "Выбирай игру, зарабатывай баллы кармы и помогай животным:",
        reply_markup=get_game_menu()
    )
    await state.clear()

# --- ИГРА 1: КВЕСТ "СПАСИ ДРУГА" ---
@dp.callback_query(F.data == "game_quest")
async def quest_start(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Начать Главу 1", callback_data="q1_start")]
    ])
    await callback.message.edit_text(
        "🕵️ **Квест: Спаси друга (Глава 1)**\n\n"
        "Ты выходишь из дома и слышишь жалобный писк под кустом. Это крошечный щенок. Он весь дрожит. Что ты сделаешь?",
        reply_markup=kb, parse_mode="Markdown"
    )

@dp.callback_query(F.data == "q1_start")
async def q1_start(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Взять на руки", callback_data="q1_a"), InlineKeyboardButton(text="Позвать взрослых", callback_data="q1_b")],
        [InlineKeyboardButton(text="Крикнуть 'Кто потерял?'", callback_data="q1_c"), InlineKeyboardButton(text="Пройти мимо", callback_data="q1_bad_end")]
    ])
    await callback.message.edit_text(
        "Щенок смотрит на тебя. Выбери первое действие:",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q1_a")
async def q1_a(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Завернуть в куртку", callback_data="q2_a"), InlineKeyboardButton(text="Бежать в ветклинику", callback_data="q2_b")]
    ])
    await callback.message.edit_text(
        "Ты берешь щенка на руки. Он теплый, но очень худой.\nЧто делать дальше?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q1_bad_end")
async def q1_bad_end(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(
        "Ты прошел мимо. Через час ты видишь, как этот щенок бежит за тобой. Он доверился тебе, а ты его бросил.\n"
        "❌ **Квест провален.** Доброта важна. Попробуй еще раз!",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]])
    )

@dp.callback_query(F.data == "q2_a")
async def q2_a(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Дать воды", callback_data="q3_a"), InlineKeyboardButton(text="Купить корм", callback_data="q3_b")]
    ])
    await callback.message.edit_text(
        "Ты заворачиваешь щенка в куртку. Он успокаивается, но явно голоден.\nЧто ты сделаешь?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q2_b")
async def q2_b(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Ждать врача", callback_data="q3_c"), InlineKeyboardButton(text="Оставить в клинике", callback_data="q3_d")]
    ])
    await callback.message.edit_text(
        "Ты бежишь в ветклинику. Врач говорит, что щенок здоров, просто истощен.\nЧто будешь делать?",
        reply_markup=kb
    )

@dp.callback_query(F.data.startswith("q3_"))
async def q3_any(callback: CallbackQuery):
    await callback.answer()
    cursor.execute("UPDATE users SET points = points + 20 WHERE user_id = ?", (callback.from_user.id,))
    conn.commit()
    await callback.message.edit_text(
        "Ты принял важное решение. Щенок спасен и нашел новый дом!\n"
        "✅ **Квест завершен!** +20 кармы.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]])
    )

# --- ИГРА 2: ТАМАГОЧИ ---
@dp.callback_query(F.data == "game_tamagotchi")
async def tamagotchi_start(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    user_id = callback.from_user.id
    cursor.execute("SELECT pet_name, pet_type, pet_char, pet_hunger, pet_mood, pet_item FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    
    if not row or not row[0]:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🐱 Котик", callback_data="pet_cat")],
            [InlineKeyboardButton(text="🐶 Собачка", callback_data="pet_dog")]
        ])
        await callback.message.edit_text("🐾 **Давай заведем питомца!**\n\nКого ты хочешь?", reply_markup=kb)
    else:
        pet_name, pet_type, pet_char, hunger, mood, pet_item = row
        hunger = max(0, hunger - 5)
        mood = max(0, mood - 5)
        if hunger < 20: mood = max(0, mood - 10)
            
        cursor.execute("UPDATE users SET pet_hunger = ?, pet_mood = ? WHERE user_id = ?", (hunger, mood, user_id))
        conn.commit()
        
        hunger_bar = "🟩" * (hunger // 10) + "⬜" * (10 - hunger // 10)
        mood_bar = "💚" * (mood // 10) + "🖤" * (10 - mood // 10)
        type_emoji = "🐱" if pet_type == "cat" else "🐶"
        mood_text = "😊 Счастливый" if mood > 70 else "😐 Нормально" if mood > 30 else "😢 Грустный"
        item_text = f" (Аксессуар: {pet_item})" if pet_item else ""
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🍎 Покормить", callback_data="tama_feed"), InlineKeyboardButton(text="🎾 Погулять", callback_data="tama_walk")],
            [InlineKeyboardButton(text="🎓 Дрессировка", callback_data="tama_train"), InlineKeyboardButton(text="🛒 Магазин", callback_data="tama_shop")],
            [InlineKeyboardButton(text="💤 Спать", callback_data="tama_sleep")],
            [InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]
        ])
        
        await callback.message.edit_text(
            f"{type_emoji} **Твой питомец: {pet_name}**{item_text}\n"
            f"Характер: {pet_char}\n\n"
            f"🍖 Сытость: {hunger_bar} ({hunger}%)\n"
            f"😊 Настроение: {mood_bar} ({mood}%) - {mood_text}\n\n"
            f"Что будем делать?",
            reply_markup=kb, parse_mode="Markdown"
        )

@dp.callback_query(F.data == "tama_shop")
async def tama_shop(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Купить ошейник (10 кармы)", callback_data="buy_collar")],
        [InlineKeyboardButton(text="Купить игрушку (20 кармы)", callback_data="buy_toy")],
        [InlineKeyboardButton(text="Купить домик (50 кармы)", callback_data="buy_house")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="game_tamagotchi")]
    ])
    await callback.message.edit_text("🛒 **Магазин аксессуаров**\n\nВыбери, что купить:", reply_markup=kb)

@dp.callback_query(F.data.startswith("buy_"))
async def buy_item(callback: CallbackQuery):
    await callback.answer()
    user_id = callback.from_user.id
    item = callback.data.split("_")[1]
    prices = {"collar": 10, "toy": 20, "house": 50}
    item_names = {"collar": "Ошейник", "toy": "Игрушка", "house": "Домик"}
    price = prices[item]
    
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (user_id,))
    points = cursor.fetchone()[0]
    
    if points >= price:
        cursor.execute("UPDATE users SET points = points - ?, pet_item = ?, pet_mood = min(100, pet_mood + 20) WHERE user_id = ?", (price, item_names[item], user_id))
        conn.commit()
        await callback.answer(f"Куплено: {item_names[item]}! +20 настроения")
        await tamagotchi_start(callback, None)
    else:
        await callback.answer("Недостаточно кармы!")

@dp.callback_query(F.data == "tama_train")
async def tama_train(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Учить 'Сидеть' (5 кармы)", callback_data="train_sit")],
        [InlineKeyboardButton(text="Учить 'Дай лапу' (10 кармы)", callback_data="train_paw")]
    ])
    await callback.message.edit_text("🎓 **Дрессировка**\n\nЧто будем учить?", reply_markup=kb)

@dp.callback_query(F.data == "train_sit")
async def train_sit(callback: CallbackQuery):
    await callback.answer()
    user_id = callback.from_user.id
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (user_id,))
    points = cursor.fetchone()[0]
    if points >= 5:
        cursor.execute("UPDATE users SET points = points - 5, pet_mood = min(100, pet_mood + 15) WHERE user_id = ?", (user_id,))
        conn.commit()
        await callback.message.edit_text("🎓 **Успех!** Питомец выучил 'Сидеть'! (-5 кармы, +15 настроения)", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 К питомцу", callback_data="game_tamagotchi")]]))
    else:
        await callback.answer("Недостаточно кармы!")

@dp.callback_query(F.data == "train_paw")
async def train_paw(callback: CallbackQuery):
    await callback.answer()
    user_id = callback.from_user.id
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (user_id,))
    points = cursor.fetchone()[0]
    if points >= 10:
        cursor.execute("UPDATE users SET points = points - 10, pet_mood = min(100, pet_mood + 25) WHERE user_id = ?", (user_id,))
        conn.commit()
        await callback.message.edit_text("🎓 **Отлично!** Питомец выучил 'Дай лапу'! (-10 кармы, +25 настроения)", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 К питомцу", callback_data="game_tamagotchi")]]))
    else:
        await callback.answer("Недостаточно кармы!")

@dp.callback_query(F.data == "tama_feed")
async def tama_feed(callback: CallbackQuery):
    await callback.answer("Ням-ням!")
    user_id = callback.from_user.id
    cursor.execute("UPDATE users SET pet_hunger = 100, pet_mood = min(100, pet_mood + 10), points = points + 5 WHERE user_id = ?", (user_id,))
    conn.commit()
    await tamagotchi_start(callback, None)

@dp.callback_query(F.data == "tama_walk")
async def tama_walk(callback: CallbackQuery):
    await callback.answer("Прогулка пошла на пользу!")
    user_id = callback.from_user.id
    cursor.execute("UPDATE users SET pet_hunger = max(0, pet_hunger - 15), pet_mood = min(100, pet_mood + 20), points = points + 3 WHERE user_id = ?", (user_id,))
    conn.commit()
    await tamagotchi_start(callback, None)

@dp.callback_query(F.data == "tama_sleep")
async def tama_sleep(callback: CallbackQuery):
    await callback.answer("Тссс...")
    await callback.message.edit_text("💤 **Питомец уснул.**\n\nОн набирается сил. Загляни позже!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 К питомцу", callback_data="game_tamagotchi")]]))

# --- ИГРА 3: ПРАВДА ИЛИ МИФ ---
MYTHS = [
    ("Собакам нельзя давать шоколад", True, "Шоколад содержит теобромин, смертельно опасный для собак."),
    ("Кошки всегда приземляются на лапы", False, "Это миф. Они могут травмироваться при падении с высоты."),
    ("Собаки видят мир черно-белым", False, "Они различают синий и желтый спектры."),
    ("У кошек 9 жизней", False, "Это миф, но они очень живучи."),
    ("Собаки могут чувствовать запах страха", True, "Они улавливают феромоны, связанные со стрессом."),
    ("Кошки не чувствуют сладкий вкус", True, "У них нет рецепторов к сладкому."),
    ("Собак можно кормить виноградом", False, "Виноград и изюм токсичны для почек собак."),
    ("Кошки спят около 16 часов в сутки", True, "Это норма для взрослых кошек."),
    ("Собаки понимают до 250 слов и жестов", True, "Это как у 2-летнего ребенка."),
    ("Кошки боятся воды", False, "Некоторые породы (мейн-кун) любят воду."),
    ("У собак потеют только подушечки лап", True, "Так они охлаждаются."),
    ("Собакам можно давать трубчатые кости", False, "Они могут расколоться и поранить кишечник."),
    ("У кошек есть третье веко", True, "Оно видно, когда кошка спит или болеет."),
    ("Собаки различают запахи в 1000 раз лучше людей", True, "Это правда."),
    ("Кошки не любят шум", True, "Они пугаются громких звуков."),
    ("Собакам можно давать лук и чеснок", False, "Они разрушают эритроциты."),
    ("Собаки видят сны", True, "Как и люди, они видят сны в фазе быстрого сна."),
    ("Кошки мурлычут только от удовольствия", False, "Мурлыканье также успокаивает и лечит."),
    ("Собаки могут запоминать лица людей", True, "Они узнают хозяев по лицу."),
    ("Кошки могут пить морскую воду", True, "В небольших количествах их почки справляются."),
    ("Собакам нельзя давать сырую рыбу", True, "Она может содержать паразитов."),
    ("У кошек 230 костей", True, "Это больше, чем у человека (206)."),
    ("Собаки могут улыбаться", True, "Они имитируют улыбку хозяина."),
    ("Кошки могут спать с открытыми глазами", True, "Они так отдыхают."),
    ("Собакам можно давать кофе", False, "Кофеин токсичен для собак."),
    ("Кошки царапают мебель, чтобы точить когти", True, "Это инстинкт."),
    ("Собаки могут выть от одиночества", True, "Они так выражают тревогу."),
    ("Кошки могут тереться о ноги, чтобы оставить запах", True, "Так они метят территорию."),
    ("Собакам можно давать остатки со стола", False, "Это вредно для их пищеварения."),
    ("Кошки могут спать на спине, когда чувствуют себя в безопасности", True, "Это признак доверия.")
]

@dp.callback_query(F.data == "game_myth")
async def myth_start(callback: CallbackQuery):
    await callback.answer()
    myth = random.choice(MYTHS)
    text, is_true, explanation = myth
    correct_flag = "right" if is_true else "false"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Правда ✅", callback_data=f"myth_ans_right_{correct_flag}")],
        [InlineKeyboardButton(text="Миф ❌", callback_data=f"myth_ans_false_{correct_flag}")]
    ])
    await callback.message.edit_text(f"🧠 **Правда или Миф**\n\n{text}?", reply_markup=kb)

@dp.callback_query(F.data.startswith("myth_ans_"))
async def myth_answer(callback: CallbackQuery):
    await callback.answer()
    parts = callback.data.split("_")
    user_choice = parts[2]
    correct_choice = parts[3]
    
    if user_choice == correct_choice:
        cursor.execute("UPDATE users SET points = points + 5 WHERE user_id = ?", (callback.from_user.id,))
        conn.commit()
        text = "✅ **Верно!** +5 кармы."
    else:
        text = "❌ **Ошибка!** Правильный ответ: " + ("Правда" if correct_choice == "right" else "Миф")
    
    await callback.message.edit_text(text + "\n\nХочешь еще вопрос?", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

# --- ИГРА 4: ОНЛАЙН-ВИКТОРИНА ---
QUIZ_QUESTIONS = [
    {"q": "Сколько лет живут кошки в среднем?", "options": ["5-7 лет", "10-15 лет", "20-25 лет"], "answer": 1},
    {"q": "Какое животное считается символом мудрости?", "options": ["Собака", "Сова", "Кошка"], "answer": 1},
    {"q": "Что нельзя давать собакам?", "options": ["Мясо", "Шоколад", "Воду"], "answer": 1},
    {"q": "Какая порода собак самая маленькая?", "options": ["Чихуахуа", "Мопс", "Пудель"], "answer": 0},
    {"q": "Сколько часов в сутки спят кошки?", "options": ["8-10", "12-14", "16-20"], "answer": 2},
    {"q": "Какое из этих растений опасно для кошек?", "options": ["Роза", "Лилия", "Ромашка"], "answer": 1},
    {"q": "Что означает, если собака виляет хвостом?", "options": ["Злость", "Радость", "Страх"], "answer": 1},
    {"q": "Какая порода кошек самая крупная?", "options": ["Мейн-кун", "Сфинкс", "Британская"], "answer": 0},
    {"q": "Что нельзя давать кошкам?", "options": ["Рыбу", "Молоко", "Мясо"], "answer": 1},
    {"q": "Сколько зубов у взрослой собаки?", "options": ["28", "42", "32"], "answer": 1},
    {"q": "Какое животное видит в темноте лучше всех?", "options": ["Собака", "Кошка", "Сова"], "answer": 1},
    {"q": "Какая порода собак считается самой умной?", "options": ["Бордер-колли", "Лабрадор", "Хаски"], "answer": 0},
    {"q": "Что означает, если кошка мурлычет?", "options": ["Злость", "Удовольствие", "Голод"], "answer": 1},
    {"q": "Какое из этих животных не является домашним?", "options": ["Хорек", "Волк", "Кролик"], "answer": 1},
    {"q": "Сколько лап у собаки?", "options": ["2", "4", "6"], "answer": 1},
    {"q": "Какая порода собак самая быстрая?", "options": ["Грейхаунд", "Овчарка", "Бульдог"], "answer": 0},
    {"q": "Какое из этих лакомств полезно для собак?", "options": ["Шоколад", "Морковь", "Виноград"], "answer": 1},
    {"q": "Сколько живут собаки в среднем?", "options": ["5-7 лет", "10-15 лет", "20-25 лет"], "answer": 1},
    {"q": "Какая порода кошек не имеет шерсти?", "options": ["Сфинкс", "Мейн-кун", "Персидская"], "answer": 0},
    {"q": "Что делать, если собака потерялась?", "options": ["Ждать", "Искать", "Кричать"], "answer": 1},
    {"q": "Какая порода собак самая большая?", "options": ["Немецкий дог", "Лабрадор", "Бульдог"], "answer": 0},
    {"q": "Сколько ушей у кошки?", "options": ["1", "2", "4"], "answer": 1},
    {"q": "Что любят есть кошки?", "options": ["Мясо", "Траву", "Фрукты"], "answer": 0},
    {"q": "Какая порода собак лучше всех плавает?", "options": ["Лабрадор", "Мопс", "Хаски"], "answer": 0},
    {"q": "Сколько глаз у собаки?", "options": ["1", "2", "3"], "answer": 1},
    {"q": "Что означает, если кошка шипит?", "options": ["Злость", "Радость", "Испуг"], "answer": 2},
    {"q": "Какое из этих животных может жить дома?", "options": ["Лев", "Тигр", "Кошка"], "answer": 2},
    {"q": "Сколько хвостов у кошки?", "options": ["0", "1", "2"], "answer": 1},
    {"q": "Что любят делать собаки?", "options": ["Гулять", "Спать", "Есть"], "answer": 0},
    {"q": "Какая порода собак самая пушистая?", "options": ["Пудель", "Чау-чау", "Хаски"], "answer": 1},
    {"q": "Как называется детеныш кошки?", "options": ["Щенок", "Котенок", "Малыш"], "answer": 1},
    {"q": "Как называется детеныш собаки?", "options": ["Щенок", "Котенок", "Малыш"], "answer": 0},
    {"q": "Что нужно делать с собакой каждый день?", "options": ["Гулять", "Купать", "Стричь"], "answer": 0},
    {"q": "Какая порода кошек самая популярная?", "options": ["Британская", "Мейн-кун", "Сфинкс"], "answer": 0},
    {"q": "Что нельзя делать с собакой?", "options": ["Кормить", "Бить", "Гулять"], "answer": 1},
    {"q": "Какая порода собак самая маленькая?", "options": ["Чихуахуа", "Пекинес", "Мопс"], "answer": 0},
    {"q": "Сколько лет живут собаки мелких пород?", "options": ["5-7", "10-15", "20-25"], "answer": 1},
    {"q": "Как называется наука о животных?", "options": ["Биология", "Зоология", "Экология"], "answer": 1},
    {"q": "Что едят кошки?", "options": ["Мясо", "Траву", "Все подряд"], "answer": 0},
    {"q": "Какая порода собак лучше всех охраняет?", "options": ["Овчарка", "Лабрадор", "Мопс"], "answer": 0},
    {"q": "Что нужно собаке для счастья?", "options": ["Игрушки", "Любовь", "Всё вышеперечисленное"], "answer": 2},
    {"q": "Какое из этих животных самое умное?", "options": ["Кошка", "Собака", "Попугай"], "answer": 1},
    {"q": "Что означает, если кошка приносит игрушку?", "options": ["Злость", "Игра", "Голод"], "answer": 1},
    {"q": "Какая порода кошек самая быстрая?", "options": ["Египетская мау", "Мейн-кун", "Британская"], "answer": 0},
    {"q": "Сколько живут кошки?", "options": ["5-10", "10-15", "15-20"], "answer": 2},
    {"q": "Что любят кошки?", "options": ["Спать", "Играть", "Все вышеперечисленное"], "answer": 2},
    {"q": "Какая порода собак самая популярная?", "options": ["Лабрадор", "Хаски", "Мопс"], "answer": 0},
    {"q": "Что делать, если у собаки высокая температура?", "options": ["Ждать", "Вести к врачу", "Дать таблетку"], "answer": 1},
    {"q": "Как называется дом для собаки?", "options": ["Будка", "Гнездо", "Нора"], "answer": 0},
    {"q": "Как называется дом для кошки?", "options": ["Будка", "Лежанка", "Нора"], "answer": 1}
]

@dp.callback_query(F.data == "game_quiz")
async def quiz_start(callback: CallbackQuery):
    await callback.answer()
    q = random.choice(QUIZ_QUESTIONS)
    options = q["options"].copy()
    correct_option = options[q["answer"]]
    random.shuffle(options)
    new_answer_index = options.index(correct_option)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=opt, callback_data=f"quiz_ans_{i}_{new_answer_index}")]
        for i, opt in enumerate(options)
    ])
    await callback.message.edit_text(f"⚡ **Онлайн-викторина**\n\n{q['q']}", reply_markup=kb)

@dp.callback_query(F.data.startswith("quiz_ans_"))
async def quiz_answer(callback: CallbackQuery):
    await callback.answer()
    parts = callback.data.split("_")
    chosen = int(parts[2])
    correct = int(parts[3])
    
    if chosen == correct:
        cursor.execute("UPDATE users SET points = points + 5 WHERE user_id = ?", (callback.from_user.id,))
        conn.commit()
        await callback.message.edit_text("✅ **Правильно!** +5 кармы. Ты настоящий знаток животных!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))
    else:
        await callback.message.edit_text("❌ **Неверно.** Но ты можешь попробовать ещё раз!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

# ============================================================
# СПИСОК, РЕШЕНО, ЖАЛОБА, СТАТИСТИКА, КАРМА, ДОНАТ
# ============================================================
@dp.message(Command("list"))
async def cmd_list(message: types.Message):
    kb = [
        [InlineKeyboardButton(text="📋 Все активные", callback_data="filter_all")],
        [InlineKeyboardButton(text="🐱 Котики", callback_data="filter_cat")],
        [InlineKeyboardButton(text="🐶 Собачки", callback_data="filter_dog")]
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

@dp.callback_query(F.data == "my_points")
async def my_points(callback: CallbackQuery):
    await callback.answer()
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (callback.from_user.id,))
    row = cursor.fetchone()
    points = row[0] if row else 0
    
    rank = "🥉 Новичок"
    if points > 50: rank = "🥈 Волонтёр"
    if points > 200: rank = "🥇 Защитник"
    if points > 500: rank = "👑 Легенда"
    
    await callback.message.answer(f"🏆 Ваша карма: {points} баллов.\nВаше звание: {rank}\n\nЗа каждое объявление вы получаете +10 баллов, а за игры — от +3 до +50!")

@dp.callback_query(F.data == "donate")
async def process_donate(callback: CallbackQuery):
    await callback.answer()
    await stars.send_invoice(
        bot, chat_id=callback.message.chat.id, 
        order_id=f"donate_{callback.from_user.id}_{callback.message.message_id}",
        amount=10, title="Поддержка проекта",
        description="Спасибо, что помогаете животным Ивацевичского района!"
    )
    await callback.message.answer("Счёт отправлен! Проверьте сообщение выше ⭐")

# ============================================================
# 🚨 ЗАГЛУШКА ДЛЯ RENDER
# ============================================================
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running")

def run_health_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(('0.0.0.0', port), HealthCheckHandler)
    server.serve_forever()

# ============================================================
# ЗАПУСК
# ============================================================
async def main():
    print("=" * 50)
    print("🐾 Бот 'Помощь животным Ивацевичского района' запущен!")
    print("📅 Дата запуска:", datetime.datetime.now().strftime("%d.%m.%Y %H:%M"))
    print("=" * 50)
    await dp.start_polling(bot)

if __name__ == "__main__":
    threading.Thread(target=run_health_server, daemon=True).start()
    asyncio.run(main())