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
        [InlineKeyboardButton(text="🗺️ Карта", callback_data="map_link")],
        [InlineKeyboardButton(text="🆘 Совет от волонтера", callback_data="volunteer_advice")],
        [InlineKeyboardButton(text="🌤️ Погода для прогулок", callback_data="weather_walk")],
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
        f"🍪 Найти рецепты лакомств\n\n"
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
# ДНЕВНИК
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
        text = f"📔 **Мой дневник**\n\nПоследняя запись:\n_{last_entry}_\n\nВсего записей: {len(entries)}"
    else:
        text = "📔 **Мой дневник**\n\nЗдесь ты можешь записывать моменты из жизни питомца!"
        
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "diary_new")
async def diary_new(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.edit_text("✍️ Напиши свою запись (например: 'Сегодня Барсик поймал мышку!'):", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Отмена", callback_data="diary")]]))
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
    await message.answer("✅ Запись добавлена!", reply_markup=get_main_menu())

@dp.callback_query(F.data == "diary_read")
async def diary_read(callback: CallbackQuery):
    await callback.answer()
    cursor.execute("SELECT diary_entry FROM users WHERE user_id = ?", (callback.from_user.id,))
    row = cursor.fetchone()
    diary_text = row[0] if row and row[0] else ""
    
    if not diary_text:
        await callback.message.edit_text("📖 Дневник пуст.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✍️ Написать", callback_data="diary_new")]]))
        return
    
    entries = diary_text.strip().split("\n\n")
    recent_entries = entries[:5]
    text = "📖 **Последние записи:**\n\n" + "\n\n".join(recent_entries)
    if len(entries) > 5: text += f"\n\n_...и еще {len(entries) - 5} записей_"
        
    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="diary")]]), parse_mode="Markdown")

# ============================================================
# ПОЛЕЗНЫЕ АДРЕСА
# ============================================================
@dp.callback_query(F.data == "addresses")
async def addresses(callback: CallbackQuery):
    await callback.answer()
    text = (
        "🏥 **Полезные адреса в Ивацевичах**\n\n"
        "**Ветклиники:**\n"
        "1. Ивацевичская районная ветеринарная станция\n📍 ул. Лесная, 3\n📞 92-5-25, +375 29 288-76-22\n\n"
        "2. Ветеринарная клиника на Медовой\n📍 ул. Медовая, 11\n📞 +375 33 330-15-58\n\n"
        "**Зоомагазины:**\n"
        "• Зообазар — ул. Депутатская, 47\n• Айболит — ул. Почтовая, 9\n• Вет. аптека Айболит — ул. Ленина, 15\n\n"
        "**Приют:**\n"
        "🏠 ул. Сикорского, 5\n📞 Волонтёры: Ольга 8033-323-44-40, Светлана 8029-525-44-15"
    )
    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗺️ Открыть карту", callback_data="map_link")],
        [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]
    ]), parse_mode="Markdown")

@dp.callback_query(F.data == "map_link")
async def map_link(callback: CallbackQuery):
    await callback.answer()
    url = "https://yandex.by/maps/26046/ivacevichi/search/ветклиника%20зоомагазин%20приют/"
    await callback.message.edit_text("🗺️ Нажми на кнопку ниже, чтобы открыть карту:", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📍 Открыть карту", url=url)],
        [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]
    ]))

# ============================================================
# СОВЕТ ОТ ВОЛОНТЕРА
# ============================================================
@dp.callback_query(F.data == "volunteer_advice")
async def volunteer_advice_start(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐱 Нашел котенка", callback_data="advice_kitten")],
        [InlineKeyboardButton(text="🐶 Собака поранила лапу", callback_data="advice_dog_paw")],
        [InlineKeyboardButton(text="🐕 Щенок грызет мебель", callback_data="advice_puppy_chew")],
        [InlineKeyboardButton(text="🐈 Кошка не ест", callback_data="advice_cat_not_eating")],
        [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]
    ])
    await callback.message.edit_text("🆘 **Совет от волонтера**\n\nВыбери ситуацию:", reply_markup=kb)

@dp.callback_query(F.data.startswith("advice_"))
async def volunteer_advice_text(callback: CallbackQuery):
    await callback.answer()
    advice_type = callback.data.split("_")[1]
    
    if advice_type == "kitten":
        text = "🐱 **Нашел котенка**\n\n1. Не паникуй.\n2. Возьми домой (коробка).\n3. Дай воды (не молока!).\n4. Позвони волонтерам: Ольга 8033-323-44-40.\n5. Размести объявление в боте."
    elif advice_type == "dog_paw":
        text = "🐶 **Собака поранила лапу**\n\n1. Успокой.\n2. Промой перекисью.\n3. Обработай края йодом.\n4. Наложи бинт.\n5. К ветеринару!"
    elif advice_type == "puppy_chew":
        text = "🐕 **Щенок грызет мебель**\n\n1. Не ругай.\n2. Убери провода.\n3. Купи игрушки.\n4. Гуляй больше."
    elif advice_type == "cat_not_eating":
        text = "🐈 **Кошка не ест**\n\n1. Проверь воду.\n2. Проверь корм.\n3. Осмотри кошку.\n4. Если не ест >24 часов — к врачу!"
    else:
        text = "Нет такой ситуации."
        
    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🆘 Другой совет", callback_data="volunteer_advice")],
        [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]
    ]), parse_mode="Markdown")

# ============================================================
# ПОГОДА
# ============================================================
@dp.callback_query(F.data == "weather_walk")
async def weather_walk(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text("⏳ Запрашиваю погоду...")
    try:
        url = f"https://api.open-meteo.com/v1/forecast?latitude=52.71&longitude=25.34&current=temperature_2m,apparent_temperature,precipitation,rain,showers,snowfall,weather_code,wind_speed_10m,wind_gusts_10m&timezone=auto"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                data = await response.json()
        c = data.get("current", {})
        temp = c.get("temperature_2m")
        wind = c.get("wind_speed_10m")
        precip = c.get("precipitation", 0)
        
        if temp < -15: advice = "🥶 Очень холодно! Лучше дома."
        elif temp > 30: advice = "🥵 Жарко! Гуляй утром/вечером."
        elif wind > 40: advice = "💨 Сильный ветер! Осторожно."
        elif precip > 5: advice = "🌧️ Сильные осадки. Лучше подождать."
        else: advice = "✅ Отличная погода для прогулки!"
        
        text = f"🌤️ **Погода в Ивацевичах**\n\n🌡️ {temp}°C\n💨 Ветер: {wind} км/ч\n💧 Осадки: {precip} мм\n\n📢 **Совет:** {advice}"
        await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔄 Обновить", callback_data="weather_walk")], [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]]), parse_mode="Markdown")
    except:
        await callback.message.edit_text("❌ Ошибка получения погоды.")

# ============================================================
# РЕЦЕПТЫ ЛАКОМСТВ (15 штук)
# ============================================================
RECIPES = [
    ("Печенье из моркови", "🥕 Морковь, овсянка, яйцо. Смешать, выпекать 20 мин при 180°C."),
    ("Куриные чипсы", "🍗 Куриная грудка, нарезать тонко, сушить в духовке 1 час при 100°C."),
    ("Творожный десерт", "🧀 Творог, кефир, немного меда. Взбить, заморозить."),
    ("Печенье из яблок", "🍎 Яблоко, овсянка, корица. Смешать, выпекать 15 мин."),
    ("Рыбные шарики", "🐟 Вареная рыба, яйцо, мука. Скатать шарики, отварить."),
    ("Печенье из тыквы", "🎃 Тыква, овсянка, яйцо. Запечь 25 мин."),
    ("Кефирный лед", "🥛 Кефир заморозить в формочках. Отлично для жаркой погоды."),
    ("Печенье из банана", "🍌 Банан, овсянка. Смешать, выпекать 15 мин."),
    ("Мясные палочки", "🥩 Говядина, нарезать полосками, сушить в духовке."),
    ("Творожные шарики", "🧀 Творог, яйцо, зелень. Скатать шарики, охладить."),
    ("Печенье из гречки", "🌾 Гречка, яйцо, морковь. Смешать, выпекать 20 мин."),
    ("Куриное суфле", "🍗 Курица, яйцо, немного муки. Запекать 30 мин."),
    ("Лакомство из печени", "🥩 Печень, морковь, яйцо. Отварить, измельчить."),
    ("Яблочные чипсы", "🍎 Яблоко нарезать кружочками, сушить в духовке."),
    ("Овсяное печенье", "🌾 Овсянка, кефир, яйцо. Смешать, выпекать 20 мин.")
]

@dp.callback_query(F.data == "recipes")
async def recipes_start(callback: CallbackQuery):
    await callback.answer()
    recipe = random.choice(RECIPES)
    text = f"🍪 **Рецепт лакомства**\n\n**{recipe[0]}**\n\n{recipe[1]}\n\n💡 _Проверьте, нет ли у питомца аллергии на ингредиенты!_"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Другой рецепт", callback_data="recipes")],
        [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]
    ])
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

# ============================================================
# ГЕНЕРАТОР КЛИЧЕК
# ============================================================
CAT_M = ["Барсик", "Мурзик", "Васька", "Рыжик", "Пушок", "Тимофей", "Маркиз", "Леопольд", "Кузя", "Феликс"]
CAT_F = ["Мурка", "Ласка", "Багира", "Клеопатра", "Муся", "Плюша", "Ася", "Тося", "Клякса", "Панда"]
DOG_M = ["Шарик", "Бобик", "Тузик", "Рекс", "Джек", "Макс", "Чарли", "Бим", "Арчи", "Бадди"]
DOG_F = ["Жучка", "Лайка", "Белка", "Стрелка", "Дина", "Лада", "Ева", "Молли", "Бэлла", "Луна"]

@dp.callback_query(F.data == "name_generator")
async def name_generator_start(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐱 Для кота", callback_data="gen_cat_m"), InlineKeyboardButton(text="🐱 Для кошки", callback_data="gen_cat_f")],
        [InlineKeyboardButton(text="🐶 Для пса", callback_data="gen_dog_m"), InlineKeyboardButton(text="🐶 Для собаки", callback_data="gen_dog_f")],
        [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]
    ])
    await callback.message.edit_text("📛 **Генератор кличек**\n\nВыбери:", reply_markup=kb)

@dp.callback_query(F.data.startswith("gen_"))
async def name_generator_result(callback: CallbackQuery):
    await callback.answer()
    gender = callback.data.split("_")[1]
    if gender == "cat_m": names = random.sample(CAT_M, 3); title = "Клички для кота:"
    elif gender == "cat_f": names = random.sample(CAT_F, 3); title = "Клички для кошки:"
    elif gender == "dog_m": names = random.sample(DOG_M, 3); title = "Клички для пса:"
    else: names = random.sample(DOG_F, 3); title = "Клички для собаки:"
    result = f"✨ **{title}**\n\n" + "\n".join([f"• {n}" for n in names])
    await callback.message.edit_text(result, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔄 Еще", callback_data=callback.data)], [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]]), parse_mode="Markdown")

# ============================================================
# КОНВЕРТЕР ВОЗРАСТА
# ============================================================
@dp.callback_query(F.data == "age_converter")
async def age_converter_start(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐱 Кошка", callback_data="age_cat")],
        [InlineKeyboardButton(text="🐶 Собака", callback_data="age_dog")],
        [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]
    ])
    await callback.message.edit_text("📅 **Конвертер возраста**\n\nДля кого считаем?", reply_markup=kb)

@dp.callback_query(F.data.startswith("age_"))
async def age_converter_animal(callback: CallbackQuery):
    await callback.answer()
    animal = callback.data.split("_")[1]
    if animal == "cat":
        text = "🐱 **Возраст кошки:**\n\n1 год = 15 лет\n2 года = 24 года\n5 лет = 36 лет\n10 лет = 56 лет\n15 лет = 76 лет\n20 лет = 96 лет"
    else:
        text = "🐶 **Возраст собаки:**\n\n1 год = 15 лет\n2 года = 24 года\n5 лет = 36 лет\n10 лет = 56 лет\n15 лет = 76 лет"
    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔄 Другое", callback_data="age_converter")], [InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]]), parse_mode="Markdown")

# ============================================================
# СОВЕТ ДНЯ
# ============================================================
FACTS = [
    "Не кормите кошек молоком — оно плохо усваивается у взрослых животных.",
    "Собакам нужны прогулки не менее 2 раз в день.",
    "Шоколад смертельно опасен для собак!",
    "Регулярно проверяйте уши и глаза питомца.",
    "Игрушки помогают собакам снимать стресс.",
    "Кошки мурлычут не только от удовольствия, но и для самоуспокоения.",
    "Собаки чувствуют запах человеческого страха.",
    "У кошек потеют только подушечки лап.",
    "Собаки видят мир в синем и жёлтом спектре.",
    "Многие растения опасны для кошек (лилии).",
    "Собак нельзя оставлять в машине в жару.",
    "Кошки спят около 16 часов в сутки.",
    "Собаки могут запоминать до 250 команд.",
    "У кошек уникальный рисунок на носу.",
    "Собакам нельзя виноград и изюм.",
    "Кошки издают около 100 звуков.",
    "Собаки различают запахи в 1000 раз лучше человека.",
    "Кошки не чувствуют сладкий вкус.",
    "Собак нужно обрабатывать от клещей.",
    "Кошки могут пить морскую воду (немного).",
    "Собаки видят сны.",
    "У кошек 230 костей.",
    "Собаки понимают до 200 слов.",
    "Кошки боятся воды, но мейн-куны любят.",
    "Собакам нельзя трубчатые кости.",
    "Кошки используют усы для навигации.",
    "Собаки потеют через подушечки лап.",
    "У кошек есть третье веко.",
    "Собаки чувствуют землетрясения.",
    "Кошки лечат хозяев мурлыканьем.",
    "Собак нельзя кормить жирным.",
    "Кошки метят территорию.",
    "Собаки улыбаются.",
    "У кошек отличное ночное зрение.",
    "Собаки различают цвета.",
    "Кошки спят до 20 часов.",
    "Собакам нужна социализация.",
    "Кошки живут до 20 лет.",
    "Собаки чувствуют болезни.",
    "Кошки не любят шум.",
    "Собаки помогают инвалидам.",
    "Кошки компаньоны.",
    "Собакам чистить зубы.",
    "Кошки стрессуют при переезде.",
    "Собаки запоминают лица.",
    "Кошки не любят тискать.",
    "Собаки учат 'нельзя'.",
    "Кошки привередливы.",
    "Собаки защищают хозяина.",
    "Кошки дружат с детьми."
]

@dp.callback_query(F.data == "tip_of_day")
async def tip_of_day(callback: CallbackQuery):
    await callback.answer()
    user_id = callback.from_user.id
    cursor.execute("SELECT last_tip_index FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    current_index = row[0] if row and row[0] is not None else 0
    if current_index >= len(FACTS): current_index = 0
    fact = FACTS[current_index]
    next_index = current_index + 1
    cursor.execute("UPDATE users SET last_tip_index = ? WHERE user_id = ?", (next_index, user_id))
    conn.commit()
    await callback.message.edit_text(f"💡 **Совет дня** (№{current_index + 1})\n\n{fact}", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]]), parse_mode="Markdown")

# ============================================================
# ИГРЫ
# ============================================================
@dp.callback_query(F.data == "game_center")
async def process_game_center(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.edit_text("🎮 **Игровой центр**\n\nВыбирай:", reply_markup=get_game_menu())
    await state.clear()

@dp.callback_query(F.data == "game_quest")
async def quest_start(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text("🕵️ **Квест: Спаси друга**\n\nТы видишь щенка под кустом. Что сделаешь?", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Взять на руки", callback_data="q1_a")],
        [InlineKeyboardButton(text="Пройти мимо", callback_data="q1_bad_end")]
    ]))

@dp.callback_query(F.data == "q1_a")
async def q1_a(callback: CallbackQuery):
    await callback.answer()
    cursor.execute("UPDATE users SET points = points + 20 WHERE user_id = ?", (callback.from_user.id,))
    conn.commit()
    await callback.message.edit_text("✅ Ты спас щенка! +20 кармы.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

@dp.callback_query(F.data == "q1_bad_end")
async def q1_bad_end(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text("❌ Ты прошел мимо. Щенок остался один.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]]))

# ============================================================
# КАРМА, СТАТИСТИКА, ДОНАТ
# ============================================================
@dp.callback_query(F.data == "my_points")
async def my_points(callback: CallbackQuery):
    await callback.answer()
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (callback.from_user.id,))
    row = cursor.fetchone()
    points = row[0] if row else 0
    rank = "🥉 Новичок" if points < 50 else "🥈 Волонтёр" if points < 200 else "🥇 Защитник" if points < 500 else "👑 Легенда"
    await callback.message.answer(f"🏆 Карма: {points} баллов.\nЗвание: {rank}")

@dp.callback_query(F.data == "stats")
async def show_stats(callback: CallbackQuery):
    await callback.answer()
    cursor.execute("SELECT COUNT(*) FROM pets WHERE status = 'active'")
    total = cursor.fetchone()[0]
    await callback.message.answer(f"📊 **Статистика**\n\nАктивных объявлений: {total}\nСпасибо, что помогаете животным!")

@dp.callback_query(F.data == "donate")
async def process_donate(callback: CallbackQuery):
    await callback.answer()
    await stars.send_invoice(
        bot, chat_id=callback.message.chat.id, 
        order_id=f"donate_{callback.from_user.id}_{callback.message.message_id}",
        amount=10, title="Поддержка проекта",
        description="Спасибо за помощь животным!"
    )
    await callback.message.answer("Счёт отправлен! ⭐")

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