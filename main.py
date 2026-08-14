import os
import time
import telebot
from telebot import types
from flask import Flask
import threading

# Настройки
TOKEN = '8710880919:AAGchx-nyUdUnKosqWZByLAeWoM4tuKQW5M'
ADMIN_ID = 1500025483               # Твой ID уже вставлен

bot = telebot.TeleBot(TOKEN)

# Веб-сервер для Render
app = Flask(__name__)
@app.route('/')
def home():
    return "Bot is alive!"

# Память бота и антиспама
photos = {"lessons": None, "bells": None}
user_last_message_time = {}  # Запоминаем время последнего запроса

# Функция проверки на спам (ограничение: 1 сообщение в 3 секунды)
def is_spamming(user_id):
    current_time = time.time()
    last_time = user_last_message_time.get(user_id, 0)
    if current_time - last_time < 3:  # Время задержки в секундах
        return True
    user_last_message_time[user_id] = current_time
    return False

@bot.message_handler(commands=['start'])
def start(message):
    if is_spamming(message.from_user.id):
        return
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton("📅 Расписание уроков")
    btn2 = types.KeyboardButton("🔔 Расписание звонков")
    markup.add(btn1, btn2)
    bot.send_message(message.chat.id, "Привет! Выбери расписание:", reply_markup=markup)

@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    # Проверка на админа
    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "⛔ У вас нет прав для обновления расписания.")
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
    if is_spamming(message.from_user.id):
        return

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

def run_bot():
    bot.infinity_polling()

if __name__ == "__main__":
    threading.Thread(target=run_bot).start()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 10000)))
