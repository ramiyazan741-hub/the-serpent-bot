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
    user_id = str(user_id)
    if int(user_id) == ADMIN_ID: return True
    u = db.get_user(user_id)
    if u and u['role'] in ["إمبراطور", "إمبراطورة", "شريك"]: return True
    return False

# --- Handlers ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.effective_user.id
        username = update.effective_user.username
        if await is_flooding(user_id): return
        
        user_data = db.get_user(user_id)
        
        # Special Greeting for Emperor (Admin)
        if user_id == ADMIN_ID:
            db.add_user(user_id, "الإمبراطور", role="إمبراطور", username=username)
            welcome_msg = (
                "🐍 **خضوعاً وإجلالاً لمقام الإمبراطور العالي..**\n\n"
                "أهلاً بك يا أخي في عرش القيادة، إمبراطوريتك تحت أمرك وتحت حمايتك. 🛡️👑\n\n"
                "لقد تم تحصين النظام بالكامل وتفعيل كافة الصلاحيات المطلقة لك."
            )
            await update.message.reply_text(welcome_msg, reply_markup=get_admin_keyboard(), parse_mode='Markdown')
            return

        if user_data:
            # Update username if changed
            db.add_user(user_id, user_data['name'], role=user_data['role'], username=username)
            
            if user_data['role'] == "إمبراطورة":
                welcome_msg = (
                    "👸 **خضوعاً وإجلالاً لمقام الإمبراطورة العالي..**\n\n"
                    "أهلاً بكِ في عرش القيادة، إمبراطوريتكِ تحت أمركِ وتحت حمايتكِ. 🐍🛡️\n\n"
                    "لديكِ الآن صلاحيات الإدارة الكاملة بصفتكِ صاحبة السمو الإمبراطوري."
                )
                await update.message.reply_text(welcome_msg, reply_markup=get_admin_keyboard(), parse_mode='Markdown')
            elif user_data['role'] == "شريك":
                await update.message.reply_text(f"🐍 **أهلاً بك يا شريك الإمبراطورية**\n\nلديك الآن صلاحيات الإدارة الكاملة.", reply_markup=get_admin_keyboard(), parse_mode='Markdown')
            else:
                await update.message.reply_text(
                    f"🐍 **أهلاً بك في عائلة The Serpent**\n\nأنت الآن جزء من إمبراطورية المبيعات الأقوى. نحن هنا لننجح معاً كعائلة واحدة.\n\nرتبتك الحالية: `{user_data['role']}`\nللتواصل مع الإدارة: {ADMIN_USERNAME}", 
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

        # Admin/Partner Logic
        if is_admin_or_partner(user_id):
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
                if not users: return await update.message.reply_text("❌ لا يوجد موظفين مسجلين حالياً.")
                await update.message.reply_text("👥 **قائمة الموظفين والعائلة:**\n\nاختر الموظف لإدارته:", parse_mode='Markdown')
                # Sort users to put Empress at top
                sorted_users = sorted(users.items(), key=lambda x: (x[1]['role'] != "إمبراطورة", x[1]['role'] != "شريك", x[1]['name']))
                for uid, u in sorted_users[:30]:
                    role_icon = "👸" if u['role'] == "إمبراطورة" else "🤝" if u['role'] == "شريك" else "👤"
                    uname = f"@{u['username']}" if u.get('username') else "بدون يوزر"
                    email_info = f"\n📧 إيميل العمل: `{u.get('email_data', 'غير مسجل')}`"
                    msg = f"{role_icon} {u['name']} ({uname}){email_info}\n🎖️ {u['role']} | 💰 {u.get('balance', 0)} ج.م\n🆔 `{uid}`"
                    kb = [[InlineKeyboardButton(f"⚙️ إدارة {u['name']}", callback_data=f"manage_user_{uid}")]]
                    await update.message.reply_text(msg, reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown')
                return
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
            elif text == "📧 إيميل الاسترداد":
                current_email = db.data["settings"].get("recovery_email", "لم يتم التحديد")
                USER_STATES[user_id] = {'state': 'waiting_for_recovery_email'}
                await update.message.reply_text(f"📧 **إيميل الاسترداد الحالي:** `{current_email}`\n\nأرسل الإيميل الجديد الذي تريد أن يضعه الموظفون كإيميل استرداد:", parse_mode='Markdown')
            elif text == "🐍 فريقي الشخصي":
                link = f"https://t.me/{(await context.bot.get_me()).username}?start={user_data['invite_code']}"
                team_hierarchy = db.get_user_hierarchy(user_id)
                team_str = ""
                def format_team(team_members, indent=0):
                    nonlocal team_str
                    for member in team_members:
                        team_str += "  " * indent + f"- {member['name']} ({member['role']})\n"
                        if member['team']:
                            format_team(member['team'], indent + 1)
                
                if team_hierarchy and team_hierarchy['team']:
                    team_str += "**أعضاء فريقي:**\n"
                    format_team(team_hierarchy['team'])
                else:
                    team_str = "لا يوجد أعضاء في فريقك حالياً."

                await update.message.reply_text(
                    f"🐍 **فريق الإمبراطور:**\n\n" +
                    f"👥 عدد الأعضاء المباشرين: `{len(user_data.get('team', []))}`\n" +
                    f"🔑 كود الدعوة: `{user_data['invite_code']}`\n\n" +
                    f"🔗 رابط الدعوة المباشر:\n{link}\n\n" +
                    team_str,
                    parse_mode='Markdown'
                )
            elif text == "💾 نسخة احتياطية":
                backup = db.get_backup_data()
                bio = io.BytesIO(backup.encode())
                bio.name = f"backup_{datetime.now().strftime('%Y-%m-%d')}.json"
                await update.message.reply_document(document=bio, caption="💾 نسخة احتياطية لقاعدة البيانات.")

        # Employee Logic
        if user_data and user_data['role'] == "موظف":
            if text == "🛒 طلب تفعيل":
                services = db.data["services"]
                if not services: return await update.message.reply_text("❌ لا توجد خدمات متاحة حالياً.")
                kb = [[InlineKeyboardButton(f"{s['name']} - {s['price']} ج.م", callback_data=f"order_service_{s_id}")] for s_id, s in services.items()]
                await update.message.reply_text("🛒 اختر الخدمة:", reply_markup=InlineKeyboardMarkup(kb))
            elif text == "💰 رصيدي":
                await update.message.reply_text(f"💰 رصيدك: `{user_data.get('balance', 0)}` ج.م", parse_mode='Markdown')
            elif text == "👥 فريقي":
                link = f"https://t.me/{(await context.bot.get_me()).username}?start={user_data['invite_code']}"
                team_hierarchy = db.get_user_hierarchy(user_id)
                team_str = ""
                def format_team(team_members, indent=0):
                    nonlocal team_str
                    for member in team_members:
                        team_str += "  " * indent + f"- {member['name']} ({member['role']})\n"
                        if member['team']:
                            format_team(member['team'], indent + 1)
                
                if team_hierarchy and team_hierarchy['team']:
                    team_str += "**أعضاء فريقي:**\n"
                    format_team(team_hierarchy['team'])
                else:
                    team_str = "لا يوجد أعضاء في فريقك حالياً."

                await update.message.reply_text(
                    f"👥 **فريقك:**\n\n" +
                    f"👥 عدد الأعضاء المباشرين: `{len(user_data.get('team', []))}`\n" +
                    f"🔑 كود الدعوة: `{user_data['invite_code']}`\n\n" +
                    f"🔗 رابطك: {link}\n\n" +
                    team_str,
                    parse_mode='Markdown'
                )
            elif text == "📈 المتصدرين":
                lb = db.get_leaderboard()
                txt = "📈 **المتصدرين:**\n"
                for i, u in enumerate(lb, 1): txt += f"{i}. {u['name']} - `{u['balance']}`\n"
                await update.message.reply_text(txt, parse_mode='Markdown')
            elif text == "📋 المهام والتحديات":
                tasks = [t for t in db.data["tasks"] if t["status"] == "active"]
                if not tasks: return await update.message.reply_text("❌ لا توجد مهام حالياً.")
                for t in tasks:
                    kb = [[InlineKeyboardButton("✅ تم الإنجاز", callback_data=f"complete_task_{t['task_id']}")] ]
                    await update.message.reply_text(f"🎯 **{t['title']}**\n📝 {t['description']}\n💰 المكافأة: `{t['reward']}` ج.م", reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown')
            elif text == "📞 تواصل مع الإدارة":
                await update.message.reply_text(f"📞 للتواصل مع الإدارة:\n{ADMIN_USERNAME}")

        # State Handling
        if state_data:
            if state_data['state'] == 'waiting_for_name':
                db.add_user(user_id, text, parent_id=state_data.get('parent_id'), username=update.effective_user.username)
                await update.message.reply_text(f"✅ تم تسجيلك بنجاح يا {text}!\nأهلاً بك في عائلة الإمبراطورية. 🐍", reply_markup=get_employee_keyboard())
                del USER_STATES[user_id]
            elif state_data['state'] == 'waiting_for_service_name':
                USER_STATES[user_id].update({'name': text, 'state': 'waiting_for_service_price'})
                await update.message.reply_text("💰 أرسل سعر الخدمة:")
            elif state_data['state'] == 'waiting_for_service_price':
                try:
                    USER_STATES[user_id].update({'price': float(text), 'state': 'waiting_for_service_comm'})
                    await update.message.reply_text("💸 أرسل عمولة الموظف كنسبة مئوية (مثلاً 50 لـ 50%):")
                except: await update.message.reply_text("❌ أرسل رقماً.")
            elif state_data["state"] == "waiting_for_service_comm":
                try:
                    commission_rates = {"موظف": float(text)}
                    USER_STATES[user_id].update({"commission_rates": commission_rates, "state": "waiting_for_leader_comm"})
                    await update.message.reply_text("💸 أرسل عمولة القائد كنسبة مئوية (مثلاً 10 لـ 10%): (أرسل 0 إذا لا يوجد)")
                except: await update.message.reply_text("❌ أرسل رقماً.")
            elif state_data["state"] == "waiting_for_leader_comm":
                try:
                    commission_rates = USER_STATES[user_id]["commission_rates"]
                    commission_rates["قائد"] = float(text)
                    USER_STATES[user_id].update({"commission_rates": commission_rates, "state": "waiting_for_supervisor_comm"})
                    await update.message.reply_text("💸 أرسل عمولة المشرف كنسبة مئوية (مثلاً 5 لـ 5%): (أرسل 0 إذا لا يوجد)")
                except: await update.message.reply_text("❌ أرسل رقماً.")
            elif state_data["state"] == "waiting_for_supervisor_comm":
                try:
                    commission_rates = USER_STATES[user_id]["commission_rates"]
                    commission_rates["مشرف"] = float(text)
                    USER_STATES[user_id].update({"commission_rates": commission_rates, "state": "waiting_for_partner_comm"})
                    await update.message.reply_text("💸 أرسل عمولة الشريك كنسبة مئوية (مثلاً 2 لـ 2%): (أرسل 0 إذا لا يوجد)")
                except: await update.message.reply_text("❌ أرسل رقماً.")
            elif state_data["state"] == "waiting_for_partner_comm":
                try:
                    commission_rates = USER_STATES[user_id]["commission_rates"]
                    commission_rates["شريك"] = float(text)
                    USER_STATES[user_id].update({"commission_rates": commission_rates, "state": "waiting_for_empress_comm"})
                    await update.message.reply_text("💸 أرسل عمولة الإمبراطورة كنسبة مئوية (مثلاً 1 لـ 1%): (أرسل 0 إذا لا يوجد)")
                except: await update.message.reply_text("❌ أرسل رقماً.")
            elif state_data["state"] == "waiting_for_empress_comm":
                try:
                    commission_rates = USER_STATES[user_id]["commission_rates"]
                    commission_rates["إمبراطورة"] = float(text)
                    db.add_service(state_data["name"], state_data["price"], commission_rates)
                    await update.message.reply_text(f"✅ تم إضافة {state_data['name']} بنجاح مع كافة العمولات.")
                    del USER_STATES[user_id]
                except: await update.message.reply_text("❌ أرسل رقماً.")
            elif state_data['state'] == 'waiting_for_task_title':
                USER_STATES[user_id].update({'title': text, 'state': 'waiting_for_task_desc'})
                await update.message.reply_text("🎯 وصف المهمة:")
            elif state_data['state'] == 'waiting_for_task_desc':
                USER_STATES[user_id].update({'desc': text, 'state': 'waiting_for_task_reward'})
                await update.message.reply_text("💰 أرسل قيمة المكافأة:")
            elif state_data['state'] == 'waiting_for_task_reward':
                try:
                    db.add_task(state_data['title'], state_data['desc'], float(text))
                    await update.message.reply_text(f"✅ تم إضافة المهمة: {state_data['title']}")
                    del USER_STATES[user_id]
                except: await update.message.reply_text("❌ أرسل رقماً.")
            elif state_data['state'] == 'waiting_for_broadcast':
                users = db.data["users"]
                count = 0
                for uid in users:
                    try:
                        await context.bot.send_message(chat_id=int(uid), text=f"📢 **رسالة من الإدارة:**\n\n{text}", parse_mode='Markdown')
                        count += 1
                    except: pass
                await update.message.reply_text(f"✅ تم إرسال الرسالة لـ {count} شخص.")
                del USER_STATES[user_id]
            elif state_data['state'] == 'waiting_for_recovery_email':
                db.update_recovery_email(text)
                await update.message.reply_text(f"✅ تم تحديث إيميل الاسترداد لـ: `{text}`", parse_mode='Markdown')
                del USER_STATES[user_id]
            elif state_data['state'].startswith('waiting_for_customer_data_'):
                sid = state_data['state'].replace('waiting_for_customer_data_', '')
                oid = db.create_order(user_id, sid, text)
                await update.message.reply_text(f"✅ تم إرسال طلبك بنجاح رقم #{oid}.\nانتظر التفعيل من الإدارة.")
                # Notify Admin
                await context.bot.send_message(chat_id=ADMIN_ID, text=f"📦 **طلب جديد #{oid}**\n👤 الموظف: {user_data['name']}\n📝 البيانات: `{text}`", parse_mode='Markdown')
                del USER_STATES[user_id]

    except Exception as e: logger.error(f"Error in handle_message: {e}")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        query = update.callback_query
        await query.answer()
        user_id = query.from_user.id
        data = query.data

        if data.startswith('order_service_'):
            sid = data.replace('order_service_', '')
            USER_STATES[user_id] = {'state': f'waiting_for_customer_data_{sid}'}
            await query.message.reply_text("📝 أرسل بيانات العميل (الاسم، الإيميل، إلخ):")

        elif data.startswith('approve_'):
            if not is_admin_or_partner(user_id): return
            oid = data.replace('approve_', '')
            USER_STATES[user_id] = {'state': f'waiting_for_activation_code_{oid}'}
            await query.message.reply_text(f"🔑 أرسل كود التفعيل للطلب #{oid}:")

        elif data.startswith('manage_user_'):
            if not is_admin_or_partner(user_id): return
            uid = data.replace('manage_user_', '')
            u = db.get_user(uid)
            if u:
                kb = [
                    [InlineKeyboardButton("🎖️ ترقية لقائد", callback_data=f"promote_{uid}_قائد")],
                    [InlineKeyboardButton("👮 ترقية لمشرف", callback_data=f"promote_{uid}_مشرف")],
                    [InlineKeyboardButton("🤝 ترقية لشريك", callback_data=f"promote_{uid}_شريك")],
                    [InlineKeyboardButton("👸 ترقية لإمبراطورة", callback_data=f"promote_{uid}_إمبراطورة")],
                    [InlineKeyboardButton("🗑️ حذف الموظف نهائياً", callback_data=f"delete_user_{uid}")]
                ]
                await query.message.reply_text(f"⚙️ **إدارة الموظف: {u['name']}**\nالرتبة الحالية: `{u['role']}`", reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown')
            else: await query.message.reply_text("❌ لم يتم العثور على الموظف.")

        elif data.startswith('delete_service_'):
            sid = data.replace('delete_service_', '')
            if db.delete_service(sid): await query.edit_message_text("✅ تم حذف الخدمة نهائياً.")
            else: await query.edit_message_text("❌ فشل الحذف.")

        elif data.startswith('promote_'):
            if not is_admin_or_partner(user_id): return
            parts = data.split('_')
            uid, role = parts[1], parts[2]
            if db.update_user_role(uid, role):
                await query.edit_message_text(f"✅ تم ترقية الموظف لرتبة: {role}")
                try: await context.bot.send_message(chat_id=int(uid), text=f"🎊 **مبروك! تم ترقيتك لرتبة: {role}**")
                except: pass
            else: await query.edit_message_text("❌ فشل الترقية.")

        elif data.startswith('delete_user_'):
            if not is_admin_or_partner(user_id): return
            uid = data.replace('delete_user_', '')
            if db.delete_user(uid): await query.edit_message_text("✅ تم حذف الموظف نهائياً.")
            else: await query.edit_message_text("❌ فشل الحذف.")

    except Exception as e: logger.error(f"Error in button_handler: {e}")

# Keep-alive function to prevent Render from sleeping
async def keep_alive():
    while True:
        await asyncio.sleep(600) # Ping every 10 minutes
        logger.info("Keep-alive ping...")

async def main():
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_error_handler(error_handler)
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("The Serpent Bot is running with Royal Greetings...")
    
    # Start the keep-alive task within the running loop
    async with application:
        await application.initialize()
        await application.start()
        
        # Create the keep-alive task
        asyncio.create_task(keep_alive())
        
        await application.updater.start_polling()
        
        # Keep the application running
        while True:
            await asyncio.sleep(1)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
    except Exception as e:
        logger.error(f"Fatal error: {e}")
