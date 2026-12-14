import logging
import re
import requests
from datetime import datetime, time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, MessageHandler, CallbackQueryHandler, filters, ContextTypes
import asyncio

BOT_TOKEN = "9168872286:AAHT8dZBzlnyIjAyWkGlyGNXQ5cIt9mBTGE"
APPS_SCRIPT_URL = "https://script.google.com/macros/s/AKfycbxp3TNuMgi_FmkUmhzLULQGPxLXt7F1Mbf3dJk3kEOk19gm6qNUPxTTHrlWP9uVtXWw/exec"
SECRET_TOKEN = "gabrielpaschal"
PRIMARY_ADMIN_ID = 6594744850

logging.basicConfig(level=logging.INFO)

seen_links = {}
waiting_for_date = {}
user_roles = {}
team_leader_id = None
daily_posts = []

def extract_tweet_id(url):
    match = re.search(r'/status/(\d+)', url)
    return match.group(1) if match else None

def classify_post(text):
    text = (text or "").lower()
    if any(k in text for k in ["movie", "film", "trailer", "cinema", "series"]):
        return "Movie"
    return "Other"

def get_pay(user_id):
    return 0.13 if user_roles.get(user_id) == "TL" else 0.10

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

    if user.id in waiting_for_date:
        action_type = waiting_for_date.pop(user.id)
        data = {"action": "mark_settled", "type": action_type, "date_range": text, "tab": "December 2026"}
        result = send_to_sheet(data)
        await update.message.reply_text(f"Marked as Settled.\n{result[:150]}")
        return

    if f"@{context.bot.username}" in text:
        keyboard = [
            [InlineKeyboardButton("Post Paid", callback_data="post_paid")],
            [InlineKeyboardButton("Bonus Paid", callback_data="bonus_paid")],
            [InlineKeyboardButton("Manage Roles", callback_data="manage_roles")],
            [InlineKeyboardButton("Check Views", callback_data="check_views")],
            [InlineKeyboardButton("My Accounts", callback_data="my_accounts")],
        ]
        await update.message.reply_text("Admin Menu:", reply_markup=InlineKeyboardMarkup(keyboard))
        return

    urls = re.findall(r'https?://(?:x\.com|twitter\.com)/\S+', text)
    if not urls:
        return
    role = user_roles.get(user.id, "TM")
    for url in urls:
        tweet_id = extract_tweet_id(url)
        if tweet_id and tweet_id in seen_links:
            orig = seen_links[tweet_id]
            await update.message.reply_text(
                f"⚠️ Repeated post link\n"
                f"@{user.username or user.first_name} this link was sent by {orig['user']} at {orig['time']} — this post won't count for payment.\n{url}"
            )
            continue
        if tweet_id:
            seen_links[tweet_id] = {"user": user.first_name, "time": datetime.now().strftime("%I:%M %p")}
        pay = get_pay(user.id)
        post_type = classify_post(text)
        data = {
            "action": "add_post",
            "timestamp": datetime.utcnow().isoformat(),
            "assistant": f"{user.first_name} ({role})",
            "link": url,
            "type": post_type,
            "pay": pay,
            "bonus": 0
        }
        send_to_sheet(data)
        daily_posts.append({
            "time": datetime.now().strftime("%I:%M %p"),
            "assistant": f"{user.first_name} ({role})",
            "type": post_type,
            "pay": pay
        })
        await update.message.reply_text(f"Logged: {url}")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    global team_leader_id

    if query.data == "post_paid":
        waiting_for_date[user_id] = "post"
        await query.edit_message_text("Send date range (e.g. 1 Nov 2026 - 3 Nov 2026)")
    elif query.data == "bonus_paid":
        waiting_for_date[user_id] = "bonus"
        await query.edit_message_text("Send date range (e.g. 1 Nov 2026 - 3 Nov 2026)")
    elif query.data == "manage_roles":
        keyboard = [
            [InlineKeyboardButton("Set me as TM", callback_data="set_tm")],
            [InlineKeyboardButton("Set me as TL", callback_data="set_tl")],
        ]
        await query.edit_message_text("Choose role:", reply_markup=InlineKeyboardMarkup(keyboard))
    elif query.data == "set_tm":
        user_roles[user_id] = "TM"
        await query.edit_message_text("You are now TM (0.10)")
    elif query.data == "set_tl":
        if team_leader_id and team_leader_id != user_id:
            await query.edit_message_text("There is already a Team Leader.")
        else:
            team_leader_id = user_id
            user_roles[user_id] = "TL"
            await query.edit_message_text("You are now TL (0.13)")
    elif query.data == "check_views":
        await query.edit_message_text("Check Views: Coming soon.")
    elif query.data == "my_accounts":
        await query.edit_message_text("My Accounts: Send your X username.")
    else:
        await query.edit_message_text("Coming soon.")

async def daily_report(context: ContextTypes.DEFAULT_TYPE):
    if not daily_posts:
        return
    report = f"Daily Report - {datetime.now().strftime('%d %b %Y')}\n\n"
    total = 0
    for p in daily_posts:
        report += f"{p['time']} | {p['assistant']} | {p['type']} | ${p['pay']:.2f}\n"
        total += p['pay']
    report += f"\nTotal Posts: {len(daily_posts)}\nTotal Pay: ${total:.2f}"
    await context.bot.send_message(PRIMARY_ADMIN_ID, report)
    daily_posts.clear()

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT, handle_message))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.job_queue.run_daily(daily_report, time=time(17, 0))
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    asyncio.run(main())
