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
cursor.execute('''CREATE TABLE IF NOT EXISTS memory_game (user_id INTEGER PRIMARY KEY, board TEXT, open_cards TEXT, moves INTEGER DEFAULT 0)''')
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
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐱 Котик", callback_data="kind_cat")],
        [InlineKeyboardButton(text="🐶 Собачка", callback_data="kind_dog")],
        [InlineKeyboardButton(text="❓ Другое", callback_data="kind_other")]
    ])

def get_skip_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📸 Отправить фото", callback_data="send_photo")],
        [InlineKeyboardButton(text="⏭ Пропустить фото", callback_data="skip_photo")]
    ])

def get_game_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🕵️ Квест: Спаси друга", callback_data="game_quest")],
        [InlineKeyboardButton(text="🧠 Мемори (4х4)", callback_data="game_memory")],
        [InlineKeyboardButton(text="⚖️ Правда или Миф", callback_data="game_myth")],
        [InlineKeyboardButton(text="⚡ Викторина", callback_data="game_quiz")],
        [InlineKeyboardButton(text="🔙 Назад в меню", callback_data="back_to_menu")]
    ])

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
# ДНЕВНИК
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

# ============================================================
# АДРЕСА
# ============================================================
@dp.callback_query(F.data == "addresses")
async def addr(c: CallbackQuery):
    await c.answer()
    txt = (
        "🏥 **Адреса в Ивацевичах**\n\n"
        "Ветклиники:\n1. ул. Лесная, 3\n2. ул. Медовая, 11\n\n"
        "Зоомагазины:\n• ул. Депутатская, 47\n• ул. Почтовая, 9\n\n"
        "Приют: ул. Сикорского, 5\n📞 Ольга: 8033-323-44-40"
    )
    await c.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]]), parse_mode="Markdown")

# ============================================================
# СОВЕТ ОТ ВОЛОНТЕРА (8 ситуаций)
# ============================================================
@dp.callback_query(F.data == "volunteer_advice")
async def volunteer_advice(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐱 Нашел котенка", callback_data="adv_kitten")],
        [InlineKeyboardButton(text="🐶 Собака поранила лапу", callback_data="adv_paw")],
        [InlineKeyboardButton(text="🐕 Щенок грызет мебель", callback_data="adv_chew")],
        [InlineKeyboardButton(text="🐈 Кошка не ест", callback_data="adv_eat")],
        [InlineKeyboardButton(text="🐢 Нашел черепаху", callback_data="adv_turtle")],
        [InlineKeyboardButton(text="🐦 Птенец выпал из гнезда", callback_data="adv_bird")],
        [InlineKeyboardButton(text="🐕 Собака боится грозы", callback_data="adv_storm")],
        [InlineKeyboardButton(text="🐈 Кошка дерет мебель", callback_data="adv_scratch")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]
    ])
    await c.message.edit_text("🆘 **Совет от волонтера**\n\nВыбери ситуацию:", reply_markup=kb)

@dp.callback_query(F.data.startswith("adv_"))
async def volunteer_advice_text(c: CallbackQuery):
    await c.answer()
    t = c.data.split("_")[1]
    if t == "kitten":
        txt = "🐱 **Нашел котенка**\n\n1. Осмотри: грязный, плачет? Нужна помощь.\n2. Возьми домой (коробка, тепло).\n3. Дай воды (не молока!).\n4. Позвони волонтерам (Ольга 8033-323-44-40).\n5. Размести объявление в боте."
    elif t == "paw":
        txt = "🐶 **Собака поранила лапу**\n\n1. Успокой.\n2. Промой перекисью.\n3. Обработай края йодом.\n4. Наложи бинт (не вату!).\n5. Если глубокая — к врачу!"
    elif t == "chew":
        txt = "🐕 **Щенок грызет мебель**\n\n1. Не ругай.\n2. Убери провода.\n3. Купи игрушки.\n4. Гуляй больше.\n5. Переключай внимание."
    elif t == "eat":
        txt = "🐈 **Кошка не ест**\n\n1. Проверь воду.\n2. Проверь корм.\n3. Осмотри на болезнь.\n4. Стресс?\n5. Если >24ч — к врачу!"
    elif t == "turtle":
        txt = "🐢 **Нашел черепаху**\n\n1. Не пугай.\n2. Помести в контейнер с водой.\n3. Не корми без консультации.\n4. Позвони в приют."
    elif t == "bird":
        txt = "🐦 **Птенец выпал**\n\n1. Не трогай голыми руками.\n2. Посади в коробку.\n3. Не пои.\n4. Ищи гнездо или звони волонтерам."
    elif t == "storm":
        txt = "🐕 **Собака боится грозы**\n\n1. Закрой шторы.\n2. Включи музыку.\n3. Не успокаивай чрезмерно.\n4. Дай место для укрытия."
    else:
        txt = "🐈 **Кошка дерет мебель**\n\n1. Купи когтеточку.\n2. Поставь рядом с мебелью.\n3. Поощряй лакомством."
    await c.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🆘 Другой совет", callback_data="volunteer_advice")], [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]]), parse_mode="Markdown")

# ============================================================
# РЕЦЕПТЫ (Объемные)
# ============================================================
RECIPES = [
    ("Печенье из моркови", "🥕 Ингредиенты: 1 морковь, 1 стакан овсянки, 1 яйцо.\n\nПриготовление: Натри морковь, смешай с овсянкой и яйцом. Сформируй печенье и выпекай 20 минут при 180°C."),
    ("Куриные чипсы", "🍗 Ингредиенты: 1 куриная грудка.\n\nПриготовление: Нарежь грудку тонкими ломтиками. Выложи на противень и суши в духовке 1 час при 100°C."),
    ("Творожный десерт", "🧀 Ингредиенты: 200 г творога, 50 мл кефира, 1 ч.л. меда.\n\nПриготовление: Взбей все блендером. Разложи по формочкам и заморозь на 2 часа."),
    ("Печенье из яблок", "🍎 Ингредиенты: 1 яблоко, 1 стакан овсянки, щепотка корицы.\n\nПриготовление: Натри яблоко, смешай с овсянкой. Выпекай 15 минут при 180°C."),
    ("Рыбные шарики", "🐟 Ингредиенты: 200 г вареной рыбы, 1 яйцо, 2 ст.л. муки.\n\nПриготовление: Измельчи рыбу, смешай с яйцом и мукой. Скатай шарики и отвари 5 минут."),
    ("Печенье из тыквы", "🎃 Ингредиенты: 200 г тыквы, 1 стакан овсянки, 1 яйцо.\n\nПриготовление: Отвари тыкву, измельчи. Смешай с овсянкой и яйцом. Запекай 25 минут."),
    ("Кефирный лед", "🥛 Ингредиенты: 200 мл кефира.\n\nПриготовление: Разлей кефир по формочкам для льда и заморозь. Отлично для жаркой погоды!"),
    ("Печенье из банана", "🍌 Ингредиенты: 1 банан, 1 стакан овсянки.\n\nПриготовление: Разомни банан, смешай с овсянкой. Выпекай 15 минут при 180°C."),
    ("Мясные палочки", "🥩 Ингредиенты: 300 г говядины.\n\nПриготовление: Нарежь мясо полосками. Суши в духовке 1.5 часа при 90°C."),
    ("Творожные шарики", "🧀 Ингредиенты: 200 г творога, 1 яйцо, зелень.\n\nПриготовление: Смешай, скатай шарики. Охлади в холодильнике 1 час."),
    ("Печенье из гречки", "🌾 Ингредиенты: 1 стакан гречки, 1 яйцо, 1 морковь.\n\nПриготовление: Отвари гречку, натри морковь. Смешай и выпекай 20 минут."),
    ("Куриное суфле", "🍗 Ингредиенты: 200 г курицы, 1 яйцо, 1 ст.л. муки.\n\nПриготовление: Измельчи курицу, смешай. Запекай 30 минут при 180°C."),
    ("Лакомство из печени", "🥩 Ингредиенты: 200 г печени, 1 морковь, 1 яйцо.\n\nПриготовление: Отвари печень и морковь, измельчи. Смешай с яйцом."),
    ("Яблочные чипсы", "🍎 Ингредиенты: 2 яблока.\n\nПриготовление: Нарежь яблоки кружочками, удали семечки. Суши в духовке 1 час при 100°C."),
    ("Овсяное печенье", "🌾 Ингредиенты: 1 стакан овсянки, 100 мл кефира, 1 яйцо.\n\nПриготовление: Смешай, дай постоять 10 минут. Выпекай 20 минут при 180°C.")
]

@dp.callback_query(F.data == "recipes")
async def recipes(c: CallbackQuery):
    await c.answer()
    r = random.choice(RECIPES)
    await c.message.edit_text(f"🍪 **{r[0]}**\n\n{r[1]}", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔄 Другой", callback_data="recipes")], [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]]), parse_mode="Markdown")

# ============================================================
# ГЕНЕРАТОР КЛИЧЕК (Много)
# ============================================================
CAT_M = ["Барсик", "Мурзик", "Васька", "Рыжик", "Пушок", "Тимофей", "Маркиз", "Леопольд", "Кузя", "Феликс", "Гарфилд", "Оскар", "Персик", "Симба", "Тишка", "Бублик", "Кекс", "Лунтик", "Мистер", "Босс", "Шериф", "Альф", "Джек", "Макс", "Чарли"]
CAT_F = ["Мурка", "Ласка", "Багира", "Клеопатра", "Муся", "Плюша", "Ася", "Тося", "Клякса", "Панда", "Мила", "Кнопа", "Бусинка", "Ириска", "Карамелька", "Пуся", "Соня", "Тучка", "Фрося", "Ева", "Луна", "Звезда", "Сонька", "Рыся", "Дымка"]
DOG_M = ["Шарик", "Бобик", "Тузик", "Рекс", "Джек", "Макс", "Чарли", "Бим", "Арчи", "Бадди", "Тоби", "Лорд", "Барон", "Цезарь", "Найт", "Вольф", "Тайсон", "Рокки", "Спайк", "Оскар", "Мухтар", "Джон", "Сэм", "Бакс", "Фред"]
DOG_F = ["Жучка", "Лайка", "Белка", "Стрелка", "Дина", "Лада", "Ева", "Молли", "Бэлла", "Луна", "Соня", "Кира", "Гера", "Ася", "Джесси", "Рокси", "Ника", "Тося", "Майя", "Пума", "Боня", "Зара", "Ириска", "Кнопа", "Мия"]

@dp.callback_query(F.data == "name_generator")
async def name_gen(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐱 Кот", callback_data="gen_cat_m"), InlineKeyboardButton(text="🐱 Кошка", callback_data="gen_cat_f")],
        [InlineKeyboardButton(text="🐶 Пес", callback_data="gen_dog_m"), InlineKeyboardButton(text="🐶 Собака", callback_data="gen_dog_f")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]
    ])
    await c.message.edit_text("📛 Кого?", reply_markup=kb)

@dp.callback_query(F.data.startswith("gen_"))
async def name_gen_res(c: CallbackQuery):
    await c.answer()
    g = c.data.split("_")[1]
    if g == "cat_m": n = random.sample(CAT_M, 3); t = "Коту"
    elif g == "cat_f": n = random.sample(CAT_F, 3); t = "Кошке"
    elif g == "dog_m": n = random.sample(DOG_M, 3); t = "Псу"
    else: n = random.sample(DOG_F, 3); t = "Собаке"
    await c.message.edit_text(f"📛 Клички для {t}:\n\n" + "\n".join(n), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔄 Еще", callback_data=c.data)], [InlineKeyboardButton(text="🔙 Назад", callback_data="name_generator")]]))

# ============================================================
# КОНВЕРТЕР ВОЗРАСТА (Подробный)
# ============================================================
@dp.callback_query(F.data == "age_converter")
async def age_conv(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐱 Кошка", callback_data="age_cat")],
        [InlineKeyboardButton(text="🐶 Собака", callback_data="age_dog")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]
    ])
    await c.message.edit_text("📅 Для кого?", reply_markup=kb)

@dp.callback_query(F.data.startswith("age_"))
async def age_conv_res(c: CallbackQuery):
    await c.answer()
    if c.data == "age_cat":
        txt = (
            "🐱 **Возраст кошки:**\n\n"
            "1 год = 15 лет\n"
            "2 года = 24 года\n"
            "3 года = 28 лет\n"
            "4 года = 32 года\n"
            "5 лет = 36 лет\n"
            "6 лет = 40 лет\n"
            "7 лет = 44 года\n"
            "8 лет = 48 лет\n"
            "9 лет = 52 года\n"
            "10 лет = 56 лет\n"
            "11 лет = 60 лет\n"
            "12 лет = 64 года\n"
            "13 лет = 68 лет\n"
            "14 лет = 72 года\n"
            "15 лет = 76 лет\n"
            "16 лет = 80 лет\n"
            "17 лет = 84 года\n"
            "18 лет = 88 лет\n"
            "19 лет = 92 года\n"
            "20 лет = 96 лет"
        )
    else:
        txt = (
            "🐶 **Возраст собаки:**\n\n"
            "1 год = 15 лет\n"
            "2 года = 24 года\n"
            "3 года = 28 лет\n"
            "4 года = 32 года\n"
            "5 лет = 36 лет\n"
            "6 лет = 40 лет\n"
            "7 лет = 44 года\n"
            "8 лет = 48 лет\n"
            "9 лет = 52 года\n"
            "10 лет = 56 лет\n"
            "11 лет = 60 лет\n"
            "12 лет = 64 года\n"
            "13 лет = 68 лет\n"
            "14 лет = 72 года\n"
            "15 лет = 76 лет\n"
            "16 лет = 80 лет\n"
            "17 лет = 84 года\n"
            "18 лет = 88 лет\n"
            "19 лет = 92 года\n"
            "20 лет = 96 лет"
        )
    await c.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="age_converter")]]), parse_mode="Markdown")

# ============================================================
# СОВЕТ ДНЯ
# ============================================================
FACTS = [
    "Не кормите кошек молоком.", "Собакам нужны прогулки.", "Шоколад смертелен для собак!",
    "Проверяйте уши и глаза.", "Игрушки снимают стресс.", "Кошки мурлычут для успокоения.",
    "Собаки чувствуют страх.", "У кошек потеют лапы.", "Собаки видят синее и желтое.",
    "Лилии опасны для кошек.", "Не оставляйте собак в машине.", "Кошки спят 16 часов.",
    "Собаки помнят 250 команд.", "У кошек уникальный нос.", "Виноград токсичен для собак.",
    "Кошки издают 100 звуков.", "Собаки чуют запахи в 1000 раз лучше.", "Кошки не чувствуют сладкое.",
    "Обрабатывайте от клещей.", "Кошки пьют морскую воду.", "Собаки видят сны.",
    "У кошек 230 костей.", "Собаки понимают 200 слов.", "Мейн-куны любят воду.",
    "Не давайте трубчатые кости.", "Кошки используют усы.", "Собаки потеют через лапы.",
    "У кошек третье веко.", "Собаки чувствуют землетрясения.", "Кошки лечат мурлыканьем.",
    "Не кормите жирным.", "Кошки метят территорию.", "Собаки улыбаются.",
    "Кошки видят в темноте.", "Собаки различают цвета.", "Кошки спят до 20 часов.",
    "Нужна социализация.", "Кошки живут до 20 лет.", "Собаки чувствуют болезни.",
    "Кошки не любят шум.", "Собаки помогают инвалидам.", "Кошки компаньоны.",
    "Чистите зубы собаке.", "Кошки стрессуют при переезде.", "Собаки запоминают лица.",
    "Кошки не любят тискать.", "Собаки учат 'нельзя'.", "Кошки привередливы.",
    "Собаки защищают хозяина.", "Кошки дружат с детьми."
]

@dp.callback_query(F.data == "tip_of_day")
async def tip(c: CallbackQuery):
    await c.answer()
    uid = c.from_user.id
    cursor.execute("SELECT last_tip_index FROM users WHERE user_id = ?", (uid,))
    idx = (cursor.fetchone()[0] or 0)
    if idx >= len(FACTS): idx = 0
    fact = FACTS[idx]
    cursor.execute("UPDATE users SET last_tip_index = ? WHERE user_id = ?", (idx + 1, uid))
    conn.commit()
    await c.message.edit_text(f"💡 **Совет дня** (№{idx + 1})\n\n{fact}", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]]), parse_mode="Markdown")

# ============================================================
# КАРМА, СТАТИСТИКА, ДОНАТ
# ============================================================
@dp.callback_query(F.data == "my_points")
async def points(c: CallbackQuery):
    await c.answer()
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (c.from_user.id,))
    p = cursor.fetchone()[0] or 0
    rank = "🥉 Новичок" if p < 50 else "🥈 Волонтёр" if p < 200 else "🥇 Защитник" if p < 500 else "👑 Легенда"
    await c.message.answer(f"🏆 Карма: {p}\nЗвание: {rank}")

@dp.callback_query(F.data == "stats")
async def stats(c: CallbackQuery):
    await c.answer()
    cursor.execute("SELECT COUNT(*) FROM pets WHERE status = 'active'")
    await c.message.answer(f"📊 Активных объявлений: {cursor.fetchone()[0]}")

@dp.callback_query(F.data == "donate")
async def donate(c: CallbackQuery):
    await c.answer()
    await stars.send_invoice(bot, chat_id=c.message.chat.id, order_id=f"d_{c.from_user.id}", amount=10, title="Донат", description="Спасибо!")
    await c.message.answer("Счёт отправлен!")

# ============================================================
# ИГРОВОЙ ЦЕНТР (Меню)
# ============================================================
@dp.callback_query(F.data == "game_center")
async def gc(c: CallbackQuery):
    await c.answer()
    await c.message.edit_text("🎮 Игровой центр:", reply_markup=get_game_menu())

# ============================================================
# ИГРА 1: КВЕСТ "СПАСИ ДРУГА" (3 Главы)
# ============================================================
@dp.callback_query(F.data == "game_quest")
async def quest_start(c: CallbackQuery):
    await c.answer()
    await c.message.edit_text("🕵️ **Квест: Спаси друга**\n\n**Глава 1: Щенок на улице**", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Начать Главу 1", callback_data="q1_start")]]), parse_mode="Markdown")

@dp.callback_query(F.data == "q1_start")
async def q1_start(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Взять на руки", callback_data="q1_a"), InlineKeyboardButton(text="Позвать взрослых", callback_data="q1_b")],
        [InlineKeyboardButton(text="Пройти мимо", callback_data="q1_bad")]
    ])
    await c.message.edit_text("Ты видишь щенка под кустом. Он дрожит. Твои действия?", reply_markup=kb)

@dp.callback_query(F.data == "q1_a")
async def q1_a(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Завернуть в куртку", callback_data="q1_a1"), InlineKeyboardButton(text="В ветклинику", callback_data="q1_a2")]])
    await c.message.edit_text("Ты берешь щенка. Он теплый, но худой. Что дальше?", reply_markup=kb)

@dp.callback_query(F.data == "q1_a1")
async def q1_a1(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Дать воды", callback_data="q1_end_good"), InlineKeyboardButton(text="Оставить в приюте", callback_data="q1_end_ok")]])
    await c.message.edit_text("Ты завернул щенка. Он успокоился. Что делать?", reply_markup=kb)

@dp.callback_query(F.data == "q1_a2")
async def q1_a2(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Ждать врача", callback_data="q1_end_ok"), InlineKeyboardButton(text="Оставить", callback_data="q1_end_bad")]])
    await c.message.edit_text("Ты в ветклинике. Щенок здоров. Что будешь делать?", reply_markup=kb)

@dp.callback_query(F.data == "q1_end_good")
async def q1_end_good(c: CallbackQuery):
    await c.answer()
    cursor.execute("UPDATE users SET points = points + 30 WHERE user_id = ?", (c.from_user.id,))
    conn.commit()
    await c.message.edit_text("✅ **Идеальная концовка Главы 1!** +30 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Дальше (Котенок)", callback_data="q2_start")]]))

@dp.callback_query(F.data == "q1_end_ok")
async def q1_end_ok(c: CallbackQuery):
    await c.answer()
    cursor.execute("UPDATE users SET points = points + 15 WHERE user_id = ?", (c.from_user.id,))
    conn.commit()
    await c.message.edit_text("🟡 **Хорошая концовка Главы 1.** +15 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Дальше (Котенок)", callback_data="q2_start")]]))

@dp.callback_query(F.data == "q1_end_bad")
async def q1_end_bad(c: CallbackQuery):
    await c.answer()
    cursor.execute("UPDATE users SET points = points + 5 WHERE user_id = ?", (c.from_user.id,))
    conn.commit()
    await c.message.edit_text("❌ **Грустная концовка Главы 1.** +5 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Дальше (Котенок)", callback_data="q2_start")]]))

@dp.callback_query(F.data == "q2_start")
async def q2_start(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Полезть за ним", callback_data="q2_a"), InlineKeyboardButton(text="Позвать на помощь", callback_data="q2_b")],
        [InlineKeyboardButton(text="Оставить", callback_data="q2_c")]
    ])
    await c.message.edit_text("🐱 **Глава 2: Котенок на дереве**\n\nНа сосне сидит котенок. Что ты сделаешь?", reply_markup=kb)

@dp.callback_query(F.data == "q2_a")
async def q2_a(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Снять", callback_data="q2_end_good"), InlineKeyboardButton(text="Ждать пожарных", callback_data="q2_end_ok")]])
    await c.message.edit_text("Ты лезешь на дерево. Ветки хрустят. Что делать?", reply_markup=kb)

@dp.callback_query(F.data == "q2_b")
async def q2_b(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Позвонить в приют", callback_data="q2_end_good"), InlineKeyboardButton(text="Уйти", callback_data="q2_end_bad")]])
    await c.message.edit_text("Ты позвал соседей. Они сняли котенка. Что дальше?", reply_markup=kb)

@dp.callback_query(F.data == "q2_end_good")
async def q2_end_good(c: CallbackQuery):
    await c.answer()
    cursor.execute("UPDATE users SET points = points + 30 WHERE user_id = ?", (c.from_user.id,))
    conn.commit()
    await c.message.edit_text("✅ **Идеальная концовка Главы 2!** +30 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Дальше (Птица)", callback_data="q3_start")]]))

@dp.callback_query(F.data == "q2_end_ok")
async def q2_end_ok(c: CallbackQuery):
    await c.answer()
    cursor.execute("UPDATE users SET points = points + 15 WHERE user_id = ?", (c.from_user.id,))
    conn.commit()
    await c.message.edit_text("🟡 **Хорошая концовка Главы 2.** +15 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Дальше (Птица)", callback_data="q3_start")]]))

@dp.callback_query(F.data == "q2_end_bad")
async def q2_end_bad(c: CallbackQuery):
    await c.answer()
    cursor.execute("UPDATE users SET points = points + 5 WHERE user_id = ?", (c.from_user.id,))
    conn.commit()
    await c.message.edit_text("❌ **Грустная концовка Главы 2.** +5 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Дальше (Птица)", callback_data="q3_start")]]))

@dp.callback_query(F.data == "q3_start")
async def q3_start(c: CallbackQuery):
    await c.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Поймать", callback_data="q3_a"), InlineKeyboardButton(text="Позвонить в приют", callback_data="q3_b")],
        [InlineKeyboardButton(text="Оставить", callback_data="q3_end_bad")]
    ])
    await c.message.edit_text("🐦 **Глава 3: Раненая птица**\n\nПтица с раненым крылом. Что ты сделаешь?", reply_markup=kb)

@dp.callback_query(F.data == "q3_a")
async def q3_a(c: CallbackQuery):
    await c.answer()
    cursor.execute("UPDATE users SET points = points + 40 WHERE user_id = ?", (c.from_user.id,))
    conn.commit()
    await c.message.edit_text("🏆 **ФИНАЛ: Идеальная концовка!** Ты спас всех! +40 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

@dp.callback_query(F.data == "q3_b")
async def q3_b(c: CallbackQuery):
    await c.answer()
    cursor.execute("UPDATE users SET points = points + 20 WHERE user_id = ?", (c.from_user.id,))
    conn.commit()
    await c.message.edit_text("🟡 **ФИНАЛ: Хорошая концовка.** +20 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

@dp.callback_query(F.data == "q3_end_bad")
async def q3_end_bad(c: CallbackQuery):
    await c.answer()
    cursor.execute("UPDATE users SET points = points + 10 WHERE user_id = ?", (c.from_user.id,))
    conn.commit()
    await c.message.edit_text("❌ **ФИНАЛ: Грустная концовка.** +10 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

# ============================================================
# ИГРА 2: МЕМОРИ (4х4)
# ============================================================
@dp.callback_query(F.data == "game_memory")
async def memory_start(c: CallbackQuery):
    await c.answer()
    uid = c.from_user.id
    emojis = ["🐶", "🐱", "🐭", "🐹", "🐰", "🦊", "🐻", "🐼"]
    board = emojis * 2
    random.shuffle(board)
    cursor.execute("UPDATE memory_game SET board = ?, open_cards = '', moves = 0 WHERE user_id = ?", (",".join(board), uid))
    conn.commit()
    await render_memory(c.message, uid)

async def render_memory(message: types.Message, uid: int):
    cursor.execute("SELECT board, open_cards, moves FROM memory_game WHERE user_id = ?", (uid,))
    board_str, open_str, moves = cursor.fetchone()
    board = board_str.split(",")
    open_cards = open_str.split(",") if open_str else []
    
    kb = []
    row = []
    for i, emoji in enumerate(board):
        text = emoji if str(i) in open_cards else "❓"
        row.append(InlineKeyboardButton(text=text, callback_data=f"mem_{i}"))
        if len(row) == 4:
            kb.append(row)
            row = []
    
    kb.append([InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")])
    await message.edit_text(f"🧠 **Мемори**\nХоды: {moves}\nНайди пары:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("mem_"))
async def memory_click(c: CallbackQuery):
    await c.answer()
    uid = c.from_user.id
    idx = int(c.data.split("_")[1])
    
    cursor.execute("SELECT board, open_cards, moves FROM memory_game WHERE user_id = ?", (uid,))
    board_str, open_str, moves = cursor.fetchone()
    board = board_str.split(",")
    open_cards = open_str.split(",") if open_str else []
    
    if str(idx) in open_cards: return
    
    open_cards.append(str(idx))
    
    if len(open_cards) == 2:
        i1, i2 = int(open_cards[0]), int(open_cards[1])
        if board[i1] == board[i2]:
            cursor.execute("UPDATE memory_game SET open_cards = ?, moves = moves + 1 WHERE user_id = ?", (",".join(open_cards), uid))
            conn.commit()
            if len(open_cards) == 16:
                await c.message.edit_text("🎉 **ПОБЕДА!** +20 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))
                cursor.execute("UPDATE users SET points = points + 20 WHERE user_id = ?", (uid,))
                conn.commit()
                return
        else:
            open_cards = []
            cursor.execute("UPDATE memory_game SET moves = moves + 1 WHERE user_id = ?", (uid,))
            conn.commit()
    else:
        cursor.execute("UPDATE memory_game SET open_cards = ? WHERE user_id = ?", (",".join(open_cards), uid))
        conn.commit()
        
    await render_memory(c.message, uid)

# ============================================================
# ИГРА 3: ПРАВДА ИЛИ МИФ (30)
# ============================================================
MYTHS = [
    ("Собакам нельзя шоколад", True), ("Кошки всегда на лапы", False), ("Собаки видят черно-белым", False),
    ("У кошек 9 жизней", False), ("Собаки чувствуют страх", True), ("Кошки не чувствуют сладкое", True),
    ("Собак можно виноградом", False), ("Кошки спят 16 часов", True), ("Собаки помнят 250 слов", True),
    ("Кошки боятся воды", False), ("Собаки потеют лапами", True), ("Собакам можно трубчатые кости", False),
    ("У кошек третье веко", True), ("Собаки чуют в 1000 раз лучше", True), ("Кошки не любят шум", True),
    ("Собакам можно лук", False), ("Собаки видят сны", True), ("Кошки мурлычут только от удовольствия", False),
    ("Собаки помнят лица", True), ("Кошки пьют морскую воду", True), ("Собакам нельзя сырую рыбу", True),
    ("У кошек 230 костей", True), ("Собаки улыбаются", True), ("Кошки спят с открытыми глазами", True),
    ("Собакам можно кофе", False), ("Кошки точат когти", True), ("Собаки воют от одиночества", True),
    ("Кошки метят территорию", True), ("Собакам можно остатки со стола", False), ("Кошки спят на спине", True)
]

@dp.callback_query(F.data == "game_myth")
async def myth(c: CallbackQuery):
    await c.answer()
    m = random.choice(MYTHS)
    flag = "right" if m[1] else "false"
    await c.message.edit_text(f"⚖️ **{m[0]}?**", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Правда ✅", callback_data=f"myth_right_{flag}")],
        [InlineKeyboardButton(text="Миф ❌", callback_data=f"myth_false_{flag}")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="game_center")]
    ]))

@dp.callback_query(F.data.startswith("myth_"))
async def myth_ans(c: CallbackQuery):
    await c.answer()
    parts = c.data.split("_")
    if parts[2] == parts[3]: await c.message.edit_text("✅ Верно! +5 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))
    else: await c.message.edit_text("❌ Ошибка!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

# ============================================================
# ИГРА 4: ВИКТОРИНА (50)
# ============================================================
QUIZ = [
    {"q": "Сколько лет живут кошки?", "o": ["5-7", "10-15", "20"], "a": 1},
    {"q": "Кто символ мудрости?", "o": ["Собака", "Сова", "Кошка"], "a": 1},
    {"q": "Что нельзя собакам?", "o": ["Мясо", "Шоколад", "Воду"], "a": 1},
    {"q": "Самая маленькая собака?", "o": ["Чихуахуа", "Мопс", "Пудель"], "a": 0},
    {"q": "Сколько спят кошки?", "o": ["8-10", "12-14", "16-20"], "a": 2},
    {"q": "Опасное растение для кошек?", "o": ["Роза", "Лилия", "Ромашка"], "a": 1},
    {"q": "Что значит вилять хвостом?", "o": ["Злость", "Радость", "Страх"], "a": 1},
    {"q": "Самая крупная кошка?", "o": ["Мейн-кун", "Сфинкс", "Британская"], "a": 0},
    {"q": "Что нельзя кошкам?", "o": ["Рыбу", "Молоко", "Мясо"], "a": 1},
    {"q": "Сколько зубов у собаки?", "o": ["28", "42", "32"], "a": 1},
    {"q": "Кто видит в темноте лучше?", "o": ["Собака", "Кошка", "Сова"], "a": 1},
    {"q": "Самая умная собака?", "o": ["Бордер-колли", "Лабрадор", "Хаски"], "a": 0},
    {"q": "Что значит мурлыканье?", "o": ["Злость", "Удовольствие", "Голод"], "a": 1},
    {"q": "Кто не домашний?", "o": ["Хорек", "Волк", "Кролик"], "a": 1},
    {"q": "Сколько лап у собаки?", "o": ["2", "4", "6"], "a": 1},
    {"q": "Самая быстрая собака?", "o": ["Грейхаунд", "Овчарка", "Бульдог"], "a": 0},
    {"q": "Полезное лакомство для собак?", "o": ["Шоколад", "Морковь", "Виноград"], "a": 1},
    {"q": "Сколько живут собаки?", "o": ["5-7", "10-15", "20-25"], "a": 1},
    {"q": "Кошка без шерсти?", "o": ["Сфинкс", "Мейн-кун", "Персидская"], "a": 0},
    {"q": "Что делать если потерялась?", "o": ["Ждать", "Искать", "Кричать"], "a": 1},
    {"q": "Самая большая собака?", "o": ["Немецкий дог", "Лабрадор", "Бульдог"], "a": 0},
    {"q": "Сколько ушей у кошки?", "o": ["1", "2", "4"], "a": 1},
    {"q": "Что любят кошки?", "o": ["Мясо", "Траву", "Фрукты"], "a": 0},
    {"q": "Кто лучше плавает?", "o": ["Лабрадор", "Мопс", "Хаски"], "a": 0},
    {"q": "Сколько глаз у собаки?", "o": ["1", "2", "3"], "a": 1},
    {"q": "Что значит шипение?", "o": ["Злость", "Радость", "Испуг"], "a": 2},
    {"q": "Кто может жить дома?", "o": ["Лев", "Тигр", "Кошка"], "a": 2},
    {"q": "Сколько хвостов у кошки?", "o": ["0", "1", "2"], "a": 1},
    {"q": "Что любят собаки?", "o": ["Гулять", "Спать", "Есть"], "a": 0},
    {"q": "Самая пушистая собака?", "o": ["Пудель", "Чау-чау", "Хаски"], "a": 1},
    {"q": "Детеныш кошки?", "o": ["Щенок", "Котенок", "Малыш"], "a": 1},
    {"q": "Детеныш собаки?", "o": ["Щенок", "Котенок", "Малыш"], "a": 0},
    {"q": "Что делать каждый день?", "o": ["Гулять", "Купать", "Стричь"], "a": 0},
    {"q": "Самая популярная кошка?", "o": ["Британская", "Мейн-кун", "Сфинкс"], "a": 0},
    {"q": "Что нельзя делать?", "o": ["Кормить", "Бить", "Гулять"], "a": 1},
    {"q": "Самая маленькая собака?", "o": ["Чихуахуа", "Пекинес", "Мопс"], "a": 0},
    {"q": "Сколько живут мелкие?", "o": ["5-7", "10-15", "20-25"], "a": 1},
    {"q": "Наука о животных?", "o": ["Биология", "Зоология", "Экология"], "a": 1},
    {"q": "Что едят кошки?", "o": ["Мясо", "Траву", "Все подряд"], "a": 0},
    {"q": "Кто охраняет?", "o": ["Овчарка", "Лабрадор", "Мопс"], "a": 0},
    {"q": "Что нужно собаке?", "o": ["Игрушки", "Любовь", "Все вышеперечисленное"], "a": 2},
    {"q": "Кто самый умный?", "o": ["Кошка", "Собака", "Попугай"], "a": 1},
    {"q": "Что значит приносить игрушку?", "o": ["Злость", "Игра", "Голод"], "a": 1},
    {"q": "Самая быстрая кошка?", "o": ["Египетская мау", "Мейн-кун", "Британская"], "a": 0},
    {"q": "Сколько живут кошки?", "o": ["5-10", "10-15", "15-20"], "a": 2},
    {"q": "Что любят кошки?", "o": ["Спать", "Играть", "Все вышеперечисленное"], "a": 2},
    {"q": "Самая популярная собака?", "o": ["Лабрадор", "Хаски", "Мопс"], "a": 0},
    {"q": "Что делать при температуре?", "o": ["Ждать", "Вести к врачу", "Дать таблетку"], "a": 1},
    {"q": "Дом для собаки?", "o": ["Будка", "Гнездо", "Нора"], "a": 0},
    {"q": "Дом для кошки?", "o": ["Будка", "Лежанка", "Нора"], "a": 1}
]

@dp.callback_query(F.data == "game_quiz")
async def quiz(c: CallbackQuery):
    await c.answer()
    q = random.choice(QUIZ)
    opt = q["o"].copy()
    correct = opt[q["a"]]
    random.shuffle(opt)
    new_idx = opt.index(correct)
    kb = [[InlineKeyboardButton(text=o, callback_data=f"q_{i}_{new_idx}")] for i, o in enumerate(opt)]
    kb.append([InlineKeyboardButton(text="🔙 Назад", callback_data="game_center")])
    await c.message.edit_text(f"⚡ **{q['q']}**", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))

@dp.callback_query(F.data.startswith("q_"))
async def quiz_ans(c: CallbackQuery):
    await c.answer()
    parts = c.data.split("_")
    if parts[1] == parts[2]: await c.message.edit_text("✅ Правильно! +5 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))
    else: await c.message.edit_text("❌ Неверно!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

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