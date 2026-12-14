import logging
import re
import requests
from datetime import datetime
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading

BOT_TOKEN = "9168872286:AAHT8dZBzlnyIjAyWkGlyGNXQ5cIt9mBTGE"
APPS_SCRIPT_URL = "https://script.google.com/macros/s/AKfycbxp3TNuMgi_FmkUmhzLULQGPxLXt7F1Mbf3dJk3kEOk19gm6qNUPxTTHrlWP9uVtXWw/exec"
SECRET_TOKEN = "gabrielpaschal"

logging.basicConfig(level=logging.INFO)

def send_to_sheet(data):
    data["token"] = SECRET_TOKEN
    try:
        requests.post(APPS_SCRIPT_URL, json=data, timeout=15)
    except:
        pass

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    text = update.message.text
    user = update.message.from_user
    if "x.com" in text or "twitter.com" in text:
        urls = re.findall(r'https?://(?:x\.com|twitter\.com)/\S+', text)
        for url in urls:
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
            await update.message.reply_text("Logged.")

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

def run_health_server():
    server = HTTPServer(("0.0.0.0", 10000), HealthHandler)
    server.serve_forever()

def main():
    threading.Thread(target=run_health_server, daemon=True).start()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT, handle_message))
    app.run_polling()

if __name__ == "__main__":
    main()
