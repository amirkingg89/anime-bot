import telebot
import requests
from bs4 import BeautifulSoup
import time
import threading
import os
import zipfile
from urllib.parse import urljoin
from io import BytesIO
import json

TOKEN = os.getenv("8428818360:AAFTuA-5ne1ldgHO4oTEUhBF6q0KRIVkYmw")  # تو Render یا Replit به عنوان Environment Variable ذخیره کن
bot = telebot.TeleBot(TOKEN)

JSON_FILE = "user_data.json"
CHECK_INTERVAL = 300  # هر 5 دقیقه

# ----------- توابع ذخیره و خواندن JSON -----------
def load_data():
    if os.path.exists(JSON_FILE):
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_data(data):
    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

user_data = load_data()

# ----------- گرفتن آخرین چپتر -----------
def get_latest_chapter(url):
    try:
        r = requests.get(url, timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")
        chapter_link = soup.find("a", href=True)
        return chapter_link['href'] if chapter_link else None
    except:
        return None

# ----------- دانلود و زیپ کردن تصاویر -----------
def download_images_from_page(url):
    r = requests.get(url, timeout=10)
    soup = BeautifulSoup(r.text, "html.parser")
    img_tags = soup.find_all("img")
    img_urls = [urljoin(url, img['src']) for img in img_tags if 'src' in img.attrs]

    if not img_urls:
        return None, 0

    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w') as zipf:
        for idx, img_url in enumerate(img_urls, start=1):
            try:
                img_data = requests.get(img_url, timeout=10).content
                zipf.writestr(f"image_{idx}.jpg", img_data)
            except:
                pass

    zip_buffer.seek(0)
    return zip_buffer, len(img_urls)

# ----------- مانیتورینگ تغییرات -----------
def monitor_sites():
    while True:
        for chat_id, data in list(user_data.items()):
            if "url" not in data or not data["url"]:
                continue
            latest = get_latest_chapter(data["url"])
            if latest and latest != data.get("last_chapter"):
                user_data[chat_id]["last_chapter"] = latest
                save_data(user_data)
                lang = data.get("lang", "fa")
                if lang == "fa":
                    bot.send_message(chat_id, f"📢 چپتر جدید پیدا شد!\nلینک: {latest}")
                else:
                    bot.send_message(chat_id, f"📢 New chapter found!\nLink: {latest}")

                zip_buffer, count = download_images_from_page(data["url"])
                if zip_buffer:
                    bot.send_document(chat_id, zip_buffer, visible_file_name="chapter_images.zip")
                    if lang == "fa":
                        bot.send_message(chat_id, f"✅ {count} تصویر ارسال شد.")
                    else:
                        bot.send_message(chat_id, f"✅ {count} images sent.")
        time.sleep(CHECK_INTERVAL)

# ----------- دکمه‌های کیبورد -----------
from telebot import types

def main_keyboard(lang="fa"):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    if lang == "fa":
        kb.add("🛠 پشتیبانی", "🔄 ریست آدرس سایت")
    else:
        kb.add("🛠 Support", "🔄 Reset site address")
    return kb

# ----------- دستورات ربات -----------
@bot.message_handler(commands=['start'])
def start(message):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add("فارسی", "English")
    bot.send_message(message.chat.id, "زبان خود را انتخاب کنید:\nChoose your language:", reply_markup=kb)

@bot.message_handler(func=lambda msg: msg.text in ["فارسی", "English"])
def set_language(message):
    lang = "fa" if message.text == "فارسی" else "en"
    user_data[str(message.chat.id)] = {"lang": lang, "url": None, "last_chapter": None}
    save_data(user_data)
    if lang == "fa":
        bot.send_message(message.chat.id, "✅ زبان شما فارسی شد.\nحالا لینک سایت را بفرستید:", reply_markup=main_keyboard("fa"))
    else:
        bot.send_message(message.chat.id, "✅ Your language has been set to English.\nNow send the site link:", reply_markup=main_keyboard("en"))

@bot.message_handler(func=lambda msg: msg.text.startswith("http"))
def add_link(message):
    chat_id = str(message.chat.id)
    if chat_id not in user_data or "lang" not in user_data[chat_id]:
        bot.send_message(message.chat.id, "Please select a language first using /start.")
        return

    url = message.text.strip()
    chapter = get_latest_chapter(url)
    if chapter:
        user_data[chat_id]["url"] = url
        user_data[chat_id]["last_chapter"] = chapter
        save_data(user_data)
        if user_data[chat_id]["lang"] == "fa":
            bot.send_message(message.chat.id, f"✅ لینک ذخیره شد و مانیتورینگ شروع شد.\nآخرین چپتر: {chapter}")
        else:
            bot.send_message(message.chat.id, f"✅ Link saved and monitoring started.\nLast chapter: {chapter}")
    else:
        if user_data[chat_id]["lang"] == "fa":
            bot.send_message(message.chat.id, "❌ نتونستم چپتر رو پیدا کنم. شاید ساختار سایت فرق داره.")
        else:
            bot.send_message(message.chat.id, "❌ Could not find the chapter. The site structure might be different.")

@bot.message_handler(func=lambda msg: msg.text in ["🛠 پشتیبانی", "🛠 Support"])
def support(message):
    chat_id = str(message.chat.id)
    lang = user_data.get(chat_id, {}).get("lang", "fa")
    if lang == "fa":
        bot.send_message(message.chat.id, "📩 برای پشتیبانی با این آیدی تماس بگیرید:\n@Am1r_fn")
    else:
        bot.send_message(message.chat.id, "📩 For support, contact this ID:\n@Am1r_fn")

@bot.message_handler(func=lambda msg: msg.text in ["🔄 ریست آدرس سایت", "🔄 Reset site address"])
def reset_site(message):
    chat_id = str(message.chat.id)
    lang = user_data.get(chat_id, {}).get("lang", "fa")
    if chat_id in user_data:
        user_data[chat_id]["url"] = None
        user_data[chat_id]["last_chapter"] = None
        save_data(user_data)
        if lang == "fa":
            bot.send_message(message.chat.id, "✅ آدرس سایت شما ریست شد.")
        else:
            bot.send_message(message.chat.id, "✅ Your site address has been reset.")

# ----------- اجرای مانیتورینگ -----------
threading.Thread(target=monitor_sites, daemon=True).start()

print("ربات اجرا شد.")
bot.polling()
