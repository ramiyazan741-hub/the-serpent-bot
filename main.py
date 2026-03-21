import os
import logging
import random
import string
import asyncio
import io
import traceback
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from database import db

# Configuration
TOKEN = os.getenv("BOT_TOKEN", "8604650675:AAGO7vX1GGeZkEXOyyqigZ1XzAAWTXE04XQ")
ADMIN_ID = int(os.getenv("ADMIN_ID", "5172195739"))
ADMIN_USERNAME = "@Il27ll"

# Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# State Management
USER_STATES = {}
LAST_INTERACTION = {}

# --- Security: Anti-Flood ---
async def is_flooding(user_id):
    now = datetime.now().timestamp()
    last = LAST_INTERACTION.get(user_id, 0)
    if now - last < 0.5:
        return True
    LAST_INTERACTION[user_id] = now
    return False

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

    db_user = db.get_user(user_id)
    
    # Auto-register Admin
    if user_id == ADMIN_ID:
        if not db_user:
            db.add_user(user_id, user.full_name, role="إمبراطور", username=user.username)
            db_user = db.get_user(user_id)
        
        welcome_msg = (
            "🐍 **خضوعاً وإجلالاً لمقام الإمبراطور العالي..**\n\n"
            "أهلاً بك يا أخي في عرش القيادة، إمبراطوريتك تحت أمرك وتحت حمايتك. 🛡️👑\n\n"
            "نظام التسويق التسلسلي مفعل وجاهز للعمل."
        )
        await update.message.reply_text(welcome_msg, reply_markup=get_admin_keyboard(), parse_mode='Markdown')
        return

    if db_user:
        role = db_user['role']
        if role == "إمبراطورة":
            await update.message.reply_text("👸 أهلاً بكِ يا إمبراطورة!", reply_markup=get_admin_keyboard(), parse_mode='Markdown')
        elif role == "شريك":
            await update.message.reply_text("🤝 أهلاً بك يا شريك الإمبراطورية!", reply_markup=get_admin_keyboard(), parse_mode='Markdown')
        else:
            await update.message.reply_text(
                f"🐍 أهلاً بك في إمبراطورية الثعبان!\n\nرتبتك: `{role}`\nرصيدك: `{db_user['balance']}$`",
                reply_markup=get_employee_keyboard(),
                parse_mode='Markdown'
            )
    else:
        # Registration logic
        if context.args:
            parent_id = db.get_user_by_invite_code(context.args[0])
            if parent_id:
                USER_STATES[user_id] = {'state': 'waiting_for_name', 'parent_id': parent_id}
                await update.message.reply_text("🐍 مرحباً بك! أرسل اسمك الثلاثي للانضمام:")
                return
        await update.message.reply_text(f"🐍 يجب الحصول على دعوة للانضمام.\nللاستفسار: {ADMIN_USERNAME}")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text
    if await is_flooding(user_id): return
    
    # Basic routing based on text (Simplified for now to ensure it works)
    if text == "/start":
        await start(update, context)
    elif text == "💰 رصيدي":
        u = db.get_user(user_id)
        if u: await update.message.reply_text(f"💰 رصيدك الحالي: `{u['balance']}$`", parse_mode='Markdown')

async def run_bot():
    app = ApplicationBuilder().token(TOKEN).build()
    
    # Delete Webhook
    await app.bot.delete_webhook(drop_pending_updates=True)
    
    # Handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    logger.info("Bot is starting...")
    await app.run_polling()

if __name__ == '__main__':
    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        pass
    except Exception as e:
        logger.error(f"Fatal error: {e}")
