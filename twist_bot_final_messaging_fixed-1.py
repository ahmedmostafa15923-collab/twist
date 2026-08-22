import subprocess
import sys
import time
import os
import asyncio
from pathlib import Path


import requests
import random
import string
import json
import uuid
from colorama import init, Fore, Style

init(autoreset=True)

def generate_api_token(n: int = 32) -> str:
    return ''.join(random.choice(string.hexdigits.lower()) for _ in range(n))

def generate_session_id() -> str:
    return str(uuid.uuid4())

def get_base_headers() -> dict:
    return {
        "user-agent":      "Twist-Mobile/9999 (Android; 12; SM-A217F; music; ar-AE)",
        "app_version":     "9999",
        "appversion":      "9999",
        "channel":         "mobileapp",
        "content-type":    "application/json",
        "platform":        "android",
        "accept":          "application/json",
        "accept-language": "ar",
        "host":            "api.twistmena.com",
        "device_id":       "SP1A.210812.016",
        "tgdeviceid":      "26284330",
        "device_token":    "",
        "tg-token":        "",
        "tg-refresh-token": "",
        "access-token":    "",
        "sessionid":       generate_session_id(),
        "accept-encoding": "gzip",
        "connection":      "keep-alive"
    }

def get_balance(headers: dict) -> int:
    try:
        r = requests.get(
            'https://api.twistmena.com/music/user/loyalty/balance/details',
            headers=headers, timeout=10
        )
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, dict):
                return int(data.get('balance', 0))
            elif isinstance(data, list) and len(data) > 0:
                return int(data[0].get('balance', 0))
    except Exception:
        pass
    return 0

def get_achievements(headers: dict) -> dict:
    try:
        r = requests.get(
            'https://api.twistmena.com/music/user/loyalty/achievements/v2',
            headers=headers, timeout=10
        )
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return {}

def collect_all_actions(headers: dict) -> int:
    print(f"{Fore.BLUE}جاري جلب قائمة المهام...")
    data = get_achievements(headers)
    
    if not data:
        print(f"{Fore.RED}فشل في جلب المهام")
        return 0
    
    all_actions = []
    
    badges = data.get('badges', [])
    if isinstance(badges, list):
        for category in badges:
            if isinstance(category, dict):
                category_name = category.get('title', category.get('duration', ''))
                tasks = category.get('badges', [])
                if isinstance(tasks, list):
                    for task in tasks:
                        if isinstance(task, dict):
                            task_id = task.get('id')
                            rewarded = task.get('rewarded', True)
                            coins = task.get('coins', 0)
                            title = task.get('title', task_id)
                            
                            if task_id and not rewarded:
                                all_actions.append({
                                    'id': task_id,
                                    'coins': coins,
                                    'title': title,
                                    'category': category_name
                                })
    
    if not all_actions:
        print(f"{Fore.YELLOW}جميع المهام مكتملة!")
        return 0
    
    print(f"{Fore.CYAN}تم العثور على {len(all_actions)} مهمة غير مكتملة:\n")
    
    total_earned = 0
    completed = 0
    
    for i, action in enumerate(all_actions, 1):
        action_id = action['id']
        coins = action['coins']
        title = action['title']
        category = action['category']
        
        print(f"{Fore.WHITE}  [{i}/{len(all_actions)}] {title} ({category}) - {Fore.YELLOW}+{coins}", end=" ")
        
        try:
            res = requests.post(
                f"https://api.twistmena.com/music/loyalty/action/{action_id}",
                headers=headers,
                timeout=8
            )
            if res.status_code == 200:
                total_earned += coins
                completed += 1
                print(f"{Fore.GREEN}تم")
            elif res.status_code == 400:
                print(f"{Fore.YELLOW}تمت مسبقاً")
            else:
                print(f"{Fore.RED}فشل (HTTP {res.status_code})")
        except Exception as e:
            print(f"{Fore.RED}خطأ: {str(e)[:40]}")
        
        time.sleep(0.4)
    
    print(f"\n{Fore.GREEN}تم إنجاز {completed}/{len(all_actions)} مهمة بنجاح")
    print(f"{Fore.GREEN}إجمالي الكوينز المكتسبة: +{total_earned}")
    
    return total_earned

def get_profile_and_tokens(headers: dict, api_token: str) -> dict:
    tokens = {}
    try:
        r = requests.post(
            f"https://api.twistmena.com/music/register/getProfile?api_token={api_token}",
            headers=headers, timeout=10
        )
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, dict):
                tokens['tg-token'] = data.get('tgToken', data.get('tg_token', headers.get('tg-token', '')))
                tokens['tg-refresh-token'] = data.get('tgRefreshToken', data.get('tg_refresh_token', headers.get('tg-refresh-token', '')))
                tokens['tgdeviceid'] = data.get('tgDeviceId', data.get('tg_device_id', headers.get('tgdeviceid', '26284330')))
    except Exception:
        pass
    return tokens

def build_redeem_options(balance: int) -> list:
    options = [
        (100,  50,   "EAND_50_UNITS_ID_9"),
        (200,  100,  "EAND_100_UNITS_ID_10"),
        (300,  150,  "EAND_150_UNITS_ID_11"),
        (600,  300,  "EAND_300_UNITS_ID_12"),
        (1000, 500,  "EAND_500_UNITS_ID_13"),
        (2000, 1000, "EAND_1000_UNITS_ID_15"),
    ]
    return [(cost, units, code) for cost, units, code in options if balance >= cost]

def redeem_units(headers: dict, redeem_code: str, units: int) -> bool:
    try:
        res = requests.post(
            f"https://api.twistmena.com/music/loyalty/redeem/{redeem_code}",
            headers=headers, timeout=10
        )
        if res.status_code == 200:
            print(f"{Fore.GREEN}تم السحب بنجاح! (+{units} وحدة)")
            return True
        else:
            print(f"{Fore.RED}فشل السحب. HTTP: {res.status_code}")
            if res.text:
                print(f"{Fore.RED}   الرد: {res.text[:100]}")
            return False
    except Exception as e:
        print(f"{Fore.RED}خطأ: {e}")
        return False

def twist_main():
    os.system('cls' if os.name == 'nt' else 'clear')
    
    RED = Fore.RED
    CYAN = Fore.CYAN
    GREEN = Fore.GREEN
    YELLOW = Fore.YELLOW
    MAGENTA = Fore.MAGENTA
    BOLD = Style.BRIGHT
    RESET = Style.RESET_ALL

    print(RED + "=" * 55)
    print("           " + BOLD + "Twist Script By CODER" + RESET)
    print("         TG : @baba_coder")
    print(RED + "=" * 55 + RESET)
    print()
    
    while True:
        phone_raw = input(f"{YELLOW}Phone: {Style.RESET_ALL}").strip()
        if not phone_raw:
            continue
        if phone_raw.startswith("01"):
            phone = "2" + phone_raw
        elif phone_raw.startswith("+2"):
            phone = phone_raw[1:]
        else:
            phone = phone_raw.replace("+", "").replace(" ", "")
        break
    
    print(f"{Fore.BLUE}جاري إرسال رمز التحقق...")
    headers_otp = get_base_headers()
    try:
        res = requests.post("https://api.twistmena.com/music/Dlogin/sendCode",
                            headers=headers_otp, json={"dial": phone}, timeout=10)
        if res.status_code == 200:
            print(f"{GREEN}تم إرسال رمز التحقق!")
        else:
            print(f"{RED}فشل: {res.text[:100]}")
            return
    except Exception as e:
        print(f"{RED}خطأ: {e}")
        return
    
    code = input(f"{YELLOW}OTP Code: {Style.RESET_ALL}").strip()
    
    print(f"{Fore.BLUE}جاري التحقق...")
    try:
        verify_res = requests.post("https://api.twistmena.com/music/Dlogin/verify",
                                   headers=headers_otp,
                                   json={"dial": phone, "verifyCode": code,
                                         "socialServiceName": "", "socialServiceToken": ""},
                                   timeout=10)
        if verify_res.status_code != 200:
            print(f"{RED}رمز التحقق غير صحيح: {verify_res.text[:100]}")
            return
        
        data = verify_res.json()
        
        if isinstance(data, dict):
            token = data.get('token') or data.get('authorization')
        else:
            token = None
            
        auth_header = verify_res.headers.get('authorization', '')
        if not token and auth_header:
            token = auth_header.replace('Bearer ', '')
            
        if not token:
            print(f"{RED}لم يتم استلام رمز الدخول.")
            return
        
        clean_token = str(token).replace('Bearer ', '')
        headers = headers_otp.copy()
        headers['authorization'] = 'Bearer ' + clean_token
        
        if isinstance(data, dict):
            headers['access-token'] = data.get('accessToken', '')
            headers['tg-token'] = data.get('tgToken', data.get('tg_token', ''))
            headers['tg-refresh-token'] = data.get('tgRefreshToken', data.get('tg_refresh_token', ''))
            headers['tgdeviceid'] = data.get('tgDeviceId', data.get('tg_device_id', '26284330'))
        
        if isinstance(data, dict) and not headers.get('tg-token'):
            print(f"{Fore.BLUE}جاري جلب البيانات الإضافية...")
            api_token = data.get('apiToken', data.get('api_token', generate_api_token()))
            profile_tokens = get_profile_and_tokens(headers, api_token)
            if profile_tokens.get('tg-token'):
                headers['tg-token'] = profile_tokens['tg-token']
            if profile_tokens.get('tg-refresh-token'):
                headers['tg-refresh-token'] = profile_tokens['tg-refresh-token']
            if profile_tokens.get('tgdeviceid'):
                headers['tgdeviceid'] = profile_tokens['tgdeviceid']
    
    except Exception as e:
        print(f"{RED}خطأ في التحقق: {e}")
        return
    
    print(f"{GREEN}تم تسجيل الدخول بنجاح!\n")
    
    balance_before = get_balance(headers)
    print(f"{CYAN}الرصيد الحالي: {GREEN}{balance_before}\n")
    
    print(f"{MAGENTA}{'-' * 55}")
    print(f"{MAGENTA}  جاري تجميع جميع المهام...")
    print(f"{MAGENTA}{'-' * 55}")
    
    total_collected = 0
    for attempt in range(3):
        if attempt > 0:
            print(f"\n{MAGENTA}  المحاولة {attempt + 1}/3...\n")
        earned = collect_all_actions(headers)
        total_collected += earned
        if earned == 0:
            break
        time.sleep(1)
    
    balance_after = get_balance(headers)
    actual_earned = balance_after - balance_before
    
    print(f"\n{CYAN}{'=' * 55}")
    print(f"{CYAN}  ملخص التجميع:")
    print(f"{CYAN}  الرصيد السابق:   {Fore.WHITE}{balance_before}")
    print(f"{CYAN}  الكوينز المكتسبة: {GREEN}+{actual_earned}")
    print(f"{CYAN}  الرصيد الحالي:   {GREEN}{balance_after}")
    print(f"{CYAN}{'=' * 55}\n")
    
    if balance_after < 100:
        print(f"{YELLOW}الرصيد غير كافٍ للسحب (أقل من 100 كوينز).")
        return
    
    options = build_redeem_options(balance_after)
    if not options:
        print(f"{YELLOW}لا توجد باقات متاحة.")
        return
    
    print(f"{CYAN}اختر الباقة:")
    for i, (cost, units, _) in enumerate(options, 1):
        print(f"{Fore.WHITE}  {i}. {units} وحدة {YELLOW}({cost} كوينز)")
    
    while True:
        try:
            choice = int(input(f"\n{YELLOW}رقم الباقة (0 للخروج): {Style.RESET_ALL}"))
            if choice == 0:
                print(f"{CYAN}مع السلامة!")
                return
            if 1 <= choice <= len(options):
                cost, units, redeem_code = options[choice - 1]
                break
            else:
                print(f"{RED}اختيار غير صحيح.")
        except ValueError:
            print(f"{RED}أدخل رقماً صحيحاً.")
    
    print(f"\n{Fore.BLUE}جاري سحب {units} وحدة ({cost} كوينز)...")
    redeem_units(headers, redeem_code, units)
    
    print(f"\n{GREEN}تم بنجاح!")

# ================= TELEGRAM BOT WRAPPER =================
# Install:
#   pip install -U python-telegram-bot requests colorama
#
# Set your Telegram bot token:
#   Linux/macOS: export BOT_TOKEN="YOUR_BOT_TOKEN"
#   Windows PowerShell: $env:BOT_TOKEN="YOUR_BOT_TOKEN"
#
# Run:
#   python twist_bot.py

import os
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, ConversationHandler, filters

BOT_TOKEN = os.getenv("BOT_TOKEN", "8743921995:AAHLRMbqESmGJuDXJf0oRYVYOeLg_1PSinM").strip()
ADMIN_CHAT_ID = "5751029635"


def _mask_phone(phone):
    """Return the full phone number; kept as a compatibility helper for admin notifications."""
    if phone is None:
        return "غير مسجل"
    return str(phone)

# الاشتراك الإجباري
FORCE_CHANNEL = "-1004462835502"
FORCE_GROUP = "-1003703227674"
FORCE_CHANNEL_URL = "https://t.me/TEAM_MOSHAKIS"
FORCE_GROUP_URL = "https://t.me/TEAM_MOSHAKIS_CAHT"


PHONE, OTP, MENU = range(3)


async def notify_admin(update: Update, text: str):
    if not ADMIN_CHAT_ID:
        print("Admin notification skipped: ADMIN_CHAT_ID is empty")
        return
    try:
        user = update.effective_user
        if not user:
            return
        name = user.full_name or "غير معروف"
        username = f"@{user.username}" if user.username else "بدون username"
        phone = _load_users().get(str(user.id), {}).get("phone") or getattr(update, "_force_phone", None)
        msg = (
            "🔔 <b>عملية جديدة</b>\n\n"
            f"📱 رقم الهاتف: {_mask_phone(phone)}\n"
            f"👤 الاسم: {name}\n"
            f"🔗 اليوزر: {username}\n"
            f"🆔 Telegram ID: <code>{user.id}</code>\n\n"
            f"{text}"
        )
        await update.get_bot().send_message(
            chat_id=ADMIN_CHAT_ID, text=msg, parse_mode="HTML"
        )
    except Exception as e:
        print(f"Admin notification failed: {e}")


def _phone_normalize(phone_raw: str) -> str:
    phone_raw = phone_raw.strip()
    if phone_raw.startswith("01"):
        return "2" + phone_raw
    if phone_raw.startswith("+2"):
        return phone_raw[1:]
    return phone_raw.replace("+", "").replace(" ", "")


def _send_otp(phone: str):
    headers = get_base_headers()
    res = requests.post(
        "https://api.twistmena.com/music/Dlogin/sendCode",
        headers=headers,
        json={"dial": phone},
        timeout=10
    )
    return headers, res


def _verify(headers, phone: str, code: str):
    verify_res = requests.post(
        "https://api.twistmena.com/music/Dlogin/verify",
        headers=headers,
        json={
            "dial": phone,
            "verifyCode": code,
            "socialServiceName": "",
            "socialServiceToken": ""
        },
        timeout=10
    )

    if verify_res.status_code != 200:
        raise RuntimeError("رمز التحقق غير صحيح أو انتهت صلاحيته.")

    data = verify_res.json()
    token = data.get("token") or data.get("authorization") if isinstance(data, dict) else None
    auth_header = verify_res.headers.get("authorization", "")

    if not token and auth_header:
        token = auth_header.replace("Bearer ", "")

    if not token:
        raise RuntimeError("لم يتم استلام رمز الدخول من Twist.")

    clean_token = str(token).replace("Bearer ", "")
    headers = headers.copy()
    headers["authorization"] = "Bearer " + clean_token

    if isinstance(data, dict):
        headers["access-token"] = data.get("accessToken", "")
        headers["tg-token"] = data.get("tgToken", data.get("tg_token", ""))
        headers["tg-refresh-token"] = data.get(
            "tgRefreshToken", data.get("tg_refresh_token", "")
        )
        headers["tgdeviceid"] = data.get(
            "tgDeviceId", data.get("tg_device_id", "26284330")
        )

        if not headers.get("tg-token"):
            api_token = data.get(
                "apiToken", data.get("api_token", generate_api_token())
            )
            profile_tokens = get_profile_and_tokens(headers, api_token)

            if profile_tokens.get("tg-token"):
                headers["tg-token"] = profile_tokens["tg-token"]
            if profile_tokens.get("tg-refresh-token"):
                headers["tg-refresh-token"] = profile_tokens["tg-refresh-token"]
            if profile_tokens.get("tgdeviceid"):
                headers["tgdeviceid"] = profile_tokens["tgdeviceid"]

    return headers


def _collect(headers):
    total = 0
    for attempt in range(3):
        earned = collect_all_actions(headers)
        total += earned
        if earned == 0:
            break
        time.sleep(1)
    return total


def _redeem(headers, balance, index):
    options = build_redeem_options(balance)
    if not options or index < 0 or index >= len(options):
        return False, 0, 0

    cost, units, code = options[index]
    ok = redeem_units(headers, code, units)
    return ok, cost, units



async def _check_required_memberships(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Require membership in the configured channel and group."""
    user = update.effective_user
    if not user:
        return False

    missing = []

    for chat_id, label in ((FORCE_CHANNEL, "القناة"), (FORCE_GROUP, "الجروب")):
        if not chat_id:
            continue
        try:
            member = await context.bot.get_chat_member(chat_id=chat_id, user_id=user.id)
            if member.status in ("left", "kicked"):
                missing.append(label)
        except Exception as e:
            print(f"Membership check failed for {label}: {e}")
            missing.append(label)

    if not missing:
        return True

    keyboard = []
    if FORCE_CHANNEL_URL:
        keyboard.append([InlineKeyboardButton("📢 اشترك في القناة", url=FORCE_CHANNEL_URL)])
    if FORCE_GROUP_URL:
        keyboard.append([InlineKeyboardButton("👥 انضم للجروب", url=FORCE_GROUP_URL)])
    keyboard.append([InlineKeyboardButton("✅ تحقق من الاشتراك", callback_data="check_membership")])

    text = (
        "🔒 <b>الاشتراك إجباري</b>\n\n"
        "لاستخدام البوت، اشترك أولاً في القناة والجروب، "
        "ثم اضغط «تحقق من الاشتراك»."
    )

    markup = InlineKeyboardMarkup(keyboard)

    if update.callback_query:
        await update.callback_query.edit_message_text(
            text, reply_markup=markup, parse_mode="HTML"
        )
    elif update.message:
        await update.message.reply_text(
            text, reply_markup=markup, parse_mode="HTML"
        )
    return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    if not await _check_required_memberships(update, context):
        return ConversationHandler.END

    await update.message.reply_text(
        "👋 أهلاً بك!\n\n"
        "أرسل رقم هاتف Twist بصيغة 01xxxxxxxxx للبدء.\n"
        "⚠️ لا ترسل كود التحقق إلا داخل هذه المحادثة مع البوت."
    )
    return PHONE


async def phone_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = _phone_normalize(update.message.text)

    if not phone:
        await update.message.reply_text("❌ رقم الهاتف غير صالح. أرسله مرة أخرى.")
        return PHONE

    await update.message.reply_text("⏳ جاري إرسال رمز التحقق...")

    try:
        headers, res = await asyncio.to_thread(_send_otp, phone)

        if res.status_code != 200:
            await update.message.reply_text(
                f"❌ فشل إرسال رمز التحقق.\nHTTP: {res.status_code}"
            )
            return PHONE

        context.user_data["phone"] = phone
        context.user_data["headers_otp"] = headers

        await update.message.reply_text(
            "✅ تم إرسال رمز التحقق.\n\n"
            "أرسل الكود الذي وصلك من Twist."
        )
        return OTP

    except Exception as e:
        await update.message.reply_text(f"❌ حدث خطأ: {str(e)[:200]}")
        return PHONE


async def otp_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = update.message.text.strip()
    phone = context.user_data.get("phone")
    headers = context.user_data.get("headers_otp")

    if not phone or not headers:
        await update.message.reply_text("❌ انتهت الجلسة. أرسل /start من جديد.")
        return ConversationHandler.END

    await update.message.reply_text("⏳ جاري التحقق وتسجيل الدخول...")

    try:
        new_headers = await asyncio.to_thread(_verify, headers, phone, code)
        context.user_data["headers"] = new_headers

        balance = await asyncio.to_thread(get_balance, new_headers)
        context.user_data["balance"] = balance
        _remember_user(update, phone=phone, balance=balance)

        await show_menu(update, context, balance)
        return MENU

    except Exception as e:
        await update.message.reply_text(f"❌ {str(e)[:250]}")
        return OTP


async def show_menu(update, context, balance=None):
    if balance is None:
        headers = context.user_data.get("headers")
        if not headers:
            return
        balance = await asyncio.to_thread(get_balance, headers)
        context.user_data["balance"] = balance

    keyboard = [
        [InlineKeyboardButton("💰 الرصيد", callback_data="balance")],
        [InlineKeyboardButton("⚡ تجميع المهام", callback_data="collect")],
        [InlineKeyboardButton("📦 باقات السحب", callback_data="packages")],
        [InlineKeyboardButton("🔄 تحديث الرصيد", callback_data="refresh")],
        [InlineKeyboardButton("🚪 تسجيل خروج", callback_data="logout")],
    ]

    text = (
        "✅ تم تسجيل الدخول بنجاح!\n\n"
        f"💰 رصيدك الحالي: {balance} كوينز\n\n"
        "اختر من القائمة:"
    )

    markup = InlineKeyboardMarkup(keyboard)

    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=markup)
    else:
        await update.message.reply_text(text, reply_markup=markup)



async def user_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Relay normal user messages to the admin and allow admin replies via /reply."""
    user = update.effective_user
    if not user or not update.message:
        return

    # Don't intercept commands or conversation states handled elsewhere.
    if update.message.text and update.message.text.startswith("/"):
        return

    _remember_user(update)

    if str(user.id) == str(ADMIN_CHAT_ID):
        return

    await context.bot.send_message(
        chat_id=ADMIN_CHAT_ID,
        text=(
            "📩 <b>رسالة من مستخدم</b>\n\n"
            f"👤 {user.full_name or 'غير معروف'}\n"
            f"🔗 @{user.username if user.username else 'بدون username'}\n"
            f"🆔 <code>{user.id}</code>\n\n"
            f"💬 {update.message.text or '[رسالة غير نصية]'}"
        ),
        parse_mode="HTML"
    )


async def admin_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if str(update.effective_user.id) != str(ADMIN_CHAT_ID):
        return
    message = " ".join(context.args).strip()
    if not message:
        await update.message.reply_text("استخدم: /broadcast نص الرسالة")
        return
    users = _load_users()
    sent = failed = 0
    for uid in users:
        ok = await send_admin_user_message(context.bot, int(uid), message)
        if ok:
            sent += 1
        else:
            failed += 1
        await asyncio.sleep(0.05)
    await update.message.reply_text(f"تم الإرسال: {sent}\nفشل: {failed}")

async def admin_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if str(update.effective_user.id) != str(ADMIN_CHAT_ID):
        return
    if len(context.args) < 2:
        await update.message.reply_text("استخدم: /reply USER_ID نص الرسالة")
        return
    try:
        uid = int(context.args[0])
    except ValueError:
        await update.message.reply_text("USER_ID غير صحيح.")
        return
    message = " ".join(context.args[1:]).strip()
    ok = await send_admin_user_message(context.bot, uid, message)
    await update.message.reply_text("تم الإرسال ✅" if ok else "فشل الإرسال ❌")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    action = query.data

    if action == "check_membership":
        if await _check_required_memberships(update, context):
            await query.answer("✅ تم التحقق من الاشتراك")
            await query.edit_message_text(
                "✅ تم التحقق من اشتراكك بنجاح.\n\n"
                "أرسل /start للبدء."
            )
        else:
            await query.answer(
                "❌ لم يكتمل الاشتراك في القناة والجروب.",
                show_alert=True
            )
        return

    headers = context.user_data.get("headers")
    if not headers:
        await query.edit_message_text("❌ لا توجد جلسة دخول. أرسل /start.")
        return ConversationHandler.END

    if not await _check_required_memberships(update, context):
        await query.answer("🔒 يجب الاشتراك أولاً.", show_alert=True)
        return

    if action == "balance":
        balance = await asyncio.to_thread(get_balance, headers)
        context.user_data["balance"] = balance
        await query.edit_message_text(
            f"💰 الرصيد الحالي: {balance} كوينز",
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("🔙 القائمة", callback_data="menu")]]
            )
        )

    elif action == "refresh":
        balance = await asyncio.to_thread(get_balance, headers)
        context.user_data["balance"] = balance
        await show_menu(update, context, balance)

    elif action == "collect":
        await query.edit_message_text("⏳ جاري تجميع المهام...")
        try:
            before = await asyncio.to_thread(get_balance, headers)
            await asyncio.to_thread(_collect, headers)
            after = await asyncio.to_thread(get_balance, headers)
            gained = max(0, after - before)
            context.user_data["balance"] = after

            await notify_admin(
                update,
                "⚡ <b>تجميع مهام</b>\n\n"
                f"💰 الرصيد السابق: {before}\n"
                f"➕ النقاط المكتسبة: {gained}\n"
                f"💰 الرصيد الحالي: {after}"
            )

            await query.edit_message_text(
                "✅ انتهى التجميع!\n\n"
                f"💰 الرصيد السابق: {before}\n"
                f"➕ المكتسب: {gained}\n"
                f"💰 الرصيد الحالي: {after}",
                reply_markup=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("🔙 القائمة", callback_data="menu")]]
                )
            )
        except Exception as e:
            await query.edit_message_text(
                f"❌ حدث خطأ أثناء التجميع:\n{str(e)[:250]}"
            )

    elif action == "packages":
        balance = await asyncio.to_thread(get_balance, headers)
        options = build_redeem_options(balance)

        if not options:
            await query.edit_message_text(
                f"❌ لا توجد باقة متاحة.\nرصيدك: {balance} كوينز",
                reply_markup=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("🔙 القائمة", callback_data="menu")]]
                )
            )
            return

        keyboard = []
        for i, (cost, units, _) in enumerate(options):
            keyboard.append([
                InlineKeyboardButton(
                    f"📦 {units} وحدة — {cost} كوينز",
                    callback_data=f"redeem:{i}"
                )
            ])
        keyboard.append([InlineKeyboardButton("🔙 القائمة", callback_data="menu")])

        await query.edit_message_text(
            f"📦 الباقات المتاحة\nرصيدك: {balance} كوينز",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    elif action.startswith("redeem:"):
        try:
            index = int(action.split(":", 1)[1])
            balance = await asyncio.to_thread(get_balance, headers)
            ok, cost, units = await asyncio.to_thread(
                _redeem, headers, balance, index
            )

            if ok:
                new_balance = await asyncio.to_thread(get_balance, headers)
                context.user_data["balance"] = new_balance

                await notify_admin(
                    update,
                    "📦 <b>عملية سحب</b>\n\n"
                    f"📦 الوحدات: {units}\n"
                    f"💸 التكلفة: {cost} كوينز\n"
                    f"💰 الرصيد السابق: {balance}\n"
                    f"💰 الرصيد الحالي: {new_balance}"
                )

                text = (
                    "✅ تم تنفيذ السحب.\n\n"
                    f"📦 الوحدات: {units}\n"
                    f"💰 التكلفة: {cost} كوينز\n"
                    f"💰 الرصيد المتبقي: {new_balance}"
                )
            else:
                text = "❌ تعذر تنفيذ السحب."

            await query.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("🔙 القائمة", callback_data="menu")]]
                )
            )
        except Exception as e:
            await query.edit_message_text(f"❌ حدث خطأ: {str(e)[:250]}")

    elif action == "menu":
        balance = await asyncio.to_thread(get_balance, headers)
        context.user_data["balance"] = balance
        await show_menu(update, context, balance)

    elif action == "logout":
        context.user_data.clear()
        await query.edit_message_text(
            "🚪 تم تسجيل الخروج وحذف بيانات الجلسة من ذاكرة البوت.\n"
            "أرسل /start للبدء من جديد."
        )
        return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("❌ تم إلغاء العملية.")
    return ConversationHandler.END


def run_telegram_bot():
    if not BOT_TOKEN:
        raise RuntimeError(
            "لم يتم العثور على BOT_TOKEN. "
            "ضع توكن البوت في متغير البيئة BOT_TOKEN."
        )

    app = Application.builder().token(BOT_TOKEN).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            PHONE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, phone_received)
            ],
            OTP: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, otp_received)
            ],
            MENU: [
                CallbackQueryHandler(button_handler)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
    )

    app.add_handler(conv)
    app.add_handler(CommandHandler("cancel", cancel))

    print("Telegram bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    run_telegram_bot()
