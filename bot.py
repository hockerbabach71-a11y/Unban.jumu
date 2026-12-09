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

# ---- Config: set these in Railway > Variables, never hardcode them here ----
BOT_TOKEN = os.environ.get("BOT_TOKEN")
FF_NAME_API_URL = os.environ.get("FF_NAME_API_URL", "")  # e.g. "https://your-api.com/info/"
ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID")  # optional, notifies you per request

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is not set")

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


def get_ff_name(uid: str):
    """
    Look up the in-game name (IGN) for a Free Fire UID.
    Returns the name string, or None if it can't be found.

    Plug in a working UID -> name lookup API and adjust the request/
    response handling below to match it. Two common shapes are shown;
    keep whichever matches your API and remove the other.
    """
    if not FF_NAME_API_URL:
        return None
    try:
        # Pattern A: UID appended to the path, e.g. FF_NAME_API_URL="https://your-api.com/info/"
        resp = requests.get(f"{FF_NAME_API_URL}{uid}", timeout=10)

        # Pattern B: UID as a query parameter (comment A out, use this instead):
        # resp = requests.get(FF_NAME_API_URL, params={"uid": uid}, timeout=10)

        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        logging.warning("Name lookup failed: %s", e)
        return None

    if isinstance(data, dict):
        if data.get("nickname"):
            return data["nickname"]
        if data.get("name"):
            return data["name"]
        basic = data.get("basicInfo") or data.get("player_info") or {}
        if isinstance(basic, dict):
            return basic.get("nickname") or basic.get("name")
    return None


@bot.message_handler(commands=["start", "help"])
def handle_start(message):
    bot.send_message(
        message.chat.id,
        "আসসালামু আলাইকুম! 👋\n\n"
        "আপনার Free Fire UID (শুধু সংখ্যা) পাঠান — আমি আপনার নাম চেক করে দেখাবো।",
    )


@bot.message_handler(func=lambda m: m.content_type == "text" and not m.text.startswith("/"))
def handle_uid(message):
    uid = message.text.strip()
    if not uid.isdigit():
        bot.send_message(message.chat.id, "দয়া করে শুধুমাত্র সংখ্যার UID পাঠান।")
        return

    name = get_ff_name(uid)

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🚫 Remove Blacklist", callback_data=f"rb:{uid}"))

    if name:
        text = f"✅ UID: <code>{uid}</code>\n👤 নাম: <b>{name}</b>"
    else:
        text = (
            f"UID: <code>{uid}</code>\n"
            "⚠️ নাম চেক করা যায়নি (API সেট করা নেই বা সাড়া দেয়নি)। "
            "নিচের বাটন থেকে লেটার নিতে পারবেন।"
        )

    bot.send_message(message.chat.id, text, parse_mode="HTML", reply_markup=markup)

    if ADMIN_CHAT_ID:
        try:
            uname = f"@{message.from_user.username}" if message.from_user.username else message.from_user.first_name
            bot.send_message(ADMIN_CHAT_ID, f"📥 নতুন UID চেক\nUID: {uid}\nUser: {uname}")
        except Exception as e:
            logging.warning("Admin notify failed: %s", e)


@bot.callback_query_handler(func=lambda call: call.data.startswith("rb:"))
def handle_remove_blacklist(call):
    uid = call.data.split(":", 1)[1]
    letter = LETTER_TEMPLATE.format(uid=uid)
    # <pre> renders as a monospace block that Telegram clients let you tap to copy.
    bot.send_message(call.message.chat.id, f"<pre>{letter}</pre>", parse_mode="HTML")
    bot.answer_callback_query(call.id, "লেটার তৈরি হয়েছে ⬆️")


if __name__ == "__main__":
    logging.info("Bot starting (polling)...")
    bot.infinity_polling()
