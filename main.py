import os
import logging
import asyncio
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from database import Database
from keep_alive import keep_alive

# إعداد السجلات
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# جلب التوكن والآيدي من البيئة أو القيم الافتراضية
TOKEN = os.getenv("BOT_TOKEN", "8604650675:AAGO7vX1GGeZkEXOyyqigZ1XzAAWTXE04XQ")
ADMIN_ID = int(os.getenv("ADMIN_ID", "5172195739"))

db = Database()

def get_admin_keyboard():
    keyboard = [
        [KeyboardButton("👑 لوحة التحكم"), KeyboardButton("📊 الإحصائيات")],
        [KeyboardButton("➕ إضافة خدمة"), KeyboardButton("👥 إدارة الموظفين")],
        [KeyboardButton("🐍 فريقي الشخصي"), KeyboardButton("💾 نسخة احتياطية")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_employee_keyboard():
    keyboard = [
        [KeyboardButton("🛒 طلب تفعيل"), KeyboardButton("💰 رصيدي")],
        [KeyboardButton("👥 فريقي"), KeyboardButton("📈 المتصدرين")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = db.get_user(user.id)
    
    if not db_user:
        db.add_user(user.id, user.full_name, user.username)
        db_user = db.get_user(user.id)

    welcome_text = f"🐍 **أهلاً بك في إمبراطورية الثعبان** 🐍\n\n"
    welcome_text += f"👤 الاسم: {db_user['name']}\n"
    welcome_text += f"🎖 الرتبة: {db_user['role']}\n"
    welcome_text += f"💰 الرصيد: {db_user['balance']}$\n"
    welcome_text += f"🔗 نظام التسويق: تسلسلي (مفعل) ✅\n\n"
    welcome_text += "استخدم القائمة أدناه للبدء."

    if user.id == ADMIN_ID or db_user['role'] == "إمبراطور":
        await update.message.reply_text(welcome_text, reply_markup=get_admin_keyboard(), parse_mode='Markdown')
    else:
        await update.message.reply_text(welcome_text, reply_markup=get_employee_keyboard(), parse_mode='Markdown')

async def run_bot():
    # بناء التطبيق
    application = ApplicationBuilder().token(TOKEN).build()
    
    # حذف الـ Webhook القديم لضمان العمل بنظام Polling
    await application.bot.delete_webhook(drop_pending_updates=True)
    logger.info("Old webhooks deleted. Starting polling...")

    # إضافة المعالجات
    application.add_handler(CommandHandler("start", start))
    
    # تشغيل البوت
    async with application:
        await application.initialize()
        await application.start()
        await application.updater.start_polling()
        # إبقاء البوت يعمل
        while True:
            await asyncio.sleep(3600)

if __name__ == '__main__':
    # تشغيل سيرفر الـ Keep-Alive في الخلفية
    logger.info("Starting Keep-Alive server...")
    keep_alive()
    
    # تشغيل البوت
    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        pass
    except Exception as e:
        logger.error(f"Fatal error: {e}")
