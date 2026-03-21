lyKeyboardMarkup(keyboard, resize_keyboard=True)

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
                    if user_id != ADMIN_ID:
                            import os
import logging
import random
import string
import asyncio
import io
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
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_web_server)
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

# --- Global Error Handler ---
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error(msg="Exception while handling an update:", exc_info=context.error)
    try:
        error_msg = f"⚠️ **خطأ في النظام!**\n\n`{str(context.error)}`"
        await context.bot.send_message(chat_id=ADMIN_ID, text=error_msg, parse_mode='Markdown')
    except: pass

# --- Keyboards ---
def get_admin_keyboard():
    keyboard = [
        [KeyboardButton("👑 لوحة التحكم"), KeyboardButton("📊 الإحصائيات")],
        [KeyboardButton("➕ إضافة خدمة"), KeyboardButton("➖ حذف خدمة")],
        [KeyboardButton("👥 إدارة الموظفين"), KeyboardButton("📢 إذاعة رسالة")],
        [KeyboardButton("📜 الطلبات المعلقة"), KeyboardButton("🎯 إضافة مهمة")],
        [KeyboardButton("💳 طرق الدفع"), KeyboardButton("📧 إيميل الاسترداد")],
        [KeyboardButton("🐍 فريقي الشخصي"), KeyboardButton("💾 نسخة احتياطية")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_employee_keyboard():
    keyboard = [
        [KeyboardButton("🛒 طلب تفعيل"), KeyboardButton("💰 رصيدي")],
        [KeyboardButton("👥 فريقي"), KeyboardButton("📈 المتصدرين")],
        [KeyboardButton("📋 المهام والتحديات"), KeyboardButton("📞 تواصل مع الإدارة")]
    ]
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
        if user_id != ADMIN_ID:
            await context.bot.send_message(chat_id=ADMIN_ID, text=f"🆕 موظف جديد انضم: @{username} ({user_id})")

    if user_id == ADMIN_ID:
        await update.message.reply_text("👑 أهلاً بك يا إمبراطور في عرشك.", reply_markup=get_admin_keyboard())
    else:
        await update.message.reply_text("🐍 أهلاً بك في إمبراطورية الثعبان. ابدأ العمل الآن!", reply_markup=get_employee_keyboard())

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return
    user_id = update.effective_user.id
    text = update.message.text

    if await is_flooding(user_id): return

    # Admin Logic
    if user_id == ADMIN_ID:
        if text == "👑 لوحة التحكم":
            await update.message.reply_text("🛠️ اختر من القائمة لإدارة الإمبراطورية.")
        elif text == "💾 نسخة احتياطية":
            backup_file = db.create_backup()
            await update.message.reply_document(document=open(backup_file, 'rb'), caption="✅ نسخة احتياطية كاملة.")
        # Add more admin handlers here...

    # Employee Logic
    if text == "💰 رصيدي":
        user = db.get_user(user_id)
        await update.message.reply_text(f"💰 رصيدك الحالي: {user.get('balance', 0)}$\n📈 رتبتك: {user.get('level', 'موظف')}")
    elif text == "🛒 طلب تفعيل":
        services = db.get_services()
        if not services:
            await update.message.reply_text("❌ لا توجد خدمات متاحة حالياً.")
            return
        keyboard = [[InlineKeyboardButton(s['name'], callback_query_data=f"srv_{s['id']}")] for s in services]
        await update.message.reply_text("🎯 اختر الخدمة التي تريد تفعيلها:", reply_markup=InlineKeyboardMarkup(keyboard))

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data.startswith("srv_"):
        service_id = data.split("_")[1]
        # Handle service selection...
        await query.edit_message_text(f"✅ تم اختيار الخدمة. يرجى إرسال البيانات المطلوبة.")

async def main():
    # Start Web Server
    keep_alive()
    
    # Start Telegram Bot
    application = ApplicationBuilder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_error_handler(error_handler)
    
    logger.info("Bot started successfully...")
    await application.run_polling()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        traceback.print_exc()
