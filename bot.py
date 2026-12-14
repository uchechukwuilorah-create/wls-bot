import logging
import re
import requests
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, MessageHandler, CallbackQueryHandler, filters, ContextTypes
import asyncio

BOT_TOKEN = "9168872286:AAHT8dZBzlnyIjAyWkGlyGNXQ5cIt9mBTGE"
APPS_SCRIPT_URL = "https://script.google.com/macros/s/AKfycbxp3TNuMgi_FmkUmhzLULQGPxLXt7F1Mbf3dJk3kEOk19gm6qNUPxTTHrlWP9uVtXWw/exec"
SECRET_TOKEN = "gabrielpaschal"

logging.basicConfig(level=logging.INFO)

seen_links = set()
ADMIN_IDS = set()  # Will store admin user IDs

def extract_tweet_id(url):
    match = re.search(r'/status/(\d+)', url)
    return match.group(1) if match else None

def send_to_sheet(data):
    data["token"] = SECRET_TOKEN
    try:
        r = requests.post(APPS_SCRIPT_URL, json=data, timeout=15)
        return r.text
    except Exception as e:
        return str(e)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    text = update.message.text
    user = update.message.from_user

    # Admin menu trigger
    if f"@{context.bot.username}" in text or (update.message.reply_to_message and update.message.reply_to_message.from_user.id == context.bot.id):
        if user.id in ADMIN_IDS or len(ADMIN_IDS) == 0:
            keyboard = [
                [InlineKeyboardButton("Post Paid", callback_data="post_paid")],
                [InlineKeyboardButton("Bonus Paid", callback_data="bonus_paid")],
                [InlineKeyboardButton("Manage Roles", callback_data="manage_roles")],
                [InlineKeyboardButton("Check Views", callback_data="check_views")],
                [InlineKeyboardButton("My Accounts", callback_data="my_accounts")],
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text("Admin Menu:", reply_markup=reply_markup)
            return

    # Link handling
    urls = re.findall(r'https?://(?:x\.com|twitter\.com)/\S+', text)
    if not urls:
        return
    for url in urls:
        tweet_id = extract_tweet_id(url)
        if tweet_id and tweet_id in seen_links:
            await update.message.reply_text(
                f"⚠️ Repeated post link\n"
                f"@{user.username or user.first_name} this link was already sent — this post won't count for payment.\n{url}"
            )
            continue
        if tweet_id:
            seen_links.add(tweet_id)
        data = {
            "action": "add_post",
            "timestamp": datetime.utcnow().isoformat(),
            "assistant": user.first_name,
            "link": url,
            "type": "Other",
            "pay": 0.10,
            "bonus": 0
        }
        send_to_sheet(data)
        await update.message.reply_text(f"Logged: {url}")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "post_paid":
        await query.edit_message_text("Post Paid selected. (Next step: date range)")
    elif query.data == "bonus_paid":
        await query.edit_message_text("Bonus Paid selected. (Next step: date range)")
    elif query.data == "manage_roles":
        await query.edit_message_text("Manage Roles selected.")
    elif query.data == "check_views":
        await query.edit_message_text("Check Views selected.")
    elif query.data == "my_accounts":
        await query.edit_message_text("My Accounts selected.")

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT, handle_message))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    asyncio.run(main())
