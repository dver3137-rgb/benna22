import os
import time
import threading
import telebot
from telebot import types
from flask import Flask

# Настройки
TOKEN = os.environ.get("BOT_TOKEN", "8710880919:AAGchx-nyUdUnKosqWZByLAeWoM4tuKQW5M")
ADMIN_ID = 1500025483

USERS_FILE = "users.txt"
LESSONS_FILE = "lessons.txt"
BELLS_FILE = "bells.txt"
STATS_LOG_FILE = "requests_log.txt"

bot = telebot.TeleBot(TOKEN)

# Веб-сервер для Render
app = Flask(__name__)

@app.route("/")
def home():
    return "Bot is alive!"

# Антиспам
user_last_message_time = {}

def is_spamming(user_id):
    current_time = time.time()
    last_time = user_last_message_time.get(user_id, 0)
    if current_time - last_time < 1.5:
        return True
    user_last_message_time[user_id] = current_time
    return False

def read_file_id(filename):
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as f:
            val = f.read().strip()
            return val if val else None
    return None

def write_file_id(filename, file_id):
    with open(filename, "w", encoding="utf-8") as f:
        f.write(file_id)

# Кэш расписаний в памяти
cached_lessons_id = read_file_id(LESSONS_FILE)
cached_bells_id = read_file_id(BELLS_FILE)

# База пользователей
def load_users():
    users = set()
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.isdigit():
                    users.add(int(line))
    return users

known_users = load_users()
users_lock = threading.Lock()

def register_user(chat_id):
    with users_lock:
        if chat_id not in known_users:
            known_users.add(chat_id)
            with open(USERS_FILE, "a", encoding="utf-8") as f:
                f.write(f"{chat_id}\n")

def notify_users(text):
    users = list(known_users)
    if not users:
        return 0, 0
    sent = 0
    failed = 0
    for uid in users:
        try:
            bot.send_message(uid, text, reply_markup=build_main_keyboard())
            sent += 1
            time.sleep(0.05)
        except Exception:
            failed += 1
    return sent, failed

# Статистика запросов
stats_lock = threading.Lock()
stats_data = {
    "lessons_requests": 0,
    "bells_requests": 0,
    "other_requests": 0,
    "broadcasts_sent": 0,
}

def format_user_label(user):
    name = " ".join(filter(None, [user.first_name, user.last_name])).strip() or "Без имени"
    uname = f"@{user.username}" if user.username else "без_юзернейма"
    return f"{name} ({uname}, ID: {user.id})"

def log_request(user, action_name):
    with stats_lock:
        if action_name == "lessons":
            stats_data["lessons_requests"] += 1
            readable = "Расписание уроков"
        elif action_name == "bells":
            stats_data["bells_requests"] += 1
            readable = "Расписание звонков"
        else:
            stats_data["other_requests"] += 1
            readable = action_name

        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        line = f"[{stamp}] {format_user_label(user)} -> {readable}\n"
        try:
            with open(STATS_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception:
            pass

def build_main_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton("📅 Расписание уроков")
    btn2 = types.KeyboardButton("🔔 Расписание звонков")
    markup.add(btn1, btn2)
    return markup

@bot.message_handler(commands=["start"])
def start(message):
    if is_spamming(message.from_user.id):
        return
    register_user(message.chat.id)
    log_request(message.from_user, "/start")
    bot.send_message(
        message.chat.id,
        "Привет! Выбери расписание:",
        reply_markup=build_main_keyboard()
    )

@bot.message_handler(commands=["stats"])
def stats_command(message):
    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "⛔ Статистика доступна только админу.")
        return

    with stats_lock:
        s = dict(stats_data)
    users_count = len(known_users)

    recent_lines = []
    if os.path.exists(STATS_LOG_FILE):
        with open(STATS_LOG_FILE, "r", encoding="utf-8") as f:
            recent_lines = [ln.strip() for ln in f.readlines()[-15:]]

    recent_text = "\n".join(recent_lines) if recent_lines else "Пока пусто"

    text = (
        "📊 <b>Статистика бота</b>\n\n"
        f"👥 Известных чатов: <b>{users_count}</b>\n"
        f"📅 Запросов расписания уроков: <b>{s['lessons_requests']}</b>\n"
        f"🔔 Запросов расписания звонков: <b>{s['bells_requests']}</b>\n"
        f"💬 Прочих сообщений/команд: <b>{s['other_requests']}</b>\n"
        f"📣 Проведено рассылок: <b>{s['broadcasts_sent']}</b>\n\n"
        f"🕒 <b>Последние 15 запросов:</b>\n<code>{recent_text}</code>"
    )
    bot.send_message(message.chat.id, text, parse_mode="HTML")

@bot.message_handler(content_types=["photo"])
def handle_photo(message):
    global cached_lessons_id, cached_bells_id
    register_user(message.chat.id)

    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "⛔ У вас нет прав для обновления расписания.")
        return

    photo_id = message.photo[-1].file_id
    caption = message.caption or ""
    caption_lower = caption.lower().strip()

    # Рассылка самой фотки всем по команде /broadcast или /рассылка
    if caption_lower.startswith("/broadcast") or caption_lower.startswith("/рассылка"):
        parts = caption.split(maxsplit=1)
        custom_caption = parts[1] if len(parts) > 1 else None
        users = list(known_users)

        if not users:
            bot.reply_to(message, "Список получателей пока пуст.")
            return

        bot.reply_to(message, f"🚀 Начинаю рассылку на {len(users)} чел...")
        sent = 0
        failed = 0

        for uid in users:
            try:
                bot.send_photo(uid, photo_id, caption=custom_caption)
                sent += 1
                time.sleep(0.05)
            except Exception:
                failed += 1

        with stats_lock:
            stats_data["broadcasts_sent"] += 1

        bot.send_message(
            message.chat.id,
            f"✅ Рассылка завершена.\nДоставлено: {sent}\nОшибок/заблокировали: {failed}"
        )
        return

    # Обновление расписания + авто-уведомление всем
    if "звонок" in caption_lower or "звонки" in caption_lower:
        write_file_id(BELLS_FILE, photo_id)
        cached_bells_id = photo_id
        bot.reply_to(message, "✅ Фото расписания звонков сохранено! Рассылаю уведомление...")
        sent, failed = notify_users("🔔 Расписание звонков обновилось, можешь смотреть по кнопке!")
    else:
        write_file_id(LESSONS_FILE, photo_id)
        cached_lessons_id = photo_id
        bot.reply_to(message, "✅ Фото расписания уроков сохранено! Рассылаю уведомление...")
        sent, failed = notify_users("📅 Расписание уроков обновилось, можешь смотреть по кнопке!")

    bot.send_message(
        message.chat.id,
        f"📣 Уведомление отправлено.\nДоставлено: {sent}\nОшибок: {failed}"
    )

@bot.message_handler(func=lambda message: True)
def handle_text(message):
    if is_spamming(message.from_user.id):
        return
    register_user(message.chat.id)

    if message.text == "📅 Расписание уроков":
        log_request(message.from_user, "lessons")
        if cached_lessons_id:
            bot.send_photo(message.chat.id, cached_lessons_id, caption="📅 Актуальное расписание уроков")
        else:
            bot.send_message(message.chat.id, "Расписание уроков еще не загружено.")

    elif message.text == "🔔 Расписание звонков":
        log_request(message.from_user, "bells")
        if cached_bells_id:
            bot.send_photo(message.chat.id, cached_bells_id, caption="🔔 Актуальное расписание звонков")
        else:
            bot.send_message(message.chat.id, "Расписание звонков еще не загружено.")

    else:
        log_request(message.from_user, f"Текст: {message.text[:40]}")
        bot.send_message(
            message.chat.id,
            "Нажми на одну из кнопок снизу 👇",
            reply_markup=build_main_keyboard()
        )

def run_bot():
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
        except Exception:
            time.sleep(3)

if __name__ == "__main__":
    threading.Thread(target=run_bot, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
