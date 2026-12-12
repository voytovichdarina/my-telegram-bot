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

cursor.execute('''CREATE TABLE IF NOT EXISTS pets (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, type TEXT, kind TEXT, photo_id TEXT, breed TEXT, description TEXT, contact TEXT, status TEXT DEFAULT 'active', points INTEGER DEFAULT 0, date_added TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, points INTEGER DEFAULT 0, name TEXT, subscribed_kind TEXT, diary_entry TEXT, last_tip_index INTEGER DEFAULT 0)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS users_quest (user_id INTEGER PRIMARY KEY, current_node TEXT, cat_score INTEGER DEFAULT 50, dog_score INTEGER DEFAULT 50, health INTEGER DEFAULT 100, mood INTEGER DEFAULT 80)''')
conn.commit()

# ============================================================
# БОТ И ПЛАТЕЖИ
# ============================================================
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

STARS_SECRET = "my_super_secret_123"
async def check_payment(checkout: Checkout): pass
async def on_payment(payment: Payment, message: types.Message): await message.answer(f"🙏 Спасибо! {payment.amount} ⭐")
stars = StarsPayments(MemoryStorage(), secret=STARS_SECRET, check=check_payment, on_paid=on_payment)
stars.setup(dp)

# ============================================================
# СОСТОЯНИЯ
# ============================================================
class Form(StatesGroup):
    choosing_type = State(); choosing_kind = State(); waiting_for_photo = State()
    waiting_for_description = State(); waiting_for_contact = State(); waiting_for_diary = State()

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
        [InlineKeyboardButton(text="🆘 Совет от волонтера", callback_data="volunteer_advice")],
        [InlineKeyboardButton(text="🍪 Рецепты лакомств", callback_data="recipes")],
        [InlineKeyboardButton(text="📛 Генератор кличек", callback_data="name_generator")],
        [InlineKeyboardButton(text="📅 Конвертер возраста", callback_data="age_converter")],
        [InlineKeyboardButton(text="💡 Совет дня", callback_data="tip_of_day")],
        [InlineKeyboardButton(text="🏆 Моя карма", callback_data="my_points")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton(text="⭐ Поддержать проект", callback_data="donate")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

def get_pet_kind_menu():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🐱 Котик", callback_data="kind_cat")], [InlineKeyboardButton(text="🐶 Собачка", callback_data="kind_dog")], [InlineKeyboardButton(text="❓ Другое", callback_data="kind_other")]])

def get_skip_menu():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📸 Отправить фото", callback_data="send_photo")], [InlineKeyboardButton(text="⏭ Пропустить фото", callback_data="skip_photo")]])

def get_game_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🕵️ Квест: Котопес (RPG)", callback_data="game_catdog")],
        [InlineKeyboardButton(text="🧠 Правда или Миф", callback_data="game_myth")],
        [InlineKeyboardButton(text="⚡ Онлайн-викторина", callback_data="game_quiz")],
        [InlineKeyboardButton(text="🔙 Назад в меню", callback_data="back_to_menu")]
    ])

# ============================================================
# RPG-КВЕСТ "ОДИН ДЕНЬ ИЗ ЖИЗНИ КОТОПСА" (Глубокий)
# ============================================================
QUEST_NODES = {
    "start": {
        "text": "☀️ **07:00 утра.** Глаза открылись одновременно.\n\n🐶 Собачья голова хочет нестись к миске и грызть тапок.\n🐱 Кошачья голова требует лежать и презирать мир.\n\nЧто делаем?",
        "options": [
            {"text": "Рвануть к миске (Пес)", "next_node": "breakfast_dog", "effects": {"dog": 10, "cat": -5, "mood": 10}},
            {"text": "Вцепиться в ковер (Кот)", "next_node": "bed_war", "effects": {"cat": 10, "dog": -5, "mood": -10}},
            {"text": "Пойти боком (Компромисс)", "next_node": "walk_sideways", "effects": {"cat": 5, "dog": 5, "mood": 20, "health": -5}}
        ]
    },
    "breakfast_dog": {
        "text": "🍖 Ты съел паштет. Пес ликует. Кошачья голова брезгливо отворачивается. Звонок в дверь.",
        "options": [
            {"text": "Гавкнуть", "next_node": "door_dog", "effects": {"dog": 10, "mood": 5}},
            {"text": "Спрятаться", "next_node": "door_cat", "effects": {"cat": 10, "health": -10}}
        ]
    },
    "bed_war": {
        "text": "🛏️ Ты вцепился в ковер. Кот доволен, Пес скучает.",
        "options": [
            {"text": "Выпутаться и бежать", "next_node": "escape_dog", "effects": {"dog": 10, "health": -5}},
            {"text": "Лежать и страдать", "next_node": "suffer_cat", "effects": {"cat": 10, "mood": -5}}
        ]
    },
    "walk_sideways": {
        "text": "🚶‍♂️ Ты пошел боком. Навстречу соседский пес.",
        "options": [
            {"text": "Играть", "next_node": "meet_dog", "effects": {"dog": 15, "mood": 15}},
            {"text": "Залезть на дерево", "next_node": "tree_cat", "effects": {"cat": 15, "health": -5}}
        ]
    },
    "door_dog": {
        "text": "🚪 Почтальон! Пес в восторге.",
        "options": [
            {"text": "Укусить", "next_node": "chaos_bite", "effects": {"dog": 10, "health": -20}},
            {"text": "Обнюхать", "next_node": "harmony_post", "effects": {"dog": 5, "cat": 5}}
        ]
    },
    "door_cat": {
        "text": "🚪 Ты спрятался под диван.",
        "options": [
            {"text": "Сидеть тихо", "next_node": "cat_win", "effects": {"cat": 15}},
            {"text": "Выглянуть", "next_node": "harmony_post", "effects": {"cat": 5, "dog": 5}}
        ]
    },
    "escape_dog": {
        "text": "🏃 Ты выпутался. Пес хочет на улицу.",
        "options": [
            {"text": "Бежать", "next_node": "dog_win", "effects": {"dog": 20, "mood": 15}},
            {"text": "Остаться", "next_node": "harmony_post", "effects": {"cat": 5, "dog": 5}}
        ]
    },
    "suffer_cat": {
        "text": "😿 Ты лежишь в ковре.",
        "options": [
            {"text": "Спать", "next_node": "cat_win", "effects": {"cat": 20, "mood": -5}},
            {"text": "Встать", "next_node": "harmony_post", "effects": {"cat": 5, "dog": 5}}
        ]
    },
    "meet_dog": {
        "text": "🐕 Соседский пес предлагает играть.",
        "options": [
            {"text": "Играть", "next_node": "dog_win", "effects": {"dog": 20, "mood": 20}},
            {"text": "Уйти", "next_node": "cat_win", "effects": {"cat": 10, "mood": -5}}
        ]
    },
    "tree_cat": {
        "text": "🌳 Ты на дереве. Кот доволен.",
        "options": [
            {"text": "Сидеть", "next_node": "cat_win", "effects": {"cat": 20, "mood": 10}},
            {"text": "Спуститься", "next_node": "harmony_post", "effects": {"cat": 5, "dog": 5}}
        ]
    },
    "chaos_bite": {
        "text": "💥 Ты укусил почтальона! Хозяин в ярости.",
        "options": [
            {"text": "Бежать", "next_node": "end_chaos", "effects": {"health": -30}},
            {"text": "Спрятаться", "next_node": "end_chaos", "effects": {"health": -20}}
        ]
    },
    "harmony_post": {
        "text": "🕊️ Ты нашел баланс. День прошел спокойно.",
        "options": [{"text": "Завершить день", "next_node": "end_harmony", "effects": {}}]
    },
    "end_harmony": {"text": "🏆 **ИДЕАЛЬНАЯ ГАРМОНИЯ!** Ты нашел баланс.", "options": []},
    "cat_win": {"text": "🐱 **ДОМИНИРОВАНИЕ КОТА!** Весь день спал.", "options": []},
    "dog_win": {"text": "🐶 **ДОМИНИРОВАНИЕ ПСА!** Весь день бегал.", "options": []},
    "end_chaos": {"text": "💥 **ПОЛНЫЙ ХАОС!** Ты разгромил дом. Гейм-овер.", "options": []}
}

def get_quest_stats(user_id):
    cursor.execute("SELECT current_node, cat_score, dog_score, health, mood FROM users_quest WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    return {"node": row[0], "cat": row[1], "dog": row[2], "health": row[3], "mood": row[4]} if row else None

def save_quest_stats(user_id, node, cat, dog, health, mood):
    cursor.execute('''INSERT INTO users_quest (user_id, current_node, cat_score, dog_score, health, mood) VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET current_node=excluded.current_node, cat_score=excluded.cat_score, dog_score=excluded.dog_score, health=excluded.health, mood=excluded.mood''', (user_id, node, cat, dog, health, mood))
    conn.commit()

def build_status_bar(cat, dog, health, mood):
    cat = max(0, min(100, cat)); dog = max(0, min(100, dog)); health = max(0, min(100, health)); mood = max(0, min(100, mood))
    return f"🐱 Кот: {cat}% | 🐶 Пес: {dog}%\n❤️ Здоровье: {health}% | 😊 Настроение: {mood}%\n━━━━━━━━━━━━━━━━━━\n"

def get_quest_keyboard(node_id):
    node = QUEST_NODES.get(node_id)
    if not node or not node["options"]:
        return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]])
    buttons = []
    for i, opt in enumerate(node["options"]):
        buttons.append([InlineKeyboardButton(text=opt["text"], callback_data=f"q_{node_id}_{i}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

@dp.callback_query(F.data == "game_catdog")
async def start_quest(callback: CallbackQuery):
    await callback.answer()
    save_quest_stats(callback.from_user.id, "start", 50, 50, 100, 80)
    stats = get_quest_stats(callback.from_user.id)
    text = build_status_bar(stats['cat'], stats['dog'], stats['health'], stats['mood']) + QUEST_NODES["start"]["text"]
    await callback.message.edit_text(text, reply_markup=get_quest_keyboard("start"), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("q_"))
async def process_quest_choice(callback: CallbackQuery):
    user_id = callback.from_user.id
    data = callback.data.split("_")
    if len(data) != 3: return
    current_node_id = data[1]; option_index = int(data[2])
    
    stats = get_quest_stats(user_id)
    if not stats: await callback.answer("Нажми 'Квест: Котопес'"); return

    node = QUEST_NODES.get(current_node_id)
    if not node or option_index >= len(node["options"]): return
        
    option = node["options"][option_index]
    next_node_id = option["next_node"]
    effects = option.get("effects", {})

    new_cat = stats['cat'] + effects.get("cat", 0)
    new_dog = stats['dog'] + effects.get("dog", 0)
    new_health = stats['health'] + effects.get("health", 0)
    new_mood = stats['mood'] + effects.get("mood", 0)
    
    if new_health <= 0 or new_mood <= 0:
        next_node_id = "end_chaos"; new_health = max(0, new_health); new_mood = max(0, new_mood)

    save_quest_stats(user_id, next_node_id, new_cat, new_dog, new_health, new_mood)
    new_node = QUEST_NODES.get(next_node_id)
    text = build_status_bar(new_cat, new_dog, new_health, new_mood) + new_node["text"]
    
    try:
        await callback.message.edit_text(text, reply_markup=get_quest_keyboard(next_node_id), parse_mode="Markdown")
    except Exception: pass
    await callback.answer()

# ============================================================
# ХЕНДЛЕРЫ (СТАРТ, АНКЕТЫ)
# ============================================================
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    cursor.execute("INSERT OR IGNORE INTO users (user_id, name) VALUES (?, ?)", (message.from_user.id, message.from_user.first_name))
    conn.commit()
    welcome_text = f"👋 Здравствуйте, {message.from_user.first_name}!\n\n🐾 Это бот для помощи животным Ивацевичского района.\n\nВыберите действие 👇"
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
    if callback.data == "type_lost": await state.update_data(type="lost"); text = "😔 Кто потерялся?"
    else: await state.update_data(type="found"); text = "🙏 Кого вы нашли?"
    await callback.message.edit_text(text, reply_markup=get_pet_kind_menu())
    await state.set_state(Form.choosing_kind)

@dp.callback_query(Form.choosing_kind, F.data.startswith("kind_"))
async def process_kind(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    kind_map = {"kind_cat": "cat", "kind_dog": "dog", "kind_other": "other"}
    await state.update_data(kind=kind_map[callback.data])
    await callback.message.edit_text("Пришлите ФОТО или пропустите шаг.", reply_markup=get_skip_menu())
    await state.set_state(Form.waiting_for_photo)

@dp.callback_query(F.data == "skip_photo")
async def skip_photo(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.update_data(photo_id=None, breed="Не указана")
    await callback.message.edit_text("Напишите описание.")
    await state.set_state(Form.waiting_for_description)

@dp.message(Form.waiting_for_photo, F.photo)
async def process_photo(message: types.Message, state: FSMContext):
    await state.update_data(photo_id=message.photo[-1].file_id, breed="Собака/Кошка")
    await message.answer("Фото принято! Напишите описание.")
    await state.set_state(Form.waiting_for_description)

@dp.message(Form.waiting_for_description)
async def process_description(message: types.Message, state: FSMContext):
    await state.update_data(description=message.text)
    await message.answer("Напишите контакты.")
    await state.set_state(Form.waiting_for_contact)

@dp.message(Form.waiting_for_contact)
async def process_contact(message: types.Message, state: FSMContext):
    ud = await state.get_data()
    cursor.execute("INSERT INTO pets (user_id, type, kind, photo_id, breed, description, contact) VALUES (?, ?, ?, ?, ?, ?, ?)", (message.from_user.id, ud['type'], ud.get('kind', 'other'), ud.get('photo_id'), ud.get('breed'), ud['description'], message.text))
    conn.commit()
    cursor.execute("UPDATE users SET points = points + 10 WHERE user_id = ?", (message.from_user.id,))
    conn.commit()
    await message.answer("✅ Объявление опубликовано! +10 кармы.", reply_markup=get_main_menu())
    await state.clear()

# ============================================================
# ДНЕВНИК, АДРЕСА, РЕЦЕПТЫ, ГЕНЕРАТОР, ВОЗРАСТ, СОВЕТ
# ============================================================
@dp.callback_query(F.data == "diary")
async def diary(c: CallbackQuery):
    await c.answer()
    cursor.execute("SELECT diary_entry FROM users WHERE user_id = ?", (c.from_user.id,))
    txt = cursor.fetchone()[0] or "Пусто"
    await c.message.edit_text(f"📔 Дневник:\n\n{txt}", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✍️ Новая запись", callback_data="diary_new")], [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]]))

@dp.callback_query(F.data == "diary_new")
async def diary_new(c: CallbackQuery, state: FSMContext):
    await c.answer()
    await c.message.edit_text("Напиши запись:")
    await state.set_state(Form.waiting_for_diary)

@dp.message(Form.waiting_for_diary)
async def save_diary(m: types.Message, state: FSMContext):
    date_str = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    full = f"[{date_str}] {m.text[:500]}"
    cursor.execute("SELECT diary_entry FROM users WHERE user_id = ?", (m.from_user.id,))
    old = cursor.fetchone()[0] or ""
    cursor.execute("UPDATE users SET diary_entry = ? WHERE user_id = ?", (full + "\n\n" + old, m.from_user.id))
    conn.commit()
    await state.clear()
    await m.answer("✅ Записано!", reply_markup=get_main_menu())

@dp.callback_query(F.data == "addresses")
async def addr(c: CallbackQuery):
    await c.answer()
    txt = "🏥 **Адреса:**\n\nВетклиники:\n1. ул. Лесная, 3\n2. ул. Медовая, 11\n\nЗоомагазины:\n• ул. Депутатская, 47\n• ул. Почтовая, 9\n\nПриют: ул. Сикорского, 5\nВолонтеры: Ольга 8033-323-44-40"
    await c.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]]), parse_mode="Markdown")

RECIPES = [("Печенье", "Морковь + овсянка."), ("Чипсы", "Курица сушеная."), ("Десерт", "Творог + кефир."), ("Шарики", "Рыба + яйцо."), ("Тыква", "Тыква + овсянка."), ("Лед", "Кефир заморозить."), ("Банан", "Банан + овсянка."), ("Печень", "Печень + морковь."), ("Яблоко", "Яблоко сушеное."), ("Гречка", "Гречка + яйцо.")]
@dp.callback_query(F.data == "recipes")
async def rec(c: CallbackQuery):
    await c.answer()
    r = random.choice(RECIPES)
    await c.message.edit_text(f"🍪 **{r[0]}**\n\n{r[1]}", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔄 Еще", callback_data="recipes")], [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]]), parse_mode="Markdown")

@dp.callback_query(F.data == "name_generator")
async def gen(c: CallbackQuery):
    await c.answer()
    names = random.sample(["Барсик", "Мурзик", "Шарик", "Рекс", "Луна", "Макс", "Ева", "Чарли"], 3)
    await c.message.edit_text(f"📛 Клички:\n\n" + "\n".join(names), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔄 Еще", callback_data="name_generator")], [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]]))

@dp.callback_query(F.data == "age_converter")
async def age(c: CallbackQuery):
    await c.answer()
    await c.message.edit_text("📅 1 год кошки = 15 лет человека.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]]))

@dp.callback_query(F.data == "tip_of_day")
async def tip(c: CallbackQuery):
    await c.answer()
    await c.message.edit_text("💡 Не кормите кошек молоком!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]]))

@dp.callback_query(F.data == "my_points")
async def points(c: CallbackQuery):
    await c.answer()
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (c.from_user.id,))
    p = cursor.fetchone()[0] or 0
    await c.message.answer(f"🏆 Карма: {p}")

@dp.callback_query(F.data == "stats")
async def stats(c: CallbackQuery):
    await c.answer()
    cursor.execute("SELECT COUNT(*) FROM pets WHERE status = 'active'")
    await c.message.answer(f"📊 Объявлений: {cursor.fetchone()[0]}")

@dp.callback_query(F.data == "donate")
async def donate(c: CallbackQuery):
    await c.answer()
    await stars.send_invoice(bot, chat_id=c.message.chat.id, order_id=f"d_{c.from_user.id}", amount=10, title="Донат", description="Спасибо!")
    await c.message.answer("Счёт отправлен!")

# ============================================================
# ИГРОВОЙ ЦЕНТР (Правда/Миф, Викторина)
# ============================================================
@dp.callback_query(F.data == "game_center")
async def gc(c: CallbackQuery):
    await c.answer()
    await c.message.edit_text("🎮 Игровой центр:", reply_markup=get_game_menu())

@dp.callback_query(F.data == "game_myth")
async def myth(c: CallbackQuery):
    await c.answer()
    await c.message.edit_text("🧠 Собакам можно шоколад?", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Правда", callback_data="m_t"), InlineKeyboardButton(text="Миф", callback_data="m_f")], [InlineKeyboardButton(text="🔙 Назад", callback_data="game_center")]]))

@dp.callback_query(F.data.startswith("m_"))
async def myth_ans(c: CallbackQuery):
    await c.answer("Верно! Шоколад смертелен для собак." if c.data == "m_f" else "Ошибка!")
    await c.message.edit_text("Играй еще!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

@dp.callback_query(F.data == "game_quiz")
async def quiz(c: CallbackQuery):
    await c.answer()
    await c.message.edit_text("⚡ Сколько лет живут кошки?", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="5-7", callback_data="q_w"), InlineKeyboardButton(text="10-15", callback_data="q_r")], [InlineKeyboardButton(text="🔙 Назад", callback_data="game_center")]]))

@dp.callback_query(F.data.startswith("q_"))
async def quiz_ans(c: CallbackQuery):
    await c.answer("Верно!" if c.data == "q_r" else "Неверно!")
    await c.message.edit_text("Играй еще!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

# ============================================================
# СПИСОК ОБЪЯВЛЕНИЙ
# ============================================================
@dp.message(Command("list"))
async def cmd_list(message: types.Message):
    kb = [[InlineKeyboardButton(text="📋 Все", callback_data="f_all")], [InlineKeyboardButton(text="🐱 Коты", callback_data="f_cat")], [InlineKeyboardButton(text="🐶 Псы", callback_data="f_dog")]]
    await message.answer("Фильтр:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))

@dp.callback_query(F.data.startswith("f_"))
async def f_list(c: CallbackQuery):
    await c.answer()
    ft = c.data.split("_")[1]
    if ft == "all": cursor.execute("SELECT id, type, kind, photo_id, breed, description, contact FROM pets WHERE status = 'active'")
    else: cursor.execute("SELECT id, type, kind, photo_id, breed, description, contact FROM pets WHERE status = 'active' AND kind = ?", (ft,))
    rows = cursor.fetchall()
    if not rows: await c.message.edit_text("Пусто."); return
    await c.message.edit_text(f"Найдено: {len(rows)}")
    for r in rows:
        cap = f"{'🔴' if r[1]=='lost' else '🟢'} {r[3] if r[3] else '🐾'}\nПорода: {r[4]}\n{r[5]}\n📞 {r[6]}"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Найден", callback_data=f"res_{r[0]}")]])
        if r[3]: await c.message.answer_photo(photo=r[3], caption=cap, reply_markup=kb)
        else: await c.message.answer(cap, reply_markup=kb)

@dp.callback_query(F.data.startswith("res_"))
async def res_pet(c: CallbackQuery):
    await c.answer("Архивировано!")
    pid = int(c.data.split("_")[1])
    cursor.execute("UPDATE pets SET status = 'resolved' WHERE id = ? AND user_id = ?", (pid, c.from_user.id))
    conn.commit()

# ============================================================
# 🚨 ЗАГЛУШКА ДЛЯ RENDER
# ============================================================
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"Bot is running")

def run_health_server():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(('0.0.0.0', port), HealthCheckHandler).serve_forever()

async def main():
    print("Бот запущен!")
    threading.Thread(target=run_health_server, daemon=True).start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())