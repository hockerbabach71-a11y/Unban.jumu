import subprocess
import sys


def _ensure_packages():
    """Install any missing dependencies at startup, so this one file is all
    you need in the repo — no separate requirements.txt required."""
    packages = {"telebot": "pyTelegramBotAPI", "requests": "requests"}
    for module_name, pip_name in packages.items():
        try:
            __import__(module_name)
        except ImportError:
            subprocess.check_call([sys.executable, "-m", "pip", "install", pip_name])


_ensure_packages()

import os
import logging
import requests
import telebot
from telebot import types

logging.basicConfig(level=logging.INFO)

# ---- Config ----
BOT_TOKEN = "9211660967:AAF3xsy3w6otIl69Nnfarkr37bnBTHmZuaM"

# Games Kinbo - Free Fire Info API
FF_API_BASE_URL = "https://api.gameskinbo.com"
FF_API_KEY = "UmVHdxMoHLrVALq8dEmn-k8SWiSHiPUONKx4L75Y2yY"  # তোমার API Key (x-api-key)
FF_API_REGION = "BD,IND"  # ঐচ্ছিক: BD, IND, BR, US, TH, ID, SG, PK ... খালি রাখলে সব রিজিয়ন চেক করবে

# 🎬 Setup Video এর লিংক এখানে বসাও (যেমন "https://youtu.be/xxxx")
# খালি রাখলে বাটনটি দেখাবে না।
SETUP_VIDEO_URL = ""
ADMIN_CHAT_ID = "6298419926"

bot = telebot.TeleBot(BOT_TOKEN, parse_mode=None)

LETTER_TEMPLATE = """Dear Garena Free Fire Support Team,

I hope you are doing well.

I am writing to respectfully request a review of my Free Fire account, which appears to have been blacklisted. Recently, I encountered an error stating that my account is associated with suspicious activity under investigation, and as a result, I am unable to join teams or play matches with others.

I would like to sincerely clarify that I have never used any cheats, hacks, or unauthorized third-party applications. I have always tried to follow the game’s rules and maintain fair gameplay. This account is very important to me, as it is my only ID and I have invested a lot of time and effort into it.

If there has been any misunderstanding or system error, I kindly request you to review my account again and remove the blacklist status as soon as possible. I am fully willing to cooperate and provide any additional information if required.

It would mean a lot to me if you could help resolve this issue. I truly enjoy playing Free Fire and would like to continue doing so fairly.

Thank you for your time and support. I look forward to your response.

Yours sincerely,
[My Free Fire ID: {uid}]"""

WELCOME_TEXT = "আসসালামু আলাইকুম! 👋\n\nনিচের বাটনে ক্লিক করে আপনার Free Fire UID চেক করুন।"
ASK_UID_TEXT = "আপনার Free Fire UID লিখে পাঠান (শুধু সংখ্যা) 👇"

# chat_id -> {"last_message_id": int|None, "awaiting_uid": bool}
_state = {}


def _get_state(chat_id):
    return _state.setdefault(chat_id, {"last_message_id": None, "awaiting_uid": False})


def show_screen(chat_id, text, markup=None, parse_mode="HTML"):
    """Deletes the previous bot message in this chat (if any) and sends a
    new one, so the chat always shows just one active screen."""
    st = _get_state(chat_id)
    if st["last_message_id"]:
        try:
            bot.delete_message(chat_id, st["last_message_id"])
        except Exception:
            pass
    sent = bot.send_message(chat_id, text, parse_mode=parse_mode, reply_markup=markup)
    st["last_message_id"] = sent.message_id


def start_markup():
    m = types.InlineKeyboardMarkup()
    m.add(types.InlineKeyboardButton("🔍 UID চেক করুন", callback_data="check_uid"))
    return m


def ask_uid_markup():
    m = types.InlineKeyboardMarkup()
    m.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="back_start"))
    return m


def result_markup(uid):
    m = types.InlineKeyboardMarkup()
    m.add(types.InlineKeyboardButton("🚫 Remove Blacklist", callback_data=f"rb:{uid}"))
    m.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="back_start"))
    return m


def letter_markup():
    m = types.InlineKeyboardMarkup()
    if SETUP_VIDEO_URL:
        m.add(types.InlineKeyboardButton("🎬 Setup Video", url=SETUP_VIDEO_URL))
    m.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="back_start"))
    return m


API_ERRORS = {
    401: "API Key সঠিক নয় বা দেওয়া হয়নি।",
    402: "UID সঠিক নয় অথবা সার্ভার এরর। আবার চেষ্টা করুন।",
    429: "API লিমিট/রেট লিমিট শেষ। একটু পর আবার চেষ্টা করুন।",
}


def get_ff_name(uid: str):
    """
    Games Kinbo Free Fire Info API থেকে প্লেয়ারের নাম আনে।
    Endpoint: GET {base}/ff-info/get?uid=...&region=...  (Header: x-api-key)

    Returns: (name, error_message) — সফল হলে (name, None), ব্যর্থ হলে (None, কারণ)
    """
    if not FF_API_KEY:
        return None, "API Key সেট করা নেই।"

    params = {"uid": uid}
    if FF_API_REGION:
        params["region"] = FF_API_REGION

    try:
        resp = requests.get(
            f"{FF_API_BASE_URL}/ff-info/get",
            params=params,
            headers={"x-api-key": FF_API_KEY},
            timeout=20,
        )
    except Exception as e:
        logging.warning("Name lookup failed: %s", e)
        return None, "API সার্ভারে কানেক্ট করা যায়নি।"

    if resp.status_code != 200:
        logging.warning("API error %s: %s", resp.status_code, resp.text[:200])
        return None, API_ERRORS.get(resp.status_code, f"API এরর ({resp.status_code})।")

    try:
        data = resp.json()
    except Exception:
        return None, "API থেকে সঠিক উত্তর পাওয়া যায়নি।"

    if isinstance(data, dict):
        name = (data.get("AccountInfo") or {}).get("AccountName")
        if name:
            return name, None
    return None, "এই UID এর নাম পাওয়া যায়নি।"


# ---- Only command in the whole bot. Everything else is buttons. ----
@bot.message_handler(commands=["start"])
def handle_start(message):
    st = _get_state(message.chat.id)
    st["awaiting_uid"] = False
    show_screen(message.chat.id, WELCOME_TEXT, start_markup())


@bot.callback_query_handler(func=lambda call: call.data == "check_uid")
def cb_check_uid(call):
    st = _get_state(call.message.chat.id)
    st["awaiting_uid"] = True
    show_screen(call.message.chat.id, ASK_UID_TEXT, ask_uid_markup())
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "back_start")
def cb_back_start(call):
    st = _get_state(call.message.chat.id)
    st["awaiting_uid"] = False
    show_screen(call.message.chat.id, WELCOME_TEXT, start_markup())
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("rb:"))
def cb_remove_blacklist(call):
    uid = call.data.split(":", 1)[1]
    letter = LETTER_TEMPLATE.format(uid=uid)
    show_screen(call.message.chat.id, f"<pre>{letter}</pre>", letter_markup())
    bot.answer_callback_query(call.id, "লেটার তৈরি হয়েছে ⬆️")


@bot.message_handler(func=lambda m: m.content_type == "text" and not m.text.startswith("/"))
def handle_text(message):
    chat_id = message.chat.id
    st = _get_state(chat_id)

    # Keep the chat clean: remove the user's own typed message too.
    try:
        bot.delete_message(chat_id, message.message_id)
    except Exception:
        pass

    if not st.get("awaiting_uid"):
        show_screen(chat_id, WELCOME_TEXT, start_markup())
        return

    uid = message.text.strip()
    if not uid.isdigit():
        show_screen(chat_id, "শুধুমাত্র সংখ্যার UID পাঠান 👇", ask_uid_markup())
        return

    st["awaiting_uid"] = False
    name, err = get_ff_name(uid)

    if name:
        text = f"✅ UID: <code>{uid}</code>\n👤 নাম: <b>{name}</b>"
    else:
        text = f"UID: <code>{uid}</code>\n⚠️ নাম চেক করা যায়নি: {err}"
    show_screen(chat_id, text, result_markup(uid))

    if ADMIN_CHAT_ID:
        try:
            uname = f"@{message.from_user.username}" if message.from_user.username else message.from_user.first_name
            bot.send_message(ADMIN_CHAT_ID, f"📥 নতুন UID চেক\nUID: {uid}\nUser: {uname}")
        except Exception as e:
            logging.warning("Admin notify failed: %s", e)


if __name__ == "__main__":
    logging.info("Bot starting (polling)...")
    bot.infinity_polling()
