import os
import time
import random
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import feedparser
import requests

# ---------- تنظیمات (از Environment Variables خونده میشن، داخل کد چیزی ننویس) ----------
BOT_TOKEN = os.environ["BOT_TOKEN"]            # توکن ربات از BotFather
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]  # کلید Gemini
CHANNEL_ID = os.environ["CHANNEL_ID"]          # مثلا @my_channel یا -100123456789
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
INTERVAL_MINUTES = int(os.environ.get("INTERVAL_MINUTES", "25"))

FEEDS = [
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://venturebeat.com/category/ai/feed/",
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    "https://huggingface.co/blog/feed.xml",
    "https://www.artificialintelligence-news.com/feed/",
]

PROMPT = """تو ادمین یه کانال تلگرامی فارسی درباره هوش مصنوعی و آی‌تی هستی.
خبر یا مطلب زیر رو به فارسی روون، کوتاه و جذاب بازنویسی کن.
قوانین:
- حداکثر ۶۰۰ کاراکتر
- لحن صمیمی و کمی بامزه، با چند ایموجی مناسب
- خط اول یه تیتر جذاب باشه
- کپی مستقیم از متن اصلی نکن، با کلمات خودت بنویس
- فقط متن پست رو بنویس، توضیح اضافه نده

عنوان: {title}
خلاصه: {summary}
"""

posted_links = set()


def fetch_new_items():
    items = []
    for url in FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:10]:
                link = entry.get("link")
                if link and link not in posted_links:
                    items.append({
                        "title": entry.get("title", ""),
                        "summary": entry.get("summary", "")[:1500],
                        "link": link,
                    })
        except Exception as e:
            print("feed error:", url, e)
    random.shuffle(items)
    return items


def rewrite_with_gemini(title, summary):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    body = {"contents": [{"parts": [{"text": PROMPT.format(title=title, summary=summary)}]}]}
    r = requests.post(url, json=body, headers={"x-goog-api-key": GEMINI_API_KEY}, timeout=60)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


def send_to_channel(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    r = requests.post(url, json={
        "chat_id": CHANNEL_ID,
        "text": text,
        "disable_web_page_preview": False,
    }, timeout=30)
    r.raise_for_status()


def post_one():
    for item in fetch_new_items():
        try:
            text = rewrite_with_gemini(item["title"], item["summary"])
            text += f"\n\n🔗 منبع: {item['link']}"
            send_to_channel(text)
            posted_links.add(item["link"])
            print("posted:", item["title"])
            return
        except Exception as e:
            print("error on item:", e)
            time.sleep(5)
    print("nothing new to post")


# ---------- یه وب‌سرور خیلی کوچیک تا سرویس‌های رایگان ربات رو نخوابونن ----------
class Ping(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


def run_server():
    port = int(os.environ.get("PORT", "8080"))
    HTTPServer(("0.0.0.0", port), Ping).serve_forever()


if __name__ == "__main__":
    threading.Thread(target=run_server, daemon=True).start()
    while True:
        try:
            post_one()
        except Exception as e:
            print("loop error:", e)
        time.sleep(INTERVAL_MINUTES * 60)
