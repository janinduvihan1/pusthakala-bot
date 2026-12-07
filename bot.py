import json, os, unicodedata, time, asyncio, threading
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

# --- FIX FOR RENDER / PYTHON 3.14 EVENT LOOP ERROR - DO NOT DELETE ---
try:
    asyncio.get_event_loop()
except RuntimeError:
    asyncio.set_event_loop(asyncio.new_event_loop())
# ---------------------------------------------------------------------

# --- RENDER KEEP ALIVE - DO NOT DELETE ---
app_flask = Flask(__name__)
@app_flask.route('/')
def home():
    return "Pusthakala Bot is Running! 📚"
def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app_flask.run(host="0.0.0.0", port=port)
threading.Thread(target=run_flask, daemon=True).start()
# -------------------------------------------

TOKEN = os.environ.get("TOKEN", "PASTE_YOUR_TOKEN_HERE")
ADMIN_ID = 7572936295
CHANNEL_ID = -1004341028774
UPDATE_CHANNEL_ID = -1004478767532
UPDATES_LINK = "https://t.me/pdfpusthakalayaupdate"
CHAT_GROUP_LINK = "https://t.me/pusthakalachatgroup"
ADMIN_USERNAME_LINK = "https://t.me/janinduvihan"

DATA_FILE = "data.json"
COVER_FILE = "covers.json"
BOOKS_FILE = "books.json"

if os.path.exists(DATA_FILE):
    with open(DATA_FILE, "r", encoding="utf-8") as f: FILES = json.load(f)
else: FILES = {}
if os.path.exists(COVER_FILE):
    with open(COVER_FILE, "r", encoding="utf-8") as f: COVERS = json.load(f)
else: COVERS = {}
if os.path.exists(BOOKS_FILE):
    with open(BOOKS_FILE, "r", encoding="utf-8") as f: BOOKS = json.load(f)
else: BOOKS = {}

PENDING = {}
LAST_PDF = {"id": None, "time": 0}

def clean(text):
    text = unicodedata.normalize("NFC", text).strip().lower()
    text = " ".join(text.split())
    if text.endswith(".pdf"): text = text[:-4]
    return text

def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f: json.dump(FILES, f, ensure_ascii=False, indent=2)
    with open(COVER_FILE, "w", encoding="utf-8") as f: json.dump(COVERS, f, ensure_ascii=False, indent=2)
    with open(BOOKS_FILE, "w", encoding="utf-8") as f: json.dump(BOOKS, f, ensure_ascii=False, indent=2)

async def post_to_update_channel(app, pdf_id):
    await asyncio.sleep(10)
    info = PENDING.get(pdf_id)
    if not info or info.get("posted"): return
    info["posted"] = True
    try:
        update_text = f"📚 𝐍𝐄𝐖 𝐁𝐎𝐎𝐊 𝐀𝐃𝐃𝐄𝐃! 📚\n\n📖 {info['display_name']}\n\n{info['description']}"
        if info.get("cover_file_id"):
            await app.bot.send_photo(chat_id=UPDATE_CHANNEL_ID, photo=info["cover_file_id"], caption=update_text)
            await app.bot.send_document(chat_id=UPDATE_CHANNEL_ID, document=info["pdf_file_id"], filename=info["file_name"])
        else:
            await app.bot.send_document(chat_id=UPDATE_CHANNEL_ID, document=info["pdf_file_id"], caption=update_text, filename=info["file_name"])
    except Exception as e: print(f"Update Channel failed: {e}")

async def auto_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    post = update.channel_post
    if not post: return
    if post.photo and not post.document:
        photo_file_id = post.photo[-1].file_id
        if LAST_PDF["id"] and time.time() - LAST_PDF["time"] < 60:
            pdf_id = LAST_PDF["id"]
            if pdf_id in PENDING:
                PENDING[pdf_id]["cover_file_id"] = photo_file_id
                COVERS[str(pdf_id)] = post.message_id
                save_data()
                return
        context.bot_data["pending_cover"] = {"id": post.message_id, "file_id": photo_file_id, "time": time.time(), "caption": post.caption or ""}
        return
    if post.document:
        raw_file = clean(post.document.file_name)
        display_name = raw_file.split(" - ")[0].strip() if " - " in raw_file else raw_file
        BOOKS[str(post.message_id)] = display_name
        names = [raw_file, display_name]
        pending_cover = context.bot_data.get("pending_cover")
        cover_file_id = None
        cover_msg_id = None
        if pending_cover and time.time() - pending_cover["time"] < 60:
            cover_file_id = pending_cover["file_id"]
            cover_msg_id = pending_cover["id"]
        caption_text = post.caption or (pending_cover["caption"] if pending_cover else "") or ""
        description = ""
        if caption_text:
            for line in caption_text.split("\n"):
                line = line.strip()
                if not line or line.startswith("#"): continue
                if not description: description = line
            caption_clean = caption_text.replace("#", "")
            for line in caption_clean.split("\n"):
                for piece in line.split(","):
                    piece = clean(piece)
                    if piece:
                        names.append(piece)
                        if " " in piece and all(ord(c) < 128 for c in piece): names.append(piece.split()[0])
        if clean(description) == clean(display_name): description = ""
        if not description: description = "අලුත් පොතක් අපේ පුස්තකාලයට එකතු වුණා! 📚"
        for name in set(names):
            if name: FILES[name] = post.message_id
        if cover_msg_id: COVERS[str(post.message_id)] = cover_msg_id
        save_data()
        PENDING[post.message_id] = {"pdf_file_id": post.document.file_id, "cover_file_id": cover_file_id, "display_name": display_name, "description": description, "file_name": post.document.file_name, "posted": False}
        LAST_PDF["id"] = post.message_id
        LAST_PDF["time"] = time.time()
        context.bot_data["pending_cover"] = None
        asyncio.create_task(post_to_update_channel(context.application, post.message_id))

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📚 Pusthakala වෙත සාදරයෙන් පිළිගනිමු!\n\nපොතේ නම එවන්න - Ex: Jamila / මතක බණ\nහොයන්න - find harry\nසියල්ල බලන්න - /books")

async def list_books(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not BOOKS:
        await update.message.reply_text("Library is empty.")
        return
    text = "📚 All Books:\n\n" + "\n".join([f"• {n}" for n in sorted(set(BOOKS.values()))])
    await update.message.reply_text(text)

async def handle_get_book(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer("Sending PDF... 📤")
    msg_id = int(query.data.replace("get:", ""))
    try:
        await context.bot.copy_message(chat_id=query.message.chat_id, from_chat_id=CHANNEL_ID, message_id=msg_id)
    except:
        await query.edit_message_text("Sorry, file not found. Admin ට කියන්න.")

async def handle_request_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    book = query.data.replace("req:", "")
    user = query.from_user
    username = f"@{user.username}" if user.username else user.first_name
    await query.edit_message_text(f"✅ ඔයාගේ Request එක Admin ට යැව්වා! 🥰\n\n📖 පොත: {book}\n\nඅපි බලලා පොත තිබ්බොත් ඉක්මනටම අප්ඩේට් කරන්නම් 😇❤️")
    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text=f"📩 අලුත් Book Request එකක්!\n\n📖 පොත: {book}\n👤 User: {username} ({user.first_name})")
    except Exception as e: print(f"Admin DM failed: {e}")

async def welcome_new_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for member in update.message.new_chat_members:
        if member.is_bot: continue
        name = member.first_name
        keyboard = [[InlineKeyboardButton("📢 PDF පුස්තකාලය Updates", url=UPDATES_LINK)], [InlineKeyboardButton("💬 පුස්තකාල Chat Group", url=CHAT_GROUP_LINK)]]
        await update.message.reply_text(f"හෙලෝ {name} 🙋‍♂️❤️\n\nආයුබෝවන්! අපේ **PDF පුස්තකාලයට** ඔයාව සාදරයෙන් පිළිගන්නවා! 📚✨\n\nදැන් ඔයාට අවශ්‍ය ඕනෑම පොතක PDF එකක් අපේ පුස්තකාලයෙන් ඉල්ලගන්න පුළුවන්. 😍\n\n📖 **පොතක් හොයාගන්නේ කොහොමද?**\n\n1️⃣ ඔයාට අවශ්‍ය පොතේ නම Group එකට Type කරලා Send කරන්න.\n\n2️⃣ මුලින්ම පොතේ නම සිංහලෙන් Search කරන්න.\n\n3️⃣ සිංහලෙන් පොත හොයාගන්න බැරි වුණොත් English නමෙන් Search කරන්න.\n\n👇 **පහළ Buttons ටිකත් බලන්න:**\n\n📢 **PDF පුස්තකාලය Updates** - අලුත් පොත්, අලුත් Updates දැනගන්න Join වෙන්න\n\n💬 **පුස්තකාල Chat Group** - අනිත් අය එක්ක කතා කරන්න, පොත් ගැන අහන්න Join වෙන්න", reply_markup=InlineKeyboardMarkup(keyboard))

def find_books(query):
    query = clean(query)
    words = query.split()
    search_word = words[0] if len(words) > 1 and all(ord(c) < 128 for c in query) else query
    seen_ids = set()
    results = []
    for name, msg_id in FILES.items():
        pdf_id = msg_id.get("pdf") if isinstance(msg_id, dict) else msg_id
        if search_word in name and pdf_id not in seen_ids:
            seen_ids.add(pdf_id)
            display = BOOKS.get(str(pdf_id), name)
            results.append((display, pdf_id))
    return search_word, results

async def show_results(message, query, results):
    keyboard = []
    for display_name, msg_id in results[:10]:
        keyboard.append([InlineKeyboardButton(f"📚 {display_name}", callback_data=f"get:{msg_id}")])
    keyboard.append([InlineKeyboardButton("🙋 ඇඩ්මින්ට කියන්න", callback_data=f"req:{query}")])
    text = f"📚 {query} ද ඔයා හොයන්නෙ ?\nබලන්න පල්ලෙහා List එකේ තියෙනවද කියලා 😇\n\nඔයා හොයන PDF එක නැත්නම් 🙋 ඇඩ්මින්ට කියන්න button ඔබන්න\nපොත තිබ්බොත් ඇඩ්මින් අප්ඩේට් කරයි."
    await message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = update.message.text
    text = clean(raw)
    if text.startswith("find ") or text.startswith("search "):
        text = text.replace("find ", "").replace("search ", "").strip()
    search_word, results = find_books(text)
    if results:
        await show_results(update.message, text, results)
        return
    keyboard = [[InlineKeyboardButton("🙋 ඇඩ්මින්ට කියන්න", callback_data=f"req:{text}")]]
    await update.message.reply_text(f"🙇 අනේ ඔයා හොයන PDF එක හම්බ වුණේ නෑ නේ\n\n🔍 Searched: \"{raw}\"\n\nඔයා පොතේ නම Type කරා හරිද කියලා ආයෙමත් චෙක් කරලා බලන්න. 🥺\n\n👇 නැත්තම් Admin ට දන්වන්න:", reply_markup=InlineKeyboardMarkup(keyboard))

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("books", list_books))
    app.add_handler(MessageHandler(filters.UpdateType.CHANNEL_POST, auto_save))
    app.add_handler(CallbackQueryHandler(handle_get_book, pattern="^get:"))
    app.add_handler(CallbackQueryHandler(handle_request_button, pattern="^req:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new_member))
    print("Bot running on Render...")
    app.run_polling()

if __name__ == '__main__':
    main()
