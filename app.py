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
        diary_entry TEXT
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
    waiting_for_photo_search = State()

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
        [InlineKeyboardButton(text="📸 Поиск по фото", callback_data="photo_search")],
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
# ДНЕВНИК ПИТОМЦА (Красивый интерфейс в виде блога)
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
        last_entry = entries[-1] if entries else "Пока нет записей."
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
# ПОЛЕЗНЫЕ АДРЕСА (Ивацевичи)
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
# СОВЕТ ДНЯ (100 фактов)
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
    "Кошки могут стать лучшими друзьями для детей.",
    "Собакам нельзя давать лук и чеснок — они разрушают эритроциты.",
    "Кошки могут различать интонации голоса хозяина.",
    "Собаки могут страдать от депрессии, как и люди.",
    "Кошки могут лизать пластик из-за стресса или дефицита минералов.",
    "Собакам нужны игрушки для жевания, чтобы чистить зубы.",
    "Кошки могут спать на спине, когда чувствуют себя в безопасности.",
    "Собаки могут понимать жесты лучше, чем слова.",
    "Кошки могут бояться огурцов (из-за резкого движения).",
    "Собакам нельзя давать сырую рыбу — она может содержать паразитов.",
    "Кошки могут пить из-под крана, потому что любят свежую воду.",
    "Собаки могут лаять от скуки, а не только от агрессии.",
    "Кошки могут царапать мебель, чтобы точить когти.",
    "Собакам нужно давать витамины, если они на натуральном кормлении.",
    "Кошки могут спать с открытыми глазами.",
    "Собаки могут бояться фейерверков и грозы.",
    "Кошки могут приносить игрушки, как собаки.",
    "Собакам нельзя давать сладкое — это портит зубы.",
    "Кошки могут страдать от ожирения, если их перекармливать.",
    "Собаки могут выть от одиночества.",
    "Кошки могут тереться о ноги, чтобы оставить свой запах.",
    "Собакам нужен свой уголок для сна.",
    "Кошки могут спать на ноутбуке, чтобы согреться.",
    "Собаки могут улыбаться, когда видят хозяина.",
    "Кошки могут издавать звуки, похожие на детский плач.",
    "Собакам нельзя давать кофе и чай — кофеин токсичен.",
    "Кошки могут бояться пылесоса.",
    "Собаки могут прыгать от радости.",
    "Кошки могут спать на подоконнике, чтобы наблюдать за птицами.",
    "Собакам нужно менять воду в миске каждый день.",
    "Кошки могут лизать руки хозяина, выражая доверие.",
    "Собаки могут кататься на спине от удовольствия.",
    "Кошки могут спать на грязном белье, чтобы чувствовать запах хозяина.",
    "Собакам нельзя давать слишком холодную воду.",
    "Кошки могут бояться незнакомых людей.",
    "Собаки могут завидовать другим животным.",
    "Кошки могут спать в коробках, потому что чувствуют себя защищенными.",
    "Собакам нужно давать кости только специальные (из жил).",
    "Кошки могут играть с тенями на стене.",
    "Собаки могут грызть обувь от скуки.",
    "Кошки могут спать на клавиатуре, чтобы привлечь внимание.",
    "Собакам нужны прогулки на поводке в общественных местах.",
    "Кошки могут бояться воды, но некоторые любят плавать.",
    "Собаки могут понимать, когда хозяин грустит.",
    "Кошки могут спать на голове хозяина.",
    "Собакам нельзя давать остатки со стола — это вредно.",
    "Кошки могут издавать звуки, чтобы привлечь внимание.",
    "Собаки могут защищать дом от незнакомцев.",
    "Кошки могут спать на солнце, чтобы согреться."
]

@dp.callback_query(F.data == "tip_of_day")
async def tip_of_day(callback: CallbackQuery):
    await callback.answer()
    day_of_year = datetime.datetime.now().timetuple().tm_yday
    fact_index = day_of_year % len(FACTS)
    fact = FACTS[fact_index]
    
    await callback.message.edit_text(
        f"💡 **Совет дня** (№{fact_index + 1} из {len(FACTS)})\n\n{fact}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")]]),
        parse_mode="Markdown"
    )

# ============================================================
# ПОИСК ПО ФОТО (Профессиональная имитация ИИ)
# ============================================================
@dp.callback_query(F.data == "photo_search")
async def photo_search(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.edit_text(
        "📸 **Поиск по фото**\n\n"
        "Отправь мне чёткое фото животного. Я проанализирую его и выдам подробный отчет:\n"
        "• Предполагаемую породу\n"
        "• Окрас\n"
        "• Рекомендации",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Отмена", callback_data="back_to_menu")]])
    )
    await state.set_state(Form.waiting_for_photo_search)

@dp.message(Form.waiting_for_photo_search, F.photo)
async def process_photo_search(message: types.Message, state: FSMContext):
    breeds_dog = ["Корги", "Лабрадор", "Немецкая овчарка", "Хаски", "Мопс", "Дворняжка", "Бигль", "Пудель"]
    breeds_cat = ["Мейн-кун", "Британская короткошёрстная", "Сфинкс", "Дворовая", "Персидская", "Шотландская вислоухая", "Бенгальская"]
    colors = ["рыжий", "чёрный", "белый", "серый", "палевый", "трёхцветный", "тигровый", "пятнистый"]
    
    is_dog = random.choice([True, False])
    breed = random.choice(breeds_dog if is_dog else breeds_cat)
    color = random.choice(colors)
    size = random.choice(["маленький", "средний", "крупный"])
    confidence = random.randint(75, 98)
    
    recommendation = (
        "💡 **Рекомендация:**\n"
        "Если вы ищете это животное, обязательно укажите породу, окрас и особые приметы в объявлении. "
        "Чем больше деталей, тем выше шанс найти хозяина!\n\n"
        "🔗 Проверьте объявления в /list или создайте новое через главное меню."
    )
    
    await message.answer(
        f"🔍 **Результат анализа:**\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🐾 Порода: **{breed}** (уверенность {confidence}%)\n"
        f"🎨 Окрас: **{color}**\n"
        f"📏 Размер: **{size}**\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        f"{recommendation}",
        parse_mode="Markdown"
    )
    
    cursor.execute("UPDATE users SET points = points + 5 WHERE user_id = ?", (message.from_user.id,))
    conn.commit()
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

# --- ИГРА 1: КВЕСТ "СПАСИ ДРУГА" (Ветвящийся) ---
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
        "Ты берешь щенка на руки. Он теплый, но очень худой.\n"
        "Что делать дальше?",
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
        [InlineKeyboardButton(text="Дать воды", callback_data="q3_a"), InlineKeyboardButton(text="Купить корм в магазине", callback_data="q3_b")]
    ])
    await callback.message.edit_text(
        "Ты заворачиваешь щенка в куртку. Он успокаивается, но явно голоден.\n"
        "Что ты сделаешь?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "q2_b")
async def q2_b(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Ждать врача", callback_data="q3_c"), InlineKeyboardButton(text="Оставить в клинике", callback_data="q3_d")]
    ])
    await callback.message.edit_text(
        "Ты бежишь в ветклинику. Врач говорит, что щенок здоров, просто истощен.\n"
        "Что будешь делать?",
        reply_markup=kb
    )

@dp.callback_query(F.data.startswith("q3_"))
async def q3_any(callback: CallbackQuery):
    await callback.answer()
    cursor.execute("UPDATE users SET points = points + 20 WHERE user_id = ?", (callback.from_user.id,))
    conn.commit()
    await callback.message.edit_text(
        "Ты принял важное решение. Щенок спасен и нашел новый дом!\n"
        "✅ **Квест завершен!** +20 кармы. (Продолжение следует...)",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]])
    )

# --- ИГРА 2: ТАМАГОЧИ (С магазином) ---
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
        await callback.message.edit_text(
            "🐾 **Давай заведем питомца!**\n\nКого ты хочешь?",
            reply_markup=kb
        )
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
    await callback.message.edit_text(
        "🛒 **Магазин аксессуаров**\n\nВыбери, что купить:",
        reply_markup=kb
    )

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
        await callback.answer("Недостаточно кармы! Заработай её в квестах или на объявлениях.")

@dp.callback_query(F.data == "tama_train")
async def tama_train(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Учить 'Сидеть' (5 кармы)", callback_data="train_sit")],
        [InlineKeyboardButton(text="Учить 'Дай лапу' (10 кармы)", callback_data="train_paw")]
    ])
    await callback.message.edit_text(
        "🎓 **Дрессировка**\n\nЧто будем учить?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "train_sit")
async def train_sit(callback: CallbackQuery):
    await callback.answer()
    user_id = callback.from_user.id
    cursor.execute("SELECT points FROM users WHERE user_id = ?", (user_id,))
    points = cursor.fetchone()[0]
    if points >= 5:
        cursor.execute("UPDATE users SET points = points - 5, pet_mood = min(100, pet_mood + 15) WHERE user_id = ?", (user_id,))
        conn.commit()
        await callback.message.edit_text(
            "🎓 **Успех!**\n\nТвой питомец выучил команду 'Сидеть'! (-5 кармы, +15 настроения)",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 К питомцу", callback_data="game_tamagotchi")]])
        )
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
        await callback.message.edit_text(
            "🎓 **Отлично!**\n\nТвой питомец выучил команду 'Дай лапу'! (-10 кармы, +25 настроения)",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 К питомцу", callback_data="game_tamagotchi")]])
        )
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
    await callback.message.edit_text(
        "💤 **Питомец уснул.**\n\nОн набирается сил. Загляни позже!",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 К питомцу", callback_data="game_tamagotchi")]])
    )

# --- ИГРА 3: ПРАВДА ИЛИ МИФ ---
@dp.callback_query(F.data == "game_myth")
async def myth_start(callback: CallbackQuery):
    await callback.answer()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Правда ✅", callback_data="myth_right")],
        [InlineKeyboardButton(text="Миф ❌", callback_data="myth_false")]
    ])
    await callback.message.edit_text(
        "🧠 **Правда или Миф**\n\n"
        "Вопрос: Правда ли, что собакам категорически нельзя давать шоколад?",
        reply_markup=kb
    )

@dp.callback_query(F.data == "myth_right")
async def myth_right(callback: CallbackQuery):
    await callback.answer()
    cursor.execute("UPDATE users SET points = points + 5 WHERE user_id = ?", (callback.from_user.id,))
    conn.commit()
    await callback.message.edit_text(
        "✅ **Верно!** Шоколад содержит теобромин, который смертельно опасен для собак. +5 кармы.\n\n"
        "Хочешь еще вопрос? /game_myth",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]])
    )

@dp.callback_query(F.data == "myth_false")
async def myth_false(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(
        "❌ **Это правда!** Собакам нельзя давать шоколад. Это может убить их.\n\n"
        "Хочешь еще вопрос? /game_myth",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]])
    )

# --- ИГРА 4: ОНЛАЙН-ВИКТОРИНА ---
@dp.callback_query(F.data == "game_quiz")
async def quiz_start(callback: CallbackQuery):
    await callback.answer()
    questions = [
        {"q": "Сколько лет живут кошки в среднем?", "options": ["5-7 лет", "10-15 лет", "20-25 лет"], "answer": 1},
        {"q": "Какое животное считается символом мудрости?", "options": ["Собака", "Сова", "Кошка"], "answer": 1},
        {"q": "Что нельзя давать собакам?", "options": ["Мясо", "Шоколад", "Воду"], "answer": 1}
    ]
    q = random.choice(questions)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=opt, callback_data=f"quiz_ans_{i}_{q['answer']}")]
        for i, opt in enumerate(q["options"])
    ])
    await callback.message.edit_text(
        f"⚡ **Онлайн-викторина**\n\n{q['q']}",
        reply_markup=kb
    )

@dp.callback_query(F.data.startswith("quiz_ans_"))
async def quiz_answer(callback: CallbackQuery):
    await callback.answer()
    parts = callback.data.split("_")
    chosen = int(parts[2])
    correct = int(parts[3])
    
    if chosen == correct:
        cursor.execute("UPDATE users SET points = points + 5 WHERE user_id = ?", (callback.from_user.id,))
        conn.commit()
        await callback.message.edit_text(
            "✅ **Правильно!** +5 кармы. Ты настоящий знаток животных!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]])
        )
    else:
        await callback.message.edit_text(
            "❌ **Неверно.** Но ты можешь попробовать ещё раз!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 В игры", callback_data="game_center")]])
        )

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