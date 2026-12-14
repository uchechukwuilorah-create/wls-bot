import logging
import re
import requests
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

# ====================== CONFIG ======================
BOT_TOKEN = "9168872286:AAHT8dZBzlnyIjAyWkGlyGNXQ5cIt9mBTGE"
APPS_SCRIPT_URL = "https://script.google.com/macros/s/AKfycbxp3TNuMgi_FmkUmhzLULQGPxLXt7F1Mbf3dJk3kEOk19gm6qNUPxTTHrlWP9uVtXWw/exec"
SECRET_TOKEN = "gabrielpaschal"

# Primary Admin (the person who added the bot) - change this to your Telegram user ID
PRIMARY_ADMIN_ID = 0  # <-- Replace with your Telegram user ID later

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Simple in-memory storage (for demo - later we can move to Sheet or database)
seen_links = set()
admin_ids = set()
team_leader_id = None
tl_x_accounts = set()

# ====================== HELPERS ======================
def extract_tweet_id(url):
    match = re.search(r'/status/(\d+)', url)
    return match.group(1) if match else None

def clean_url(url):
    tweet_id = extract_tweet_id(url)
    if tweet_id:
        return f"https://x.com/i/status/{tweet_id}"
    return url

def classify_post(text, url):
    text = (text or "").lower()
    movie_keywords = ["movie", "film", "trailer", "cinema", "netflix", "series", "episode"]
    if any(k in text for k in movie_keywords):
        return "Movie"
    return "Other"

def send_to_sheet(data):
    data["token"] = SECRET_TOKEN
    try:
        r = requests.post(APPS_SCRIPT_URL, json=data, timeout=15)
        return r.json()
    except Exception as e:
        logger.error(f"Sheet error: {e}")
        return {"status": "error"}

# ====================== HANDLERS ======================
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    text = update.message.text
    user = update.message.from_user
    chat_id = update.message.chat_id

    # Detect Twitter/X links
    urls = re.findall(r'https?://(?:x\.com|twitter\.com)/\S+', text)
    if not urls:
        return

    for url in urls:
        clean = clean_url(url)
        tweet_id = extract_tweet_id(url)

        # Duplicate check
        if tweet_id and tweet_id in seen_links:
            await update.message.reply_text(
                f"Repeated post link\n"
                f"@{user.username or user.first_name} this link was already sent earlier — this post won't count for payment.\n{clean}"
            )
            continue

        if tweet_id:
            seen_links.add(tweet_id)

        # Prepare data
        assistant = f"{user.first_name} (@{user.username})" if user.username else user.first_name
        post_type = classify_post(text, url)
        pay = 0.10  # Default TM rate - will improve with roles later

        data = {
            "action": "add_post",
            "timestamp": datetime.utcnow().isoformat(),
            "assistant": assistant,
            "link": clean,
            "type": post_type,
            "pay": pay,
            "bonus": 0
        }

        result = send_to_sheet(data)
        if result.get("status") in ["success", "warning"]:
            logger.info(f"Logged post: {clean}")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("WLS Bot is running.")

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & \~filters.COMMAND, handle_message))
    app.run_polling()

if __name__ == "__main__":
    main()
