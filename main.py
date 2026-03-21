import os
import logging
import random
import string
import asyncio
import io
import json
import traceback
from datetime import datetime
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from database import db
from flask import Flask
from threading import Thread

# Load environment variables
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
ADMIN_USERNAME = "@Il27ll"

# Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Flask Web Server for Render ---
app = Flask('')
@app.route('/')
def home():
    return "The Serpent Empire Bot is Running! 🐍👑"

def run_web_server():
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_web_server)
    t.daemon = True
    t.start()

# State & Security Management
USER_STATES = {}
LAST_INTERACTION = {} # Anti-flood: {user_id: timestamp}

def generate_code(length=8):
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))

# --- Security: Anti-Flood ---
async def is_flooding(user_id):
    now = datetime.now().timestamp()
    last = LAST_INTERACTION.get(user_id, 0)
    if now - last < 0.5: # Max 2 messages per second
        return True
    LAST_INTERACTION[user_id] = now
    return False

# --- Helper: Keyboards ---
def get_main_keyboard(user_id):
    user = db.get_user(user_id)
    keyboard = [
        [KeyboardButton("👤 ملفي الشخصي"), KeyboardButton("💰 سحب الأرباح")],
        [KeyboardButton("📊 إحصائياتي"), KeyboardButton("🏆 المتصدرين")],
        [KeyboardButton("📢 القوانين"), KeyboardButton("🆘 الدعم الفني")]
    ]
    
    if user_id == ADMIN_ID:
        keyboard.append([KeyboardButton("⚙️ لوحة الإدارة")])
    elif user and user.get('level') in ['شريك', 'إمبراطور', 'إمبراطورة']:
        keyboard.append([KeyboardButton("👑 لوحة الشركاء")])
        
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

# --- Helper: Check Admin/Partner ---
def is_admin_or_partner(user_id):
    user = db.get_user(user_id)
    return user_id == ADMIN_ID or (user and user.get('level') in ['شريك', 'إمبراطور', 'إمبراطورة'])

# --- Command Handlers ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username or "Unknown"
    
    if not db.get_user(user_id):
        db.add_user(user_id, username)
        
    welcome_text = (
        "🐍👑 **أهلاً بك في إمبراطورية الثعبان** 👑🐍\n\n"
        "أنت الآن جزء من أقوى نظام لإدارة الموظفين والعمولات.\n"
        "استخدم القائمة أدناه للبدء في رحلتك."
    )
    
    await update.message.reply_text(welcome_text, reply_markup=get_main_keyboard(user_id), parse_mode='Markdown')

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return
    user_id = update.effective_user.id
    text = update.message.text

    if await is_flooding(user_id): return

    if text == "👤 ملفي الشخصي":
        user = db.get_user(user_id)
        profile = (
            f"👤 **الملف الشخصي**\n\n"
            f"🆔 المعرف: `{user_id}`\n"
            f"🎖 الرتبة: {user.get('level', 'موظف')}\n"
            f"💰 الرصيد: {user.get('balance', 0)} نقطة\n"
            f"📈 إجمالي الطلبات: {user.get('total_orders', 0)}"
        )
        await update.message.reply_text(profile, parse_mode='Markdown')
    
    elif text == "⚙️ لوحة الإدارة" and user_id == ADMIN_ID:
        keyboard = [
            [InlineKeyboardButton("➕ إضافة موظف", callback_data="admin_add_user")],
            [InlineKeyboardButton("📊 تقرير شامل", callback_data="admin_report")],
            [InlineKeyboardButton("💾 نسخة احتياطية", callback_data="admin_backup")]
        ]
        await update.message.reply_text("⚙️ **لوحة التحكم الإدارية**", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    data = query.data

    await query.answer()

    if data == "admin_backup" and user_id == ADMIN_ID:
        backup_data = db.export_data()
        bio = io.BytesIO(backup_data.encode())
        bio.name = f"backup_{datetime.now().strftime('%Y-%m-%d')}.json"
        await context.bot.send_document(chat_id=user_id, document=bio, caption="✅ نسخة احتياطية كاملة للنظام.")

# --- Main Execution ---
def main():
    if not TOKEN:
        print("Error: BOT_TOKEN not found!")
        return

    # Start Flask keep-alive
    keep_alive()

    # Start Telegram Bot
    # Use application.run_polling() directly for modern python-telegram-bot
    application = ApplicationBuilder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    application.add_handler(CallbackQueryHandler(button_handler))
    
    print("The Serpent Empire is Online... 🐍👑")
    application.run_polling(close_loop=False)

if __name__ == '__main__':
    main()
