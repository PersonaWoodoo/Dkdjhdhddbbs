import telebot
import json
import random
import time
from datetime import datetime, timedelta
import threading
import re
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# ============================================
#  НАСТРОЙКИ
# ============================================
TOKEN = "8895886946:AAEfOPyFJHgBvM7Ajs9uMwcBDVMIlQHbeXk"  # Замените на токен от @BotFather
ADMIN_ID = 8478884644
REQUIRED_CHANNEL = "@LUDO_GMP"

FREE_SPIN_INTERVAL = 12 * 3600  # 12 часов
WIN_COMBINATION = "777"
WIN_AMOUNT = 0.50
MIN_WITHDRAW = 0.50
REFERRAL_BONUS = 3
CHECK_AMOUNT_MIN = 0.10

bot = telebot.TeleBot(TOKEN)

# ============================================
#  РАБОТА С JSON С БЛОКИРОВКОЙ
# ============================================
DATA_FILE = "users.json"
file_lock = threading.Lock()

def load_data():
    with file_lock:
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return {}

def save_data(data):
    with file_lock:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

# ============================================
#  ИНИЦИАЛИЗАЦИЯ ПОЛЬЗОВАТЕЛЯ
# ============================================
def get_user(user_id):
    data = load_data()
    user_id = str(user_id)
    if user_id not in data:
        data[user_id] = {
            "balance": 0.0,
            "referrals": 0,
            "extra_spins": 0,
            "last_spin": None,
            "ref_by": None,
            "banned": False,
            "username": None,
            "withdraw_requests": [],
            "created_at": datetime.now().isoformat(),
            "used_promos": [],  # Использованные промокоды
            "used_checks": []   # Использованные чеки
        }
        save_data(data)
    return data[user_id]

def update_user(user_id, key, value):
    data = load_data()
    user_id = str(user_id)
    if user_id not in data:
        get_user(user_id)
    data[user_id][key] = value
    save_data(data)

def check_subscription(user_id):
    try:
        data = load_data()
        channel = data.get("required_channel", REQUIRED_CHANNEL)
        status = bot.get_chat_member(channel, user_id)
        return status.status in ["member", "administrator", "creator"]
    except:
        return False

# ============================================
#  КЛАВИАТУРЫ
# ============================================
def main_keyboard():
    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    kb.add(
        "🎰 Крутить слот",
        "👥 Моя реф ссылка",
        "📊 Статистика",
        "💎 Реферальная активность",
        "💰 Баланс",
        "💸 Вывести средства",
        "🏆 Турниры",
        "ℹ️ Правила"
    )
    return kb

def admin_keyboard():
    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    kb.add(
        "💳 Выдать баланс",
        "🎰 Выдать спины",
        "🔻 Забрать спины",
        "🔻 Забрать баланс",
        "📋 Заявки на вывод",
        "🚫 Бан",
        "📊 Админ статистика",
        "ℹ️ Инфо о человеке",
        "📨 Рассылка",
        "⚙️ Настройки",
        "🎫 Промокоды"
    )
    kb.add("📱 Обычный режим")
    return kb

def settings_keyboard():
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("💰 Мин. вывод", callback_data="set_min_withdraw"),
        InlineKeyboardButton("👥 Выплата за рефа", callback_data="set_ref_payout"),
        InlineKeyboardButton("🔒 Откл/Вкл выводы", callback_data="toggle_withdraw"),
        InlineKeyboardButton("📢 Обязат. подписки", callback_data="add_required_channel"),
        InlineKeyboardButton("🎫 Создать чек", callback_data="create_check"),
        InlineKeyboardButton("🔙 Назад", callback_data="back_to_admin")
    )
    return kb

def promo_keyboard():
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("📝 Создать промокод", callback_data="create_promo"),
        InlineKeyboardButton("📋 Список промокодов", callback_data="list_promos"),
        InlineKeyboardButton("🗑 Удалить промокод", callback_data="delete_promo"),
        InlineKeyboardButton("🔙 Назад", callback_data="back_to_admin")
    )
    return kb

# ============================================
#  ГЕНЕРАЦИЯ СЛОТА
# ============================================
def generate_spin():
    symbols = ["🍒", "🍋", "🍊", "🔔", "⭐", "7️⃣", "💎"]
    return [random.choice(symbols) for _ in range(3)]

def is_winning(combination):
    return combination[0] == "7️⃣" and combination[1] == "7️⃣" and combination[2] == "7️⃣"

# ============================================
#  КОМАНДЫ /start
# ============================================
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    
    # Проверка подписки
    if not check_subscription(user_id):
        kb = InlineKeyboardMarkup()
        data = load_data()
        channel = data.get("required_channel", REQUIRED_CHANNEL)
        kb.add(InlineKeyboardButton("📢 Подписаться на канал", url=f"https://t.me/{channel.replace('@', '')}"))
        kb.add(InlineKeyboardButton("✅ Проверить подписку", callback_data="check_sub"))
        bot.send_message(
            user_id,
            f"⚠️ Для использования бота подпишитесь на канал {data.get('required_channel', REQUIRED_CHANNEL)}!",
            reply_markup=kb
        )
        return
    
    # Обработка реферальной ссылки
    args = message.text.split()
    if len(args) > 1:
        param = args[1]
        
        # Проверка на чек
        if param.startswith("check_"):
            process_check_activation(user_id, param)
            return
        
        # Обычная реферальная ссылка
        if param.isdigit() and param != str(user_id):
            process_referral(user_id, int(param))
    
    # Основное меню
    user = get_user(user_id)
    user["username"] = message.from_user.username
    save_data(load_data())
    
    if user_id == ADMIN_ID:
        bot.send_message(user_id, "👑 Админ-панель", reply_markup=admin_keyboard())
    else:
        bot.send_message(
            user_id,
            "🎰 Добро пожаловать в DailySpin!\n\n"
            "🎲 Каждые 12 часов — 1 бесплатная прокрутка\n"
            "👥 За каждого друга +3 дополнительных спина\n\n"
            "💰 Выигрыш: 7️⃣7️⃣7️⃣ → $0.50\n"
            "💸 Мин. вывод: $0.50\n\n"
            "🍀 Удачи!",
            reply_markup=main_keyboard()
        )

# ============================================
#  ОБРАБОТКА РЕФЕРАЛОВ И ЧЕКОВ
# ============================================
def process_referral(user_id, ref_id):
    data = load_data()
    user_id_str = str(user_id)
    ref_id_str = str(ref_id)
    
    if data[user_id_str].get("ref_by") is None and not data[ref_id_str].get("banned", False):
        data[user_id_str]["ref_by"] = ref_id
        data[ref_id_str]["referrals"] += 1
        data[ref_id_str]["extra_spins"] += REFERRAL_BONUS
        save_data(data)
        
        bot.send_message(
            ref_id,
            f"🎉 Новый реферал! +{REFERRAL_BONUS} спинов\n"
            f"👤 @{data[user_id_str].get('username', 'Пользователь')}"
        )
        bot.send_message(user_id, "✅ Вы успешно активированы через реферала!")

def process_check_activation(user_id, check_code):
    data = load_data()
    user_id_str = str(user_id)
    
    # Проверяем, не использовал ли пользователь этот чек
    if check_code in data[user_id_str].get("used_checks", []):
        bot.send_message(user_id, "❌ Вы уже использовали этот чек!")
        return
    
    # Ищем чек
    for check in data.get("checks", []):
        if check["code"] == check_code:
            # Проверка на персональность
            if check["user"] and check["user"] != f"@{data[user_id_str].get('username', '')}":
                bot.send_message(user_id, "❌ Этот чек предназначен для другого пользователя!")
                return
            
            # Проверка лимита активаций
            if check["activations"] > 0 and check["used"] >= check["activations"]:
                bot.send_message(user_id, "❌ Чек уже использован максимальное количество раз!")
                return
            
            # Активация чека
            data[user_id_str]["balance"] += check["amount"]
            data[user_id_str]["used_checks"].append(check_code)
            check["used"] += 1
            save_data(data)
            
            bot.send_message(
                user_id,
                f"✅ Чек активирован!\n"
                f"💰 На баланс начислено: ${check['amount']}\n"
                f"💳 Текущий баланс: ${data[user_id_str]['balance']}"
            )
            return
    
    bot.send_message(user_id, "❌ Чек не найден или недействителен!")

# ============================================
#  ОБРАБОТКА INLINE КНОПОК
# ============================================
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    user_id = call.from_user.id
    data = load_data()
    
    if call.data == "check_sub":
        if check_subscription(user_id):
            if user_id == ADMIN_ID:
                kb = admin_keyboard()
            else:
                kb = main_keyboard()
            bot.edit_message_text(
                "✅ Подписка подтверждена!",
                call.message.chat.id,
                call.message.message_id
            )
            bot.send_message(user_id, "Меню:", reply_markup=kb)
        else:
            bot.answer_callback_query(call.id, "❌ Вы не подписаны!", show_alert=True)
    
    elif call.data == "back_to_admin":
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.send_message(user_id, "👑 Админ-панель", reply_markup=admin_keyboard())
    
    # ===== НАСТРОЙКИ =====
    elif call.data == "set_min_withdraw":
        bot.send_message(user_id, "✏️ Введите новый минимальный вывод (в $):")
        bot.register_next_step_handler(call.message, set_min_withdraw_value)
        bot.delete_message(call.message.chat.id, call.message.message_id)
    
    elif call.data == "set_ref_payout":
        bot.send_message(user_id, "✏️ Введите новую выплату за реферала (в спинах):")
        bot.register_next_step_handler(call.message, set_ref_payout_value)
        bot.delete_message(call.message.chat.id, call.message.message_id)
    
    elif call.data == "toggle_withdraw":
        data["withdraw_enabled"] = not data.get("withdraw_enabled", True)
        save_data(data)
        status = "ВКЛЮЧЕНЫ" if data["withdraw_enabled"] else "ОТКЛЮЧЕНЫ"
        bot.answer_callback_query(call.id, f"Выводы {status}")
        bot.edit_message_text(
            f"✅ Выводы {status}",
            call.message.chat.id,
            call.message.message_id
        )
    
    elif call.data == "add_required_channel":
        bot.send_message(user_id, "✏️ Введите username канала (например @channel):")
        bot.register_next_step_handler(call.message, add_required_channel)
        bot.delete_message(call.message.chat.id, call.message.message_id)
    
    elif call.data == "create_check":
        bot.send_message(user_id, "✏️ Введите сумму чека (мин. 0.10$):")
        bot.register_next_step_handler(call.message, process_check_amount)
        bot.delete_message(call.message.chat.id, call.message.message_id)
    
    # ===== ПРОМОКОДЫ =====
    elif call.data == "create_promo":
        bot.delete_message(call.message.chat.id, call.message.message_id)
        msg = bot.send_message(
            user_id,
            "✏️ Создание промокода. Введите данные в формате:\n"
            "`Название | Кол-во активаций | Кол-во спинов`\n\n"
            "Пример: `WELCOME | 100 | 3`"
        )
        bot.register_next_step_handler(msg, create_promo_code)
    
    elif call.data == "list_promos":
        promos = data.get("promocodes", {})
        if not promos:
            text = "📋 Список промокодов пуст"
        else:
            text = "📋 Список промокодов:\n\n"
            for name, info in promos.items():
                text += f"🔹 {name}\n"
                text += f"   Спинов: {info['spins']}\n"
                text += f"   Активаций: {info['used']}/{info['activations']}\n"
                text += f"   Статус: {'✅ Активен' if info['active'] else '❌ Неактивен'}\n\n"
        
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id)
        bot.send_message(user_id, "Выберите действие:", reply_markup=promo_keyboard())
    
    elif call.data == "delete_promo":
        bot.send_message(user_id, "✏️ Введите название промокода для удаления:")
        bot.register_next_step_handler(call.message, delete_promo_code)
        bot.delete_message(call.message.chat.id, call.message.message_id)
    
    elif call.data == "promo_menu":
        bot.edit_message_text(
            "🎫 Управление промокодами:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=promo_keyboard()
        )

# ============================================
#  СОЗДАНИЕ И УДАЛЕНИЕ ПРОМОКОДОВ
# ============================================
def create_promo_code(message):
    try:
        parts = message.text.split("|")
        if len(parts) != 3:
            bot.send_message(message.chat.id, "❌ Неверный формат! Используйте: Название | Активации | Спины")
            return
        
        name = parts[0].strip()
        activations = int(parts[1].strip())
        spins = int(parts[2].strip())
        
        if name in load_data().get("promocodes", {}):
            bot.send_message(message.chat.id, "❌ Промокод с таким названием уже существует!")
            return
        
        data = load_data()
        if "promocodes" not in data:
            data["promocodes"] = {}
        
        data["promocodes"][name] = {
            "spins": spins,
            "activations": activations,
            "used": 0,
            "active": True,
            "created_at": datetime.now().isoformat()
        }
        save_data(data)
        
        bot.send_message(
            message.chat.id,
            f"✅ Промокод создан!\n"
            f"🔹 Название: {name}\n"
            f"🎰 Спинов: {spins}\n"
            f"🔄 Активаций: {activations}\n\n"
            f"Команда для ввода: /promo {name}"
        )
    except ValueError:
        bot.send_message(message.chat.id, "❌ Введите корректные числа для активаций и спинов!")

def delete_promo_code(message):
    name = message.text.strip()
    data = load_data()
    
    if "promocodes" in data and name in data["promocodes"]:
        del data["promocodes"][name]
        save_data(data)
        bot.send_message(message.chat.id, f"✅ Промокод '{name}' удален!")
    else:
        bot.send_message(message.chat.id, "❌ Промокод не найден!")

# ============================================
#  АКТИВАЦИЯ ПРОМОКОДА
# ============================================
@bot.message_handler(commands=['promo'])
def activate_promo(message):
    user_id = message.from_user.id
    args = message.text.split()
    
    if len(args) < 2:
        bot.send_message(user_id, "❌ Используйте: /promo НАЗВАНИЕ")
        return
    
    promo_name = args[1]
    data = load_data()
    user_id_str = str(user_id)
    
    # Проверка наличия промокода
    if "promocodes" not in data or promo_name not in data["promocodes"]:
        bot.send_message(user_id, "❌ Промокод не найден!")
        return
    
    promo = data["promocodes"][promo_name]
    
    # Проверка активности
    if not promo.get("active", True):
        bot.send_message(user_id, "❌ Промокод неактивен!")
        return
    
    # Проверка лимита
    if promo["activations"] > 0 and promo["used"] >= promo["activations"]:
        bot.send_message(user_id, "❌ Промокод уже использован максимальное количество раз!")
        return
    
    # Проверка, использовал ли уже пользователь этот промокод
    if promo_name in data[user_id_str].get("used_promos", []):
        bot.send_message(user_id, "❌ Вы уже использовали этот промокод!")
        return
    
    # Активация
    data[user_id_str]["extra_spins"] += promo["spins"]
    data[user_id_str]["used_promos"].append(promo_name)
    promo["used"] += 1
    
    # Если достигнут лимит - деактивируем
    if promo["activations"] > 0 and promo["used"] >= promo["activations"]:
        promo["active"] = False
    
    save_data(data)
    
    bot.send_message(
        user_id,
        f"✅ Промокод активирован!\n"
        f"🎰 +{promo['spins']} спинов\n"
        f"🔄 Доп. спинов: {data[user_id_str]['extra_spins']}"
    )

# ============================================
#  НАСТРОЙКИ (ШАГИ)
# ============================================
def process_check_amount(message):
    try:
        amount = float(message.text.replace("$", "").strip())
        if amount < CHECK_AMOUNT_MIN:
            bot.send_message(message.chat.id, f"❌ Минимальная сумма: ${CHECK_AMOUNT_MIN}")
            return
        
        bot.send_message(
            message.chat.id,
            "✏️ Введите количество активаций (или 0 для безлимита):"
        )
        bot.register_next_step_handler(message, lambda m: process_check_activations(m, amount))
    except:
        bot.send_message(message.chat.id, "❌ Введите число!")

def process_check_activations(message, amount):
    try:
        activations = int(message.text)
        bot.send_message(
            message.chat.id,
            "✏️ Введите @username для персонального чека (или '-' для общего):"
        )
        bot.register_next_step_handler(message, lambda m: process_check_user(m, amount, activations))
    except:
        bot.send_message(message.chat.id, "❌ Введите число!")

def process_check_user(message, amount, activations):
    username = message.text.strip()
    if username == "-":
        username = None
    
    # Генерируем код чека
    code = f"CHECK_{random.randint(100000, 999999)}_{int(time.time())}"
    
    data = load_data()
    if "checks" not in data:
        data["checks"] = []
    
    check_data = {
        "code": code,
        "amount": amount,
        "activations": activations,
        "used": 0,
        "user": username,
        "created_at": datetime.now().isoformat()
    }
    data["checks"].append(check_data)
    save_data(data)
    
    link = f"https://t.me/{bot.get_me().username}?start={code}"
    bot.send_message(
        message.chat.id,
        f"✅ Чек создан!\n"
        f"💰 Сумма: ${amount}\n"
        f"👤 Для: {username or 'Всех'}\n"
        f"🔄 Активаций: {activations or '∞'}\n\n"
        f"🔗 Ссылка: {link}"
    )

def set_min_withdraw_value(message):
    try:
        value = float(message.text.replace("$", "").strip())
        if value < 0:
            bot.send_message(message.chat.id, "❌ Значение должно быть больше 0!")
            return
        data = load_data()
        data["min_withdraw"] = value
        save_data(data)
        bot.send_message(message.chat.id, f"✅ Мин. вывод установлен: ${value}")
    except:
        bot.send_message(message.chat.id, "❌ Введите число!")

def set_ref_payout_value(message):
    try:
        value = int(message.text)
        if value < 0:
            bot.send_message(message.chat.id, "❌ Значение должно быть больше 0!")
            return
        data = load_data()
        data["ref_payout"] = value
        save_data(data)
        bot.send_message(message.chat.id, f"✅ Выплата за рефа: {value} спинов")
    except:
        bot.send_message(message.chat.id, "❌ Введите число!")

def add_required_channel(message):
    channel = message.text.strip()
    if not channel.startswith("@"):
        channel = "@" + channel
    
    data = load_data()
    data["required_channel"] = channel
    save_data(data)
    bot.send_message(message.chat.id, f"✅ Обязательная подписка: {channel}")

# ============================================
#  СПИН
# ============================================
@bot.message_handler(func=lambda message: message.text == "🎰 Крутить слот")
def spin_slot(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    
    if user.get("banned", False):
        bot.send_message(user_id, "⛔ Вы забанены!")
        return
    
    # Проверка подписки
    if not check_subscription(user_id):
        bot.send_message(user_id, "❌ Подпишитесь на канал!")
        return
    
    now = datetime.now()
    
    # Проверка бесплатного спина
    if user["last_spin"] is None or (now - datetime.fromisoformat(user["last_spin"])).total_seconds() >= FREE_SPIN_INTERVAL:
        user["last_spin"] = now.isoformat()
        spin_type = "Бесплатный спин"
    elif user["extra_spins"] > 0:
        user["extra_spins"] -= 1
        spin_type = "Дополнительный спин"
    else:
        # Высчитываем время до следующего спина
        if user["last_spin"]:
            last = datetime.fromisoformat(user["last_spin"])
            next_spin = last + timedelta(seconds=FREE_SPIN_INTERVAL)
            remaining = int((next_spin - now).total_seconds())
            hours = remaining // 3600
            minutes = (remaining % 3600) // 60
            bot.send_message(
                user_id,
                f"⏳ Следующий бесплатный спин через: {hours}ч {minutes}мин\n"
                f"👥 Приглашайте друзей для +{REFERRAL_BONUS} спинов!"
            )
            return
    
    # Генерация результата
    result = generate_spin()
    result_str = " ".join(result)
    
    # Проверка выигрыша
    if is_winning(result):
        user["balance"] += WIN_AMOUNT
        win_text = f"✨🎉 ВЫИГРЫШ! +${WIN_AMOUNT} 🎉✨"
    else:
        win_text = "❌ Не выиграно. Попробуйте еще раз!"
    
    update_user(user_id, "balance", user["balance"])
    update_user(user_id, "extra_spins", user["extra_spins"])
    update_user(user_id, "last_spin", user["last_spin"])
    
    bot.send_message(
        user_id,
        f"{spin_type}\n"
        f"🎰 [{result_str}]\n\n"
        f"{win_text}\n\n"
        f"💰 Баланс: ${user['balance']:.2f}\n"
        f"🔄 Доп. спинов: {user['extra_spins']}"
    )

# ============================================
#  ОСТАЛЬНЫЕ КОМАНДЫ ПОЛЬЗОВАТЕЛЯ
# ============================================
@bot.message_handler(func=lambda message: message.text == "👥 Моя реф ссылка")
def my_referral(message):
    user_id = message.from_user.id
    link = f"https://t.me/{bot.get_me().username}?start={user_id}"
    bot.send_message(
        user_id,
        f"🔗 Ваша реферальная ссылка:\n"
        f"{link}\n\n"
        f"👥 Приглашено: {get_user(user_id)['referrals']}\n"
        f"🎰 +{REFERRAL_BONUS} спинов за каждого друга!"
    )

@bot.message_handler(func=lambda message: message.text == "💰 Баланс")
def balance(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    bot.send_message(
        user_id,
        f"💰 Ваш баланс: ${user['balance']:.2f}\n"
        f"🔄 Доп. спинов: {user['extra_spins']}"
    )

@bot.message_handler(func=lambda message: message.text == "📊 Статистика")
def stats(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    
    now = datetime.now()
    if user["last_spin"]:
        last = datetime.fromisoformat(user["last_spin"])
        next_spin = last + timedelta(seconds=FREE_SPIN_INTERVAL)
        remaining = max(0, int((next_spin - now).total_seconds()))
        hours = remaining // 3600
        minutes = (remaining % 3600) // 60
        time_left = f"{hours}ч {minutes}мин"
    else:
        time_left = "Готово к использованию!"
    
    bot.send_message(
        user_id,
        f"📊 Ваша статистика:\n"
        f"💰 Баланс: ${user['balance']:.2f}\n"
        f"👥 Рефералов: {user['referrals']}\n"
        f"🔄 Доп. спинов: {user['extra_spins']}\n"
        f"⏳ До бесплатного спина: {time_left}"
    )

@bot.message_handler(func=lambda message: message.text == "💎 Реферальная активность")
def referral_activity(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    
    level = "Менее 10 рефералов"
    if user["referrals"] >= 50:
        level = "🌟 Легенда (50+)"
    elif user["referrals"] >= 20:
        level = "⭐ Продвинутый (20+)"
    elif user["referrals"] >= 10:
        level = "💎 Партнер (10+)"
    
    bot.send_message(
        user_id,
        f"💎 Реферальная активность\n\n"
        f"👥 Рефералов: {user['referrals']}\n"
        f"🏆 Ваш уровень: {level}\n"
        f"🎰 +{REFERRAL_BONUS} спинов за каждого реферала"
    )

@bot.message_handler(func=lambda message: message.text == "💸 Вывести средства")
def withdraw(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    
    if user.get("banned", False):
        bot.send_message(user_id, "⛔ Вы забанены!")
        return
    
    data = load_data()
    if not data.get("withdraw_enabled", True):
        bot.send_message(user_id, "❌ Вывод средств временно отключен!")
        return
    
    min_withdraw = data.get("min_withdraw", MIN_WITHDRAW)
    
    if user["balance"] < min_withdraw:
        bot.send_message(
            user_id,
            f"❌ Минимальная сумма для вывода: ${min_withdraw}\n"
            f"💰 Ваш баланс: ${user['balance']:.2f}"
        )
        return
    
    # Создаем заявку
    if "withdraw_requests" not in data:
        data["withdraw_requests"] = []
    
    request = {
        "user_id": user_id,
        "username": message.from_user.username,
        "amount": user["balance"],
        "status": "pending",
        "created_at": datetime.now().isoformat()
    }
    data["withdraw_requests"].append(request)
    data[str(user_id)]["withdraw_requests"].append(request)
    save_data(data)
    
    bot.send_message(
        user_id,
        f"✅ Заявка на вывод отправлена!\n"
        f"💰 Сумма: ${user['balance']:.2f}\n"
        f"⏳ Ожидайте подтверждения администратором."
    )

@bot.message_handler(func=lambda message: message.text == "🏆 Турниры")
def tournaments(message):
    bot.send_message(
        message.from_user.id,
        "🏆 Турниры\n\n"
        "Еженедельный турнир рефоводов:\n"
        "💰 Призовой фонд: 700 прокруток\n\n"
        "🥇 1 место → 400 прокруток\n"
        "🥈 2 место → 180 прокруток\n"
        "🥉 3 место → 120 прокруток\n\n"
        f"👥 Ваш результат: {get_user(message.from_user.id)['referrals']} приглашений"
    )

@bot.message_handler(func=lambda message: message.text == "ℹ️ Правила")
def rules(message):
    bot.send_message(
        message.from_user.id,
        "📜 Правила игры:\n\n"
        "🎲 Каждые 12 часов — 1 бесплатная прокрутка\n"
        "👥 +3 спина за каждого приглашенного друга\n\n"
        "💰 Выигрыш: 7️⃣7️⃣7️⃣ → $0.50\n"
        "❌ Любые другие комбинации — не выигрышные\n\n"
        "💸 Минимальный вывод: $0.50\n\n"
        "🍀 Удачи!"
    )

# ============================================
#  АДМИН КОМАНДЫ
# ============================================
@bot.message_handler(func=lambda message: message.text == "📱 Обычный режим" and message.from_user.id == ADMIN_ID)
def switch_to_user(message):
    bot.send_message(ADMIN_ID, "📱 Обычный режим", reply_markup=main_keyboard())

@bot.message_handler(func=lambda message: message.text == "⚙️ Настройки" and message.from_user.id == ADMIN_ID)
def settings(message):
    bot.send_message(ADMIN_ID, "⚙️ Настройки:", reply_markup=settings_keyboard())

@bot.message_handler(func=lambda message: message.text == "🎫 Промокоды" and message.from_user.id == ADMIN_ID)
def promo_menu(message):
    bot.send_message(ADMIN_ID, "🎫 Управление промокодами:", reply_markup=promo_keyboard())

@bot.message_handler(func=lambda message: message.text == "💳 Выдать баланс" and message.from_user.id == ADMIN_ID)
def admin_add_balance(message):
    bot.send_message(ADMIN_ID, "✏️ Введите ID пользователя и сумму (через пробел):\nПример: `123456789 5`")
    bot.register_next_step_handler(message, process_add_balance)

def process_add_balance(message):
    try:
        parts = message.text.split()
        user_id = int(parts[0])
        amount = float(parts[1])
        user = get_user(user_id)
        user["balance"] += amount
        save_data(load_data())
        bot.send_message(
            ADMIN_ID,
            f"✅ Начислено ${amount} пользователю {user_id}\n"
            f"💰 Новый баланс: ${user['balance']:.2f}"
        )
    except:
        bot.send_message(ADMIN_ID, "❌ Неверный формат! Используйте: ID Сумма")

@bot.message_handler(func=lambda message: message.text == "🎰 Выдать спины" and message.from_user.id == ADMIN_ID)
def admin_add_spins(message):
    bot.send_message(ADMIN_ID, "✏️ Введите ID пользователя и кол-во спинов (через пробел):\nПример: `123456789 10`")
    bot.register_next_step_handler(message, process_add_spins)

def process_add_spins(message):
    try:
        parts = message.text.split()
        user_id = int(parts[0])
        spins = int(parts[1])
        user = get_user(user_id)
        user["extra_spins"] += spins
        save_data(load_data())
        bot.send_message(
            ADMIN_ID,
            f"✅ Начислено {spins} спинов пользователю {user_id}\n"
            f"🔄 Теперь: {user['extra_spins']} спинов"
        )
    except:
        bot.send_message(ADMIN_ID, "❌ Неверный формат! Используйте: ID Спины")

@bot.message_handler(func=lambda message: message.text == "🔻 Забрать спины" and message.from_user.id == ADMIN_ID)
def admin_remove_spins(message):
    bot.send_message(ADMIN_ID, "✏️ Введите ID пользователя и кол-во спинов (через пробел):\nПример: `123456789 5`")
    bot.register_next_step_handler(message, process_remove_spins)

def process_remove_spins(message):
    try:
        parts = message.text.split()
        user_id = int(parts[0])
        spins = int(parts[1])
        user = get_user(user_id)
        user["extra_spins"] = max(0, user["extra_spins"] - spins)
        save_data(load_data())
        bot.send_message(
            ADMIN_ID,
            f"✅ Забрано {spins} спинов у {user_id}\n"
            f"🔄 Осталось: {user['extra_spins']} спинов"
        )
    except:
        bot.send_message(ADMIN_ID, "❌ Неверный формат!")

@bot.message_handler(func=lambda message: message.text == "🔻 Забрать баланс" and message.from_user.id == ADMIN_ID)
def admin_remove_balance(message):
    bot.send_message(ADMIN_ID, "✏️ Введите ID пользователя и сумму (через пробел):\nПример: `123456789 2.5`")
    bot.register_next_step_handler(message, process_remove_balance)

def process_remove_balance(message):
    try:
        parts = message.text.split()
        user_id = int(parts[0])
        amount = float(parts[1])
        user = get_user(user_id)
        user["balance"] = max(0, user["balance"] - amount)
        save_data(load_data())
        bot.send_message(
            ADMIN_ID,
            f"✅ Забрано ${amount} у {user_id}\n"
            f"💰 Новый баланс: ${user['balance']:.2f}"
        )
    except:
        bot.send_message(ADMIN_ID, "❌ Неверный формат!")

@bot.message_handler(func=lambda message: message.text == "📋 Заявки на вывод" and message.from_user.id == ADMIN_ID)
def admin_withdraw_requests(message):
    data = load_data()
    requests = data.get("withdraw_requests", [])
    pending = [r for r in requests if r.get("status") == "pending"]
    
    if not pending:
        bot.send_message(ADMIN_ID, "📋 Нет активных заявок на вывод!")
        return
    
    text = "📋 Заявки на вывод:\n\n"
    for i, req in enumerate(pending, 1):
        text += f"{i}. @{req.get('username', 'Unknown')} | ${req['amount']:.2f} | ID: {req['user_id']}\n"
    
    bot.send_message(ADMIN_ID, text)
    bot.send_message(
        ADMIN_ID,
        "✏️ Введите номер заявки для подтверждения или 'отмена' для отклонения:\n"
        "Пример: `1 подтвердить` или `1 отмена`"
    )
    bot.register_next_step_handler(message, process_withdraw_request)

def process_withdraw_request(message):
    try:
        parts = message.text.split()
        if len(parts) != 2:
            bot.send_message(ADMIN_ID, "❌ Неверный формат!")
            return
        
        idx = int(parts[0]) - 1
        action = parts[1].lower()
        
        data = load_data()
        pending = [r for r in data.get("withdraw_requests", []) if r.get("status") == "pending"]
        
        if idx < 0 or idx >= len(pending):
            bot.send_message(ADMIN_ID, "❌ Заявка не найдена!")
            return
        
        req = pending[idx]
        
        if action == "подтвердить":
            req["status"] = "approved"
            bot.send_message(
                req["user_id"],
                f"✅ Ваша заявка на вывод ${req['amount']:.2f} подтверждена!"
            )
            bot.send_message(ADMIN_ID, f"✅ Заявка #{idx+1} подтверждена!")
        elif action == "отмена" or action == "отклонить":
            req["status"] = "rejected"
            user = get_user(req["user_id"])
            user["balance"] += req["amount"]  # Возвращаем деньги
            save_data(data)
            bot.send_message(
                req["user_id"],
                f"❌ Ваша заявка на вывод ${req['amount']:.2f} отклонена.\n"
                f"💰 Средства возвращены на баланс."
            )
            bot.send_message(ADMIN_ID, f"❌ Заявка #{idx+1} отклонена!")
        else:
            bot.send_message(ADMIN_ID, "❌ Действие: 'подтвердить' или 'отмена'")
            return
        
        save_data(data)
    except:
        bot.send_message(ADMIN_ID, "❌ Ошибка! Используйте: Номер подтвердить/отмена")

@bot.message_handler(func=lambda message: message.text == "🚫 Бан" and message.from_user.id == ADMIN_ID)
def admin_ban(message):
    bot.send_message(ADMIN_ID, "✏️ Введите ID пользователя для бана/разбана:")
    bot.register_next_step_handler(message, process_ban)

def process_ban(message):
    try:
        user_id = int(message.text.strip())
        user = get_user(user_id)
        user["banned"] = not user.get("banned", False)
        save_data(load_data())
        status = "забанен" if user["banned"] else "разбанен"
        bot.send_message(ADMIN_ID, f"✅ Пользователь {user_id} {status}!")
        bot.send_message(
            user_id,
            f"⛔ Вы были {status} администратором!"
        )
    except:
        bot.send_message(ADMIN_ID, "❌ Введите корректный ID!")

@bot.message_handler(func=lambda message: message.text == "📊 Админ статистика" and message.from_user.id == ADMIN_ID)
def admin_stats(message):
    data = load_data()
    users = [u for u in data.values() if isinstance(u, dict) and not u.get("banned", False)]
    banned = [u for u in data.values() if isinstance(u, dict) and u.get("banned", False)]
    
    total_balance = sum(u.get("balance", 0) for u in data.values() if isinstance(u, dict))
    
    bot.send_message(
        ADMIN_ID,
        f"📊 Админ статистика:\n\n"
        f"👥 Всего пользователей: {len(data)}\n"
        f"✅ Активных: {len(users)}\n"
        f"⛔ Забанено: {len(banned)}\n"
        f"💰 Общий баланс: ${total_balance:.2f}"
    )

@bot.message_handler(func=lambda message: message.text == "ℹ️ Инфо о человеке" and message.from_user.id == ADMIN_ID)
def admin_info(message):
    bot.send_message(ADMIN_ID, "✏️ Введите ID пользователя:")
    bot.register_next_step_handler(message, process_admin_info)

def process_admin_info(message):
    try:
        user_id = int(message.text.strip())
        user = get_user(user_id)
        
        text = f"ℹ️ Информация о пользователе {user_id}:\n\n"
        text += f"💰 Баланс: ${user['balance']:.2f}\n"
        text += f"👥 Рефералов: {user['referrals']}\n"
        text += f"🔄 Доп. спинов: {user['extra_spins']}\n"
        text += f"⛔ Статус: {'Забанен' if user.get('banned', False) else 'Активен'}\n"
        text += f"📅 Создан: {user['created_at']}\n"
        text += f"👤 Приглашен: {user.get('ref_by', 'Нет')}"
        
        bot.send_message(ADMIN_ID, text)
    except:
        bot.send_message(ADMIN_ID, "❌ Введите корректный ID!")

@bot.message_handler(func=lambda message: message.text == "📨 Рассылка" and message.from_user.id == ADMIN_ID)
def admin_mailing(message):
    bot.send_message(
        ADMIN_ID,
        "✏️ Введите текст для рассылки:\n"
        "Для добавления инлайн-кнопки используйте формат:\n"
        "Текст | Кнопка: ссылка\n"
        "Пример: Привет! | Наш канал: https://t.me/..."
    )
    bot.register_next_step_handler(message, process_mailing)

def process_mailing(message):
    text = message.text
    kb = None
    
    # Проверка на кнопку
    if "|" in text:
        parts = text.split("|")
        text = parts[0].strip()
        button_parts = parts[1].strip().split(":", 1)
        if len(button_parts) == 2:
            kb = InlineKeyboardMarkup()
            kb.add(InlineKeyboardButton(button_parts[0].strip(), url=button_parts[1].strip()))
    
    # Отправка всем пользователям
    data = load_data()
    sent = 0
    failed = 0
    
    for user_id in data.keys():
        if user_id.isdigit() and not data[user_id].get("banned", False):
            try:
                if kb:
                    bot.send_message(int(user_id), text, reply_markup=kb)
                else:
                    bot.send_message(int(user_id), text)
                sent += 1
                time.sleep(0.1)  # Защита от ограничений
            except:
                failed += 1
    
    bot.send_message(
        ADMIN_ID,
        f"✅ Рассылка завершена!\n"
        f"📨 Отправлено: {sent}\n"
        f"❌ Не отправлено: {failed}"
    )

# ============================================
#  ЗАПУСК
# ============================================
if __name__ == "__main__":
    print("🚀 Бот запущен!")
    try:
        bot.polling(none_stop=True, interval=0)
    except Exception as e:
        print(f"Ошибка: {e}")
        time.sleep(5)
