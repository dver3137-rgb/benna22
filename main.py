import os
import time
import telebot
from telebot import types

TOKEN = '8710880919:AAGGmU2TWtvgNT7DRb_g-NnTzArXdHriPac'
ADMIN_ID = 1500025483  

bot = telebot.TeleBot(TOKEN)

photos = {"lessons": None, "bells": None}

# Словарь для отслеживания времени последнего сообщения пользователей
user_last_message = {}

def is_spamming(user_id):
    """Проверяет, спамит ли пользователь (задержка 3 секунды)."""
    current_time = time.time()
    last_time = user_last_message.get(user_id, 0)
    
    if current_time - last_time < 3:  # 3 секунды между нажатиями
        return True
    
    user_last_message[user_id] = current_time
    return False

@bot.message_handler(commands=['start'])
def start(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton("📅 Расписание уроков")
    btn2 = types.KeyboardButton("🔔 Расписание звонков")
    markup.add(btn1, btn2)
    bot.send_message(message.chat.id, "Привет! Выбери, что хочешь посмотреть:", reply_markup=markup)

@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "⛔ У тебя нет прав для обновления расписания!")
        return

    caption = message.caption or ""
    if "звонок" in caption.lower() or "звонки" in caption.lower():
        photos["bells"] = message.photo[-1].file_id
        bot.reply_to(message, "✅ Фото расписания звонков обновлено!")
    else:
        photos["lessons"] = message.photo[-1].file_id
        bot.reply_to(message, "✅ Фото расписания уроков обновлено!")

@bot.message_handler(func=lambda message: True)
def handle_text(message):
    # Проверка на спам
    if is_spamming(message.from_user.id):
        return  # Просто игнорируем частые нажатия, не загружая сервер!

    if message.text == "📅 Расписание уроков":
        if photos["lessons"]:
            bot.send_photo(message.chat.id, photos["lessons"], caption="📅 Актуальное расписание уроков")
        else:
            bot.send_message(message.chat.id, "Расписание уроков еще не загружено.")
    elif message.text == "🔔 Расписание звонков":
        if photos["bells"]:
            bot.send_photo(message.chat.id, photos["bells"], caption="🔔 Актуальное расписание звонков")
        else:
            bot.send_message(message.chat.id, "Расписание звонков еще не загружено.")
    else:
        bot.send_message(message.chat.id, "Нажми на одну из кнопок снизу 👇")

port = int(os.environ.get('PORT', 5000))
bot.infinity_polling()
