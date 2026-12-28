import html
import os
import time
import threading
import telebot
from telebot import types
from flask import Flask

# Настройки
TOKEN = os.environ.get("BOT_TOKEN", "8710880919:AAGchx-nyUdUnKosqWZByLAeWoM4tuKQW5M")
ADMIN_ID = 1500025483
TWINK_ID = 9012013071

USERS_FILE = "users.txt"
LESSONS_FILE = "lessons.txt"
BELLS_FILE = "bells.txt"
STATS_LOG_FILE = "requests_log.txt"
SUGGEST_LOG_FILE = "suggestions_log.txt"

SUGGEST_COOLDOWN = 45

bot = telebot.TeleBot(TOKEN)

# Веб-сервер для Render
app = Flask(__name__)

@app.route("/")
def home():
    return "Bot is alive!"

# Антиспам
user_last_message_time = {}
last_suggestion_time = {}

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

# Состояния предложки и админ-меню
state_lock = threading.Lock()
waiting_suggestion = set()
admin_state = None  # None | "set_lessons" | "set_bells" | "broadcast_photo" | "broadcast_text"

def clear_user_state(user_id):
    global admin_state
    with state_lock:
        waiting_suggestion.discard(user_id)
        if user_id == ADMIN_ID:
            admin_state = None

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

def log_suggestion(line):
    try:
        with open(SUGGEST_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def build_main_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton("📅 Расписание уроков")
    btn2 = types.KeyboardButton("🔔 Расписание звонков")
    btn3 = types.KeyboardButton("💡 Предложка")
    markup.add(btn1, btn2)
    markup.add(btn3)
    return markup

def build_cancel_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(types.KeyboardButton("❌ Отмена"))
    return markup

def build_admin_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(
        types.KeyboardButton("🖼 Обновить уроки"),
        types.KeyboardButton("🔔 Обновить звонки"),
    )
    markup.add(
        types.KeyboardButton("📸 Фото всем"),
        types.KeyboardButton("✉️ Текст всем"),
    )
    markup.add(
        types.KeyboardButton("📄 Лог"),
        types.KeyboardButton("❌ Отмена"),
    )
    return markup

@bot.message_handler(commands=["start"])
def start(message):
    if is_spamming(message.from_user.id):
        return
    clear_user_state(message.from_user.id)
    register_user(message.chat.id)
    log_request(message.from_user, "/start")
    bot.send_message(
        message.chat.id,
        "Привет! Выбери расписание или кинь идею в предложку:",
        reply_markup=build_main_keyboard()
    )

@bot.message_handler(commands=["menu"])
def admin_menu(message):
    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "⛔ Меню доступно только админу.")
        return
    clear_user_state(ADMIN_ID)
    bot.send_message(message.chat.id, "🛠 Админ-меню:", reply_markup=build_admin_keyboard())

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

    recent_text = html.escape("\n".join(recent_lines)) if recent_lines else "Пока пусто"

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

# Отмена (и для юзеров в предложке, и для админа)
@bot.message_handler(func=lambda m: m.text == "❌ Отмена")
def cancel_action(message):
    uid = message.from_user.id
    clear_user_state(uid)
    bot.send_message(message.chat.id, "Отменил.", reply_markup=build_main_keyboard())

# Кнопки админ-меню
@bot.message_handler(func=lambda m: m.from_user.id == ADMIN_ID and m.text in {
    "🖼 Обновить уроки",
    "🔔 Обновить звонки",
    "📸 Фото всем",
    "✉️ Текст всем",
    "📄 Лог",
})
def handle_admin_buttons(message):
    global admin_state
    t = message.text

    if t == "📄 Лог":
        if not os.path.exists(STATS_LOG_FILE):
            bot.send_message(message.chat.id, "Лог пока пуст.", reply_markup=build_admin_keyboard())
            return
        with open(STATS_LOG_FILE, "r", encoding="utf-8") as f:
            lines = [ln.strip() for ln in f.readlines()[-30:]]
        raw = "\n".join(lines) if lines else "Пусто"
        bot.send_message(message.chat.id, raw[-3900:], reply_markup=build_admin_keyboard())
        return

    with state_lock:
        if t == "🖼 Обновить уроки":
            admin_state = "set_lessons"
            prompt = "Кидай новое фото расписания уроков."
        elif t == "🔔 Обновить звонки":
            admin_state = "set_bells"
            prompt = "Кидай новое фото расписания звонков."
        elif t == "📸 Фото всем":
            admin_state = "broadcast_photo"
            prompt = "Кидай фотку (можно с подписью), разошлю всем."
        else:
            admin_state = "broadcast_text"
            prompt = "Напиши текст объявления, разошлю всем."

    bot.send_message(message.chat.id, prompt, reply_markup=build_cancel_keyboard())

# Вход в предложку
@bot.message_handler(func=lambda m: m.text == "💡 Предложка")
def start_suggestion(message):
    if is_spamming(message.from_user.id):
        return
    register_user(message.chat.id)
    with state_lock:
        waiting_suggestion.add(message.from_user.id)
    bot.send_message(
        message.chat.id,
        "Кидай идею по боту или каналу — текстом или фоткой (с подписью). Передумал — жми «❌ Отмена».",
        reply_markup=build_cancel_keyboard()
    )

# Приём фото в режиме предложки (выше общего handle_photo)
@bot.message_handler(
    content_types=["photo"],
    func=lambda m: m.from_user.id in waiting_suggestion and m.from_user.id != ADMIN_ID,
)
def handle_suggestion_photo(message):
    user = message.from_user
    now = time.time()
    if now - last_suggestion_time.get(user.id, 0) < SUGGEST_COOLDOWN:
        left = int(SUGGEST_COOLDOWN - (now - last_suggestion_time[user.id]))
        bot.send_message(message.chat.id, f"Погоди чутка, ещё ~{left} сек.")
        return

    file_id = message.photo[-1].file_id
    caption = (message.caption or "").strip()
    header = f"💡 <b>Предложка</b> от {html.escape(format_user_label(user))}"
    safe_cap = html.escape(caption) if caption else "—"
    stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

    try:
        bot.send_photo(TWINK_ID, file_id, caption=f"{header}\nПодпись: {safe_cap}", parse_mode="HTML")
        last_suggestion_time[user.id] = now
        clear_user_state(user.id)
        log_suggestion(f"[{stamp}] {format_user_label(user)} PHOTO: {caption}")
        bot.send_message(message.chat.id, "Улетело в предложку!", reply_markup=build_main_keyboard())
    except Exception:
        bot.send_message(message.chat.id, "Не удалось отправить, попробуй позже.", reply_markup=build_main_keyboard())

# Админские фото по состояниям и общий handle_photo
@bot.message_handler(content_types=["photo"])
def handle_photo(message):
    global cached_lessons_id, cached_bells_id, admin_state
    register_user(message.chat.id)

    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "⛔ У вас нет прав для обновления расписания.")
        return

    photo_id = message.photo[-1].file_id
    caption = message.caption or ""
    caption_lower = caption.lower().strip()

    with state_lock:
        current_state = admin_state
        admin_state = None

    if current_state == "broadcast_photo" or caption_lower.startswith("/broadcast") or caption_lower.startswith("/рассылка"):
        if current_state == "broadcast_photo":
            custom_caption = caption.strip() or None
        else:
            parts = caption.split(maxsplit=1)
            custom_caption = parts[1] if len(parts) > 1 else None

        users = list(known_users)
        if not users:
            bot.reply_to(message, "Список получателей пока пуст.", reply_markup=build_admin_keyboard())
            return

        bot.reply_to(message, f"🚀 Начинаю рассылку на {len(users)} чел...")
        sent = failed = 0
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
            f"✅ Рассылка завершена.\nДоставлено: {sent}\nОшибок/заблокировали: {failed}",
            reply_markup=build_admin_keyboard()
        )
        return

    if current_state == "set_bells" or (current_state is None and ("звонок" in caption_lower or "звонки" in caption_lower)):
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
        f"📣 Уведомление отправлено.\nДоставлено: {sent}\nОшибок: {failed}",
        reply_markup=build_admin_keyboard()
    )

# Текстовые состояния админа и предложки
@bot.message_handler(func=lambda m: m.from_user.id == ADMIN_ID and admin_state == "broadcast_text")
def handle_admin_broadcast_text(message):
    global admin_state
    with state_lock:
        admin_state = None

    text = (message.text or "").strip()
    if not text:
        bot.send_message(message.chat.id, "Пустой текст не шлю.", reply_markup=build_admin_keyboard())
        return

    sent, failed = notify_users(text)
    with stats_lock:
        stats_data["broadcasts_sent"] += 1

    bot.send_message(
        message.chat.id,
        f"✅ Рассылка завершена.\nДоставлено: {sent}\nОшибок: {failed}",
        reply_markup=build_admin_keyboard()
    )

@bot.message_handler(func=lambda m: m.from_user.id in waiting_suggestion and m.from_user.id != ADMIN_ID)
def handle_suggestion_text(message):
    user = message.from_user
    now = time.time()
    if now - last_suggestion_time.get(user.id, 0) < SUGGEST_COOLDOWN:
        left = int(SUGGEST_COOLDOWN - (now - last_suggestion_time[user.id]))
        bot.send_message(message.chat.id, f"Погоди чутка, ещё ~{left} сек.")
        return

    text = (message.text or "").strip()
    if not text:
        bot.send_message(message.chat.id, "Пустое сообщение не пройдёт.")
        return

    header = f"💡 <b>Предложка</b> от {html.escape(format_user_label(user))}"
    stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

    try:
        bot.send_message(TWINK_ID, f"{header}\n\n{html.escape(text)}", parse_mode="HTML")
        last_suggestion_time[user.id] = now
        clear_user_state(user.id)
        log_suggestion(f"[{stamp}] {format_user_label(user)} TEXT: {text}")
        bot.send_message(message.chat.id, "Улетело в предложку!", reply_markup=build_main_keyboard())
    except Exception:
        bot.send_message(message.chat.id, "Не удалось отправить, попробуй позже.", reply_markup=build_main_keyboard())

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
