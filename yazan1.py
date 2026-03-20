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

# Load environment variables
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
ADMIN_USERNAME = "@Il27ll"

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
        [KeyboardButton("💳 طرق الدفع"), KeyboardButton("🐍 فريقي الشخصي")],
        [KeyboardButton("💾 نسخة احتياطية")]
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
    try:
        user_id = update.effective_user.id
        username = update.effective_user.username
        if await is_flooding(user_id): return
        
        user_data = db.get_user(user_id)
        if user_id == ADMIN_ID:
            db.add_user(user_id, "الإمبراطور", role="إمبراطور", username=username)
            await update.message.reply_text(
                "🐍 **أهلاً بك يا إمبراطور The Serpent**\n\nلقد تم تحصين النظام بالكامل وتفعيل كافة الصلاحيات المطلقة لك.", 
                reply_markup=get_admin_keyboard(), 
                parse_mode='Markdown'
            )
        elif user_data:
            # Update username if changed
            db.add_user(user_id, user_data['name'], role=user_data['role'], username=username)
            await update.message.reply_text(
                f"🐍 **أهلاً بك في عائلة The Serpent**\n\nأنت الآن جزء من إمبراطورية المبيعات الأقوى في مصر. نحن هنا لننجح معاً كعائلة واحدة.\n\nرتبتك الحالية: `{user_data['role']}`\nللتواصل مع الإدارة: {ADMIN_USERNAME}", 
                reply_markup=get_employee_keyboard(), 
                parse_mode='Markdown'
            )
        else:
            args = context.args
            if args:
                parent_id = db.get_user_by_invite_code(args[0])
                if parent_id:
                    USER_STATES[user_id] = {'state': 'waiting_for_name', 'parent_id': parent_id}
                    await update.message.reply_text("🐍 **مرحباً بك في عائلة الإمبراطورية!**\n\nأرسل اسمك الثلاثي لبدء رحلتك معنا:")
                    return
            await update.message.reply_text(f"🐍 **بوت إمبراطورية The Serpent**\n\nيجب الحصول على دعوة للانضمام لعائلتنا.\nللاستفسار: {ADMIN_USERNAME}")
    except Exception as e: logger.error(f"Error in start: {e}")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        if await is_flooding(user_id): return
        
        text = update.message.text
        user_data = db.get_user(user_id)
        state_data = USER_STATES.get(user_id)

        # Admin Logic
        if user_id == ADMIN_ID:
            if text == "👑 لوحة التحكم":
                s = db.get_stats()
                lb = db.get_leaderboard()
                top_emp = lb[0]['name'] if lb else "لا يوجد"
                dashboard_text = (
                    f"🌟 **مركز عمليات الإمبراطورية** 🐍\n\n"
                    f"⏳ **طلبات تنتظر التفعيل:** `{s['pending_orders_count']}`\n"
                    f"💰 **مبيعات اليوم:** `{s['today_sales']}` ج.م\n"
                    f"👥 **موظفين جدد اليوم:** `{s['today_users']}`\n"
                    f"🏆 **أفضل موظف حالياً:** `{top_emp}`\n\n"
                    f"📢 **حالة النظام:** يعمل بكفاءة 100% ✅"
                )
                kb = [[InlineKeyboardButton("📜 عرض الطلبات المعلقة فوراً", callback_data='view_pending_fast')]] if s['pending_orders_count'] > 0 else None
                await update.message.reply_text(dashboard_text, reply_markup=InlineKeyboardMarkup(kb) if kb else None, parse_mode='Markdown')
                return
            elif text == "📊 الإحصائيات":
                s = db.get_stats()
                await update.message.reply_text(f"📊 **إحصائيات حية:**\n\n👥 موظفين: `{s['total_users']}`\n📦 طلبات: `{s['total_orders']}`\n✅ مفعل: `{s['approved_orders']}`\n💰 مبيعات: `{s['total_sales']}` ج.م", parse_mode='Markdown')
            elif text == "➕ إضافة خدمة":
                USER_STATES[user_id] = {'state': 'waiting_for_service_name'}
                await update.message.reply_text("➕ أرسل اسم الخدمة الجديدة:")
            elif text == "➖ حذف خدمة":
                services = db.data["services"]
                if not services: return await update.message.reply_text("❌ لا توجد خدمات لحذفها.")
                kb = [[InlineKeyboardButton(f"❌ حذف {s['name']}", callback_data=f"delete_service_{s_id}")] for s_id, s in services.items()]
                await update.message.reply_text("🗑️ اختر الخدمة المراد حذفها نهائياً:", reply_markup=InlineKeyboardMarkup(kb))
            elif text == "👥 إدارة الموظفين":
                users = db.data["users"]
                user_list = "👥 **قائمة الموظفين والعائلة:**\n\n"
                for uid, u in list(users.items())[:30]:
                    uname = f"@{u['username']}" if u.get('username') else "بدون يوزر"
                    user_list += f"👤 {u['name']} ({uname})\n🎖️ {u['role']} | 💰 {u.get('balance', 0)} ج.م\n🆔 `{uid}`\n"
                    user_list += f"🗑️ /delete_user_{uid}\n---\n"
                await update.message.reply_text(user_list, parse_mode='Markdown')
            elif text == "📢 إذاعة رسالة":
                USER_STATES[user_id] = {'state': 'waiting_for_broadcast'}
                await update.message.reply_text("📢 أرسل الرسالة التي تريد إذاعتها لكل أفراد العائلة:")
            elif text == "📜 الطلبات المعلقة":
                orders = [o for o in db.data["orders"] if o["status"] == "pending"]
                if not orders: await update.message.reply_text("✅ لا يوجد طلبات.")
                for o in orders:
                    emp = db.get_user(o['user_id'])
                    emp_name = emp['name'] if emp else "غير معروف"
                    emp_user = f"@{emp['username']}" if emp and emp.get('username') else "بدون يوزر"
                    kb = [[InlineKeyboardButton(f"✅ تفعيل #{o['order_id']}", callback_data=f"approve_{o['order_id']}")]]
                    await update.message.reply_text(f"📦 **طلب جديد #{o['order_id']}**\n👤 الموظف: {emp_name} ({emp_user})\n📝 بيانات العميل: `{o['customer_data']}`", reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown')
            elif text == "🎯 إضافة مهمة":
                USER_STATES[user_id] = {'state': 'waiting_for_task_title'}
                await update.message.reply_text("🎯 عنوان المهمة:")
            elif text == "💳 طرق الدفع":
                methods = db.data["settings"].get("payment_methods", [])
                pay_text = "💳 **طرق الدفع:**\n"
                for m in methods: pay_text += f"🔹 {m['name']}: `{m['details']}`\n"
                kb = [[InlineKeyboardButton("➕ إضافة", callback_data='add_payment_start')]]
                await update.message.reply_text(pay_text, reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown')
            elif text == "🐍 فريقي الشخصي":
                link = f"https://t.me/{(await context.bot.get_me()).username}?start={user_data['invite_code']}"
                await update.message.reply_text(f"🐍 **فريق الإمبراطور:**\n\n👥 عدد الأعضاء: `{len(user_data.get('team', []))}`\n🔑 كود الدعوة: `{user_data['invite_code']}`\n\n🔗 رابط الدعوة المباشر:\n{link}", parse_mode='Markdown')
            elif text == "💾 نسخة احتياطية":
                backup = db.get_backup_data()
                bio = io.BytesIO(backup.encode())
                bio.name = f"backup_{datetime.now().strftime('%Y-%m-%d')}.json"
                await update.message.reply_document(document=bio, caption="💾 نسخة احتياطية لقاعدة البيانات.")
            elif text.startswith("/delete_user_"):
                uid = text.replace("/delete_user_", "")
                if db.delete_user(uid): await update.message.reply_text(f"✅ تم حذف الموظف `{uid}` نهائياً.")
                else: await update.message.reply_text("❌ لم يتم العثور على الموظف.")

        # Employee Logic
        if user_data and user_id != ADMIN_ID:
            if text == "🛒 طلب تفعيل":
                services = db.data["services"]
                if not services: return await update.message.reply_text("❌ لا يوجد خدمات.")
                kb = [[InlineKeyboardButton(f"{s['name']} - {s['price']} ج.م", callback_data=f"order_service_{s_id}")] for s_id, s in services.items()]
                await update.message.reply_text("🛒 اختر الخدمة:", reply_markup=InlineKeyboardMarkup(kb))
            elif text == "💰 رصيدي":
                await update.message.reply_text(f"💰 رصيدك: `{user_data.get('balance', 0)}` ج.م", parse_mode='Markdown')
            elif text == "👥 فريقي":
                link = f"https://t.me/{(await context.bot.get_me()).username}?start={user_data['invite_code']}"
                await update.message.reply_text(f"👥 فريقك: `{len(user_data.get('team', []))}` عضو\n🔗 رابطك: {link}", parse_mode='Markdown')
            elif text == "📈 المتصدرين":
                lb = db.get_leaderboard()
                txt = "📈 **المتصدرين:**\n"
                for i, u in enumerate(lb, 1): txt += f"{i}. {u['name']} - `{u['balance']}`\n"
                await update.message.reply_text(txt, parse_mode='Markdown')
            elif text == "📋 المهام والتحديات":
                tasks = [t for t in db.data["tasks"] if str(user_id) not in t.get("completed_by", [])]
                if not tasks: return await update.message.reply_text("✅ لا يوجد مهام.")
                for t in tasks:
                    kb = [[InlineKeyboardButton("✅ إنجاز", callback_data=f"complete_task_{t['task_id']}")]]
                    await update.message.reply_text(f"🎯 **{t['title']}**\n💰 `{t['reward']}` ج.م", reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown')
            elif text == "📞 تواصل مع الإدارة":
                await update.message.reply_text(f"📞 للتواصل المباشر مع الإمبراطور:\n\n{ADMIN_USERNAME}\n\nنحن هنا لدعمك دائماً.")

        # State Handling
        if state_data:
            if state_data['state'] == 'waiting_for_name':
                db.add_user(user_id, text, role="موظف", parent_id=state_data['parent_id'], username=update.effective_user.username)
                await update.message.reply_text(f"✅ تم تسجيلك بنجاح يا {text}! أهلاً بك في العائلة.", reply_markup=get_employee_keyboard())
                del USER_STATES[user_id]
            elif state_data['state'] == 'waiting_for_broadcast':
                users = db.data["users"]
                count = 0
                for uid in users:
                    try:
                        await context.bot.send_message(chat_id=int(uid), text=f"📢 **رسالة من الإدارة:**\n\n{text}", parse_mode='Markdown')
                        count += 1
                    except: pass
                await update.message.reply_text(f"✅ تم إرسال الرسالة لـ {count} فرد من العائلة.")
                del USER_STATES[user_id]
            elif state_data['state'] == 'waiting_for_order_data':
                order_id = db.create_order(user_id, state_data['service_id'], text)
                if order_id:
                    emp_user = f"@{update.effective_user.username}" if update.effective_user.username else "بدون يوزر"
                    await context.bot.send_message(chat_id=ADMIN_ID, text=f"📦 **طلب جديد #{order_id}**\n👤 الموظف: {user_data['name']} ({emp_user})\n📝 بيانات العميل: `{text}`", parse_mode='Markdown')
                    await update.message.reply_text(f"✅ تم الإرسال برقم #{order_id}.")
                else: await update.message.reply_text("❌ حدث خطأ.")
                del USER_STATES[user_id]
            elif state_data['state'] == 'waiting_for_service_name':
                USER_STATES[user_id].update({'name': text, 'state': 'waiting_for_service_price'})
                await update.message.reply_text("💰 السعر:")
            elif state_data['state'] == 'waiting_for_service_price':
                try:
                    USER_STATES[user_id].update({'price': float(text), 'state': 'waiting_for_service_comm'})
                    await update.message.reply_text("💸 عمولة الموظف:")
                except: await update.message.reply_text("❌ أرسل رقماً.")
            elif state_data['state'] == 'waiting_for_service_comm':
                try:
                    db.add_service(state_data['name'], state_data['price'], {"موظف": float(text), "قائد": float(text) * 0.2})
                    await update.message.reply_text(f"✅ تم إضافة {state_data['name']}.")
                    del USER_STATES[user_id]
                except: await update.message.reply_text("❌ أرسل رقماً.")
            elif state_data['state'] == 'waiting_for_task_title':
                USER_STATES[user_id].update({'title': text, 'state': 'waiting_for_task_desc'})
                await update.message.reply_text("📝 الوصف:")
            elif state_data['state'] == 'waiting_for_task_desc':
                USER_STATES[user_id].update({'desc': text, 'state': 'waiting_for_task_reward'})
                await update.message.reply_text("💰 المكافأة:")
            elif state_data['state'] == 'waiting_for_task_reward':
                try:
                    db.add_task(state_data['title'], state_data['desc'], float(text))
                    await update.message.reply_text(f"✅ تم إضافة المهمة.")
                    del USER_STATES[user_id]
                except: await update.message.reply_text("❌ أرسل رقماً.")
            elif state_data['state'] == 'waiting_for_payment_name':
                USER_STATES[user_id].update({'p_name': text, 'state': 'waiting_for_payment_details'})
                await update.message.reply_text("💳 التفاصيل:")
            elif state_data['state'] == 'waiting_for_payment_details':
                db.add_payment_method(state_data['p_name'], text)
                await update.message.reply_text(f"✅ تم إضافة وسيلة الدفع.")
                del USER_STATES[user_id]
    except Exception as e: logger.error(f"Error in handle_message: {e}")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        query = update.callback_query
        await query.answer()
        user_id = query.from_user.id
        data = query.data
        user_data = db.get_user(user_id)

        if data == 'view_pending_fast':
            orders = [o for o in db.data["orders"] if o["status"] == "pending"]
            for o in orders:
                emp = db.get_user(o['user_id'])
                emp_name = emp['name'] if emp else "غير معروف"
                emp_user = f"@{emp['username']}" if emp and emp.get('username') else "بدون يوزر"
                kb = [[InlineKeyboardButton(f"✅ تفعيل #{o['order_id']}", callback_data=f"approve_{o['order_id']}")]]
                await query.message.reply_text(f"📦 **طلب جديد #{o['order_id']}**\n👤 الموظف: {emp_name} ({emp_user})\n📝 بيانات العميل: `{o['customer_data']}`", reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown')

        elif data.startswith('delete_service_'):
            sid = data.replace('delete_service_', '')
            if db.delete_service(sid): await query.edit_message_text("✅ تم حذف الخدمة نهائياً.")
            else: await query.edit_message_text("❌ فشل الحذف.")

        elif data.startswith('approve_'):
            order_id = data.split('_')[1]
            code = generate_code()
            if db.update_order(order_id, "approved", code):
                order = next(o for o in db.data["orders"] if o["order_id"] == order_id)
                service = db.data["services"].get(order['service_id'])
                emp_comm = service['commission_rates'].get('موظف', 0)
                db.add_balance(order['user_id'], emp_comm)
                if db.check_auto_promotion(order['user_id']):
                    await context.bot.send_message(chat_id=int(order['user_id']), text="🎊 **مبروك! تم ترقيتك لرتبة قائد.**", parse_mode='Markdown')
                emp_data = db.get_user(order['user_id'])
                if emp_data.get('parent_id'):
                    leader_comm = service['commission_rates'].get('قائد', 0)
                    db.add_balance(emp_data['parent_id'], leader_comm)
                    await context.bot.send_message(chat_id=int(emp_data['parent_id']), text=f"💰 عمولة قائد: `{leader_comm}` ج.م", parse_mode='Markdown')
                await query.edit_message_text(f"✅ تم التفعيل\n🔑 الكود: `{code}`", parse_mode='Markdown')
                await context.bot.send_message(chat_id=int(order['user_id']), text=f"🎉 **تم التفعيل!**\n🔑 الكود: `{code}`\n💰 رصيدك زاد: `{emp_comm}` ج.م", parse_mode='Markdown')

        elif data == 'add_payment_start':
            USER_STATES[user_id] = {'state': 'waiting_for_payment_name'}
            await query.message.reply_text("💳 اسم الوسيلة:")

        elif data.startswith('complete_task_'):
            task_id = data.split('_')[2]
            await query.message.reply_text("⏳ تم إرسال طلب المراجعة.")
            await context.bot.send_message(chat_id=ADMIN_ID, text=f"🎯 الموظف **{user_data['name']}** أنجز المهمة #{task_id}.", 
                                           reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ موافقة", callback_data=f"confirm_task_{task_id}_{user_id}")]]), parse_mode='Markdown')

        elif data.startswith('confirm_task_'):
            _, _, t_id, u_id = data.split('_')
            if db.complete_task(t_id, u_id):
                await query.edit_message_text("✅ تم صرف المكافأة.")
                await context.bot.send_message(chat_id=int(u_id), text=f"🎉 تم صرف مكافأة المهمة!")

        elif data.startswith('order_service_'):
            USER_STATES[user_id] = {'state': 'waiting_for_order_data', 'service_id': data.split('_')[2]}
            await query.message.reply_text("📝 أرسل بيانات العميل:")
    except Exception as e: logger.error(f"Error in button_handler: {e}")

# --- Main ---
if __name__ == '__main__':
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_error_handler(error_handler)
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("The Serpent Bot is running with Employee Usernames...")
    application.run_polling()
