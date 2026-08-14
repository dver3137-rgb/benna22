import os
import telebot
from telebot import types
from flask import Flask
import threading

# Токен
TOKEN = '8710880919:AAGchx-nyUdUnKosqWZByLAeWoM4tuKQW5M' # НЕ ЗАБУДЬ ВСТАВИТЬ СВОЙ
bot = telebot.TeleBot(TOKEN)

# Веб-сервер для Render
app = Flask(__name__)
@app.route('/')
def home():
    return "Bot is alive!"

# Память бота
photos = {"lessons": None, "bells": None}

@bot.message_handler(commands=['start'])
def start(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton("📅 Расписание уроков")
    btn2 = types.KeyboardButton("🔔 Расписание звонков")
    markup.add(btn1, btn2)
    bot.send_message(message.chat.id, "Привет! Бот запущен и готов к работе.", reply_markup=markup)

@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    caption = message.caption or ""
    if "звонок" in caption.lower() or "звонки" in caption.lower():
        photos["bells"] = message.photo[-1].file_id
        bot.reply_to(message, "✅ Фото расписания звонков обновлено!")
    else:
        photos["lessons"] = message.photo[-1].file_id
        bot.reply_to(message, "✅ Фото расписания уроков обновлено!")

@bot.message_handler(func=lambda message: True)
def handle_text(message):
    if message.text == "📅 Расписание уроков":
        if photos["lessons"]:
            bot.send_photo(message.chat.id, photos["lessons"], caption="📅 Актуальное расписание уроков")
        else:
            bot.send_message(message.chat.id, "Загрузи фото расписания уроков!")
    elif message.text == "🔔 Расписание звонков":
        if photos["bells"]:
            bot.send_photo(message.chat.id, photos["bells"], caption="🔔 Актуальное расписание звонков")
        else:
            bot.send_message(message.chat.id, "Загрузи фото расписания звонков (подпиши 'звонки')!")

# Запуск бота и сервера
def run_bot():
    bot.infinity_polling()

if __name__ == "__main__":
    # Запускаем бота в отдельном потоке
    threading.Thread(target=run_bot).start()
    # Запускаем веб-сервер
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 10000)))
