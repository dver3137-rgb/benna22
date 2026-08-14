import os
import telebot
from telebot import types

TOKEN = '8710880919:AAGGmU2TWtvgNT7DRb_g-NnTzArXdHriPac'  # Замени на свой токен от BotFather
bot = telebot.TeleBot(TOKEN)

# Папка для сохранения фото
photos = {"lessons": None, "bells": None}

@bot.message_handler(commands=['start'])
def start(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton("📅 Расписание уроков")
    btn2 = types.KeyboardButton("🔔 Расписание звонков")
    markup.add(btn1, btn2)
    bot.send_message(message.chat.id, "Привет! Выбери, что хочешь посмотреть или обновить:", reply_markup=markup)

@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    file_info = bot.get_file(message.photo[-1].file_id)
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
            bot.send_message(message.chat.id, "Расписание уроков еще не загружено. Отправь фото с подписью!")
    elif message.text == "🔔 Расписание звонков":
        if photos["bells"]:
            bot.send_photo(message.chat.id, photos["bells"], caption="🔔 Актуальное расписание звонков")
        else:
            bot.send_message(message.chat.id, "Расписание звонков еще не загружено. Отправь фото!")
    else:
        bot.send_message(message.chat.id, "Нажми на одну из кнопок снизу 👇")

# Фикс для Render, чтобы он не искал веб-порт
port = int(os.environ.get('PORT', 5000))
bot.infinity_polling()
