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
from keep_alive import keep_alive

# Load environment variables
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "@Il27ll")

# Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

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

# --- Handlers ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    
    if await is_flooding(user_id): return

    # Check if user exists, if not create
    db_user = await db.get_user(user_id)
    if not db_user:
        # Check for referral
        referrer_id = None
        if context.args:
            try:
                ref_code = context.args[0]
                referrer = await db.get_user_by_ref_code(ref_code)
                if referrer:
                    referrer_id = referrer['user_id']
            except: pass
        
        await db.add_user(user_id, user.username or user.first_name, referrer_id)
        db_user = await db.get_user(user_id)

    if user_id == ADMIN_ID:
        await update.message.reply_text(
            f"👑 أهلاً بك يا إمبراطور الثعبان {user.first_name}!\n\nنظام التسويق التسلسلي مفعل وجاهز للعمل.",
            reply_markup=get_admin_keyboard()
        )
    else:
        await update.message.reply_text(
            f"🐍 أهلاً بك في إمبراطورية الثعبان!\n\nرتبتك الحالية: {db_user['rank']}\nرصيدك: {db_user['balance']}$\n\nاستخدم القائمة أدناه للبدء.",
            reply_markup=get_employee_keyboard()
        )

# --- Main Execution ---
async def main():
    # Start Keep-Alive server
    keep_alive()
    
    # Build Application
    app = ApplicationBuilder().token(TOKEN).build()
    
    # Add Handlers
    app.add_handler(CommandHandler("start", start))
    app.add_error_handler(error_handler)
    
    # Force delete webhook to fix "AI Domain" issue
    print("Deleting old webhooks...")
    await app.bot.delete_webhook(drop_pending_updates=True)
    
    # Start Polling
    print("Bot is starting...")
    await app.run_polling()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except Exception as e:
        logger.error(f"Fatal error: {e}")
