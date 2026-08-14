import telebot
from telebot import types

# 1. Вставьте токен вашего бота от @BotFather
TOKEN = '8710880919:AAGGmU2TWtvgNT7DRb_g-NnTzArXdHriPac'

# 2. Вставьте ваш Telegram ID (число без кавычек, из @userinfobot)
ADMIN_ID = 1500025483

bot = telebot.TeleBot(TOKEN)

# Хранилище ID фотографий в Telegram
schedule_photo_id = None
bells_photo_id = None

# Режим загрузки для админа ('lessons' или 'bells')
admin_upload_mode = None

# --- Команда /start ---
@bot.message_handler(commands=['start'])
def start(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn_schedule = types.KeyboardButton("📅 Расписание уроков")
    btn_bells = types.KeyboardButton("🔔 Расписание звонков")
    markup.add(btn_schedule, btn_bells)
    
    bot.send_message(
        message.chat.id, 
        "Привет! Выберите, какое расписание вы хотите посмотреть:", 
        reply_markup=markup
    )

# --- Нажатие кнопок ---
@bot.message_handler(func=lambda message: message.text in ["📅 Расписание уроков", "🔔 Расписание звонков"])
def handle_buttons(message):
    global admin_upload_mode
    
    if message.text == "📅 Расписание уроков":
        if schedule_photo_id:
            bot.send_photo(message.chat.id, photo=schedule_photo_id, caption="📅 Актуальное расписание уроков")
        else:
            bot.send_message(message.chat.id, "Расписание уроков ещё не загружено.")
            
        # Подсказка для админа
        if message.from_user.id == ADMIN_ID:
            admin_upload_mode = 'lessons'
            bot.send_message(message.chat.id, "💡 *Админ-режим:* Пришлите фото, чтобы обновить расписание *уроков*.", parse_mode="Markdown")

    elif message.text == "🔔 Расписание звонков":
        if bells_photo_id:
            bot.send_photo(message.chat.id, photo=bells_photo_id, caption="🔔 Расписание звонков")
        else:
            bot.send_message(message.chat.id, "Расписание звонков ещё не загружено.")
            
        # Подсказка для админа
        if message.from_user.id == ADMIN_ID:
            admin_upload_mode = 'bells'
            bot.send_message(message.chat.id, "💡 *Админ-режим:* Пришлите фото, чтобы обновить расписание *звонков*.", parse_mode="Markdown")

# --- Приём фото от администратора ---
@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    global schedule_photo_id, bells_photo_id, admin_upload_mode
    
    if message.from_user.id == ADMIN_ID:
        photo_id = message.photo[-1].file_id
        
        if admin_upload_mode == 'bells':
            bells_photo_id = photo_id
            bot.reply_to(message, "✅ Обновлено расписание *звонков*!", parse_mode="Markdown")
        else:
            schedule_photo_id = photo_id
            bot.reply_to(message, "✅ Обновлено расписание *уроков*!", parse_mode="Markdown")
    else:
        bot.reply_to(message, "У вас нет прав для обновления расписания.")

bot.polling(none_stop=True)
