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
# НАСТРОЙКИ (ЗАМЕНИ ТОКЕН!)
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
        mem_board TEXT,
        mem_open TEXT,
        mem_moves INTEGER DEFAULT 0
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

# ============================================================
# КЛАВИАТУРЫ
# ============================================================
def get_main_menu():
    kb = [
        [InlineKeyboardButton(text="🔴 Я ПОТЕРЯЛ ПИТОМЦА", callback_data="type_lost", style="danger")],
        [InlineKeyboardButton(text="🟢 Я НАШЕЛ ЖИВОТНОЕ", callback_data="type_found", style="success")],
        [InlineKeyboardButton(text="🎮 Игровой центр", callback_data="game_center")],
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
        [InlineKeyboardButton(text="🕵️ Квест: Спаси друга (10 уровней)", callback_data="game_quest")],
        [InlineKeyboardButton(text="🐱 Тамагочи", callback_data="game_tamagotchi")],
        [InlineKeyboardButton(text="🧠 Найди пару (4х4)", callback_data="game_memory")],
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

# --- ИГРА 1: КВЕСТ "СПАСИ ДРУГА" (10 УРОВНЕЙ) ---
@dp.callback_query(F.data == "game_quest")
async def quest_start(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Погладить", callback_data="q1_a"), InlineKeyboardButton(text="Покормить", callback_data="q1_b")],
        [InlineKeyboardButton(text="Позвонить в приют", callback_data="q1_c")]
    ])
    await callback.message.edit_text(
        "🕵️ **Квест: Спаси друга**\n\n"
        "Уровень 1: Ты видишь испуганного щенка на улице. Он дрожит. Что ты сделаешь?",
        reply_markup=kb, parse_mode="Markdown"
    )

@dp.callback_query(F.data == "q1_a")
async def q1_a(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Дать воды", callback_data="q2_a"), InlineKeyboardButton(text="Идти дальше", callback_data="q2_b")]
    ])
    await callback.message.edit_text(
        "Ты погладил щенка. Он успокоился, но хочет пить.\n"
        "Уровень 2: Щенок смотрит на тебя с надеждой. Что дальше?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q1_b")
async def q1_b(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Помыть", callback_data="q2_c"), InlineKeyboardButton(text="Забрать домой", callback_data="q2_d")]
    ])
    await callback.message.edit_text(
        "Щенок поел и повеселел, но он грязный и напуган.\n"
        "Уровень 2: Что будешь делать с ним?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q1_c")
async def q1_c(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Пойти с ним в приют", callback_data="q2_e"), InlineKeyboardButton(text="Оставить его тут", callback_data="q2_f")]
    ])
    await callback.message.edit_text(
        "Ты позвонил в приют, и они приехали.\n"
        "Уровень 2: Что ты сделаешь, пока они в пути?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q2_a")
async def q2_a(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Искать хозяина", callback_data="q3_a"), InlineKeyboardButton(text="Оставить в приюте", callback_data="q3_b")]
    ])
    await callback.message.edit_text(
        "Ты дал щенку воды. Он немного ожил.\n"
        "Уровень 3: Но тут ты понимаешь, что не можешь оставить его у себя. Что делать?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q2_b")
async def q2_b(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Вернуться к нему", callback_data="q3_c"), InlineKeyboardButton(text="Уйти навсегда", callback_data="q_end_bad")]
    ])
    await callback.message.edit_text(
        "Ты пошел дальше, но совесть не дает покоя. Ты оборачиваешься.\n"
        "Уровень 3: Щенок все еще там. Что ты сделаешь?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q2_c")
async def q2_c(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Оставить себе", callback_data="q3_d"), InlineKeyboardButton(text="Искать хозяев", callback_data="q3_e")]
    ])
    await callback.message.edit_text(
        "Ты помыл щенка. Теперь он выглядит как пушистый комочек!\n"
        "Уровень 3: Что ты сделаешь с этим чудом?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q2_d")
async def q2_d(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Купить ошейник", callback_data="q3_f"), InlineKeyboardButton(text="Просто оставить дома", callback_data="q3_g")]
    ])
    await callback.message.edit_text(
        "Ты забрал щенка домой. Он счастлив!\n"
        "Уровень 3: Но для собаки нужны принадлежности. Что будешь делать?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q2_e")
async def q2_e(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Помочь в приюте", callback_data="q3_h"), InlineKeyboardButton(text="Просто уйти", callback_data="q3_i")]
    ])
    await callback.message.edit_text(
        "Вы вместе с приютом приехали на место.\n"
        "Уровень 3: Тебе предлагают помочь в приюте. Согласишься?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q2_f")
async def q2_f(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Вернуться за ним", callback_data="q3_j"), InlineKeyboardButton(text="Оставить все как есть", callback_data="q_end_bad")]
    ])
    await callback.message.edit_text(
        "Ты оставил щенка, но приют не приехал.\n"
        "Уровень 3: Щенок один. Ты чувствуешь вину. Что дальше?",
        reply_markup=kb
    )

@dp.callback_query(F.data.startswith("q3_"))
async def q3_any(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(
        "Уровень 4: Ты принимаешь важное решение. Это меняет судьбу щенка.\n"
        "Продолжение следует... (Квест завершен на данном этапе, так как это демо-версия. Ты получаешь 30 баллов кармы за прохождение!)",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]])
    )
    cursor.execute("UPDATE users SET points = points + 30 WHERE user_id = ?", (callback.from_user.id,))
    conn.commit()

@dp.callback_query(F.data.startswith("q_end_"))
async def q_end(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(
        "🏁 **Квест завершен!**\n\n"
        "Твои решения привели к определенному финалу. Помни, что доброта всегда важна! +10 баллов кармы 🏆",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]])
    )
    cursor.execute("UPDATE users SET points = points + 10 WHERE user_id = ?", (callback.from_user.id,))
    conn.commit()

# --- ИГРА 2: ТАМАГОЧИ (Выбор и уход) ---
@dp.callback_query(F.data == "game_tamagotchi")
async def tamagotchi_start(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    user_id = callback.from_user.id
    cursor.execute("SELECT pet_name, pet_type, pet_char, pet_hunger FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    
    if not row or not row[0]:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🐱 Котик", callback_data="pet_cat")],
            [InlineKeyboardButton(text="🐶 Собачка", callback_data="pet_dog")]
        ])
        await callback.message.edit_text(
            "🐾 **Давай заведем питомца!**\n\nКого ты хочешь?",
            reply_markup=kb
        )
    else:
        pet_name, pet_type, pet_char, hunger = row
        hunger = max(0, hunger - 5)
        cursor.execute("UPDATE users SET pet_hunger = ? WHERE user_id = ?", (hunger, user_id))
        conn.commit()
        
        hunger_bar = "🟩" * (hunger // 10) + "⬜" * (10 - hunger // 10)
        type_emoji = "🐱" if pet_type == "cat" else "🐶"
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🍎 Покормить", callback_data="tama_feed")],
            [InlineKeyboardButton(text="🎾 Погулять", callback_data="tama_walk"), InlineKeyboardButton(text="🤚 Погладить", callback_data="tama_pet")],
            [InlineKeyboardButton(text="💤 Спать", callback_data="tama_sleep")],
            [InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]
        ])
        
        await callback.message.edit_text(
            f"{type_emoji} **Твой питомец: {pet_name}**\n"
            f"Характер: {pet_char}\n"
            f"Сытость: {hunger_bar} ({hunger}%)\n\n"
            f"Что будем делать?",
            reply_markup=kb, parse_mode="Markdown"
        )

@dp.callback_query(F.data.startswith("pet_"))
async def pet_type_chosen(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    pet_type = callback.data.split("_")[1]
    await state.update_data(pet_type=pet_type)
    await callback.message.edit_text("Отлично! Теперь напиши имя для своего питомца:")
    await state.set_state(Form.waiting_for_pet_name)

@dp.message(Form.waiting_for_pet_name)
async def pet_name_chosen(message: types.Message, state: FSMContext):
    await state.update_data(pet_name=message.text.strip()[:20])
    await message.answer("Супер! Теперь выбери характер питомца (например: Ласковый, Игривый, Независимый):")
    await state.set_state(Form.waiting_for_pet_char)

@dp.message(Form.waiting_for_pet_char)
async def pet_char_chosen(message: types.Message, state: FSMContext):
    pet_char = message.text.strip()[:20]
    data = await state.get_data()
    pet_name = data.get('pet_name')
    pet_type = data.get('pet_type')
    
    cursor.execute(
        "UPDATE users SET pet_name = ?, pet_type = ?, pet_char = ?, pet_hunger = 100 WHERE user_id = ?",
        (pet_name, pet_type, pet_char, message.from_user.id)
    )
    conn.commit()
    await state.clear()
    await message.answer(
        f"🎉 **Поздравляю!**\n\nТеперь у тебя есть {pet_name} ({pet_type}), с характером: {pet_char}. Заботься о нем!",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🐾 К питомцу", callback_data="game_tamagotchi")]])
    )

@dp.callback_query(F.data == "tama_feed")
async def tama_feed(callback: CallbackQuery):
    await callback.answer("Ням-ням!")
    user_id = callback.from_user.id
    cursor.execute("UPDATE users SET pet_hunger = 100, points = points + 5 WHERE user_id = ?", (user_id,))
    conn.commit()
    await tamagotchi_start(callback, None)

@dp.callback_query(F.data == "tama_walk")
async def tama_walk(callback: CallbackQuery):
    await callback.answer("Прогулка пошла на пользу!")
    user_id = callback.from_user.id
    cursor.execute("UPDATE users SET pet_hunger = max(0, pet_hunger - 10), points = points + 3 WHERE user_id = ?", (user_id,))
    conn.commit()
    await callback.message.edit_text(
        "🌳 **Вы погуляли!**\n\nПитомец нагулял аппетит (сытость -10%), но стал счастливее! +3 кармы.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 К питомцу", callback_data="game_tamagotchi")]])
    )

@dp.callback_query(F.data == "tama_pet")
async def tama_pet(callback: CallbackQuery):
    await callback.answer("Мур-р-р!")
    user_id = callback.from_user.id
    cursor.execute("UPDATE users SET points = points + 2 WHERE user_id = ?", (user_id,))
    conn.commit()
    await callback.message.edit_text(
        "🤚 **Ты погладил питомца.**\n\nОн мурчит и трется о твою руку. +2 кармы.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 К питомцу", callback_data="game_tamagotchi")]])
    )

@dp.callback_query(F.data == "tama_sleep")
async def tama_sleep(callback: CallbackQuery):
    await callback.answer("Тссс...")
    await callback.message.edit_text(
        "💤 **Питомец уснул.**\n\nОн набирается сил. Загляни позже!",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 К питомцу", callback_data="game_tamagotchi")]])
    )

# --- ИГРА 3: НАЙДИ ПАРУ (МЕМОРИ 4х4) ---
@dp.callback_query(F.data == "game_memory")
async def memory_start(callback: CallbackQuery):
    await callback.answer()
    user_id = callback.from_user.id
    emojis = ["🐶", "🐱", "🐭", "🐹", "🐰", "🦊", "🐻", "🐼"]
    board = emojis * 2
    random.shuffle(board)
    
    cursor.execute("UPDATE users SET mem_board = ?, mem_open = '', mem_moves = 0 WHERE user_id = ?", (",".join(board), user_id))
    conn.commit()
    await render_memory_board(callback.message, user_id)

async def render_memory_board(message: types.Message, user_id: int):
    cursor.execute("SELECT mem_board, mem_open, mem_moves FROM users WHERE user_id = ?", (user_id,))
    board_str, open_str, moves = cursor.fetchone()
    board = board_str.split(",")
    open_cards = open_str.split(",") if open_str else []
    
    kb = []
    row = []
    for i, emoji in enumerate(board):
        text = emoji if str(i) in open_cards else "❓"
        row.append(InlineKeyboardButton(text=text, callback_data=f"mem_flip_{i}"))
        if len(row) == 4:
            kb.append(row)
            row = []
            
    await message.edit_text(
        f"🧠 **Игра: Найди пару**\nХоды: {moves}\nНайди всех одинаковых животных:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb),
        parse_mode="Markdown"
    )

@dp.callback_query(F.data.startswith("mem_flip_"))
async def memory_flip(callback: CallbackQuery):
    await callback.answer()
    user_id = callback.from_user.id
    index = int(callback.data.split("_")[2])
    
    cursor.execute("SELECT mem_board, mem_open, mem_moves FROM users WHERE user_id = ?", (user_id,))
    board_str, open_str, moves = cursor.fetchone()
    board = board_str.split(",")
    open_cards = open_str.split(",") if open_str else []
    
    if str(index) in open_cards:
        return
    
    open_cards.append(str(index))
    
    if len(open_cards) == 2:
        i1, i2 = int(open_cards[0]), int(open_cards[1])
        if board[i1] == board[i2]:
            cursor.execute("UPDATE users SET mem_open = ?, mem_moves = mem_moves + 1, points = points + 2 WHERE user_id = ?", (",".join(open_cards), user_id))
            conn.commit()
            if len(open_cards) == 16:
                await callback.message.edit_text(
                    f"🎉 **ПОБЕДА!**\n\nТы нашел все пары за {moves + 1} ходов! +20 баллов кармы.",
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]])
                )
                cursor.execute("UPDATE users SET points = points + 20, mem_board = NULL WHERE user_id = ?", (user_id,))
                conn.commit()
                return
        else:
            open_cards = [] 
            cursor.execute("UPDATE users SET mem_moves = mem_moves + 1 WHERE user_id = ?", (user_id,))
            conn.commit()
    else:
        cursor.execute("UPDATE users SET mem_open = ? WHERE user_id = ?", (",".join(open_cards), user_id))
        conn.commit()
        
    await render_memory_board(callback.message, user_id)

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