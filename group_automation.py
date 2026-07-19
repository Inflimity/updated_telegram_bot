import logging
import asyncio
import os
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
from telegram.request import HTTPXRequest

# ==========================================
#               CONFIGURATION
# ==========================================
# Replace with your actual Token and ID
BOT_TOKEN = "8846825888:AAG1HVZG8xGj4Btked-SihxVSXuDLhxEoS8"
OWNER_ID = 8514403680
# ==========================================

# Global Dictionaries
LAST_POST_HISTORY = {}   # Stores last message ID to delete it later
ACTIVE_LOOPS = {}        # Tracks which chats have an active loop running

# Setup Logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)

# --- FOLDER SETUP ---
def setup_local_folders():
    if not os.path.exists("photos"):
        os.makedirs("photos")
        print("📁 Created 'photos' folder. Put 1.jpg, 2.jpg here.")
    
    if not os.path.exists("caption.txt"):
        with open("caption.txt", "w", encoding="utf-8") as f:
            f.write("Caption for Image 1\nCaption for Image 2")
        print("📄 Created 'caption.txt'. Add one caption per line.")

# --- SECURITY ---
async def restricted(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user and user.id == OWNER_ID:
        return True
    return False

# --- TIME PARSER ---
def parse_time(time_str):
    if not time_str or not time_str[:-1].isdigit(): return 0
    unit = time_str[-1].lower()
    value = int(time_str[:-1])
    if unit == 's': return value
    if unit == 'm': return value * 60
    if unit == 'h': return value * 3600
    return 0

# ==========================================
#        UPDATED DASHBOARD (/start)
# ==========================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    await update.message.reply_text(
        "🤖 **Pro Bot Manager - Master Dashboard**\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        
        "📂 **1️⃣ COMMAND: /localpost (Looping)**\n"
        "**Usage:** `/localpost <Time> <ChatID>`\n"
        "**What it does:**\n"
        "• Picks `1.jpg` -> `2.jpg` -> `1.jpg` (Loops forever)\n"
        "• Picks Line 1 -> Line 2 from `caption.txt`\n"
        "• Pins the new post\n"
        "• Deletes the previous bot post\n"
        "• Supports Timer (0s = Instant, 1h = Delay)\n"
        "*(Ensure photos are in `photos/` folder)*\n"
        "🛑 **Stop:** `/stoploop <ChatID>`\n\n"

        "🔥 **2️⃣ COMMAND: /autopost (One-Off)**\n"
        "**Usage:** `/autopost <Time> <ChatID> <Text>`\n"
        "**What it does:**\n"
        "• Allows you to upload a specific photo manually.\n"
        "• Reply to an image with this command to send it.\n"
        "• Auto-Pins and Auto-Deletes old post.\n\n"
        
        "📡 **3️⃣ REMOTE TOOLS**\n"
        "• `/send <ID> <Text>`\n"
        "   → Send a simple message to any channel.\n"
        "• `/pic <ID>` (Reply to img)\n"
        "   → Forward an image to any channel.\n"
        "• `/pin <ID> <Text>`\n"
        "   → Send text and pin it (No auto-delete).\n\n"
        
        "🛡 **4️⃣ GROUP ADMIN (Inside Group)**\n"
        "• `/pin` (Reply to msg) → Pin it.\n"
        "• `/unpin` (Reply to msg) → Unpin it.\n"
        "• `/del` (Reply to msg) → Delete it.\n"
        "• `/id` → Get the numeric ID of the group.",
        parse_mode=ParseMode.MARKDOWN
    )

# ==========================================
#       CONTINUOUS LOOP ENGINE
# ==========================================
async def local_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return

    if len(context.args) < 2:
        await update.message.reply_text("⚠ Usage: `/localpost <Time> <ChatID>`")
        return

    time_str = context.args[0]
    target_chat_id = context.args[1]
    delay = parse_time(time_str)

    if delay <= 0:
        await update.message.reply_text("❌ Please provide valid time (e.g., 10s, 1m).")
        return

    if ACTIVE_LOOPS.get(target_chat_id, False):
        await update.message.reply_text(f"⚠ Loop already running! Type `/stoploop {target_chat_id}` first.")
        return

    # Start Loop
    ACTIVE_LOOPS[target_chat_id] = True
    await update.message.reply_text(f"✅ **Loop Started!** Posting to `{target_chat_id}` every **{time_str}**.")
    
    # Run background task
    asyncio.create_task(run_looping_task(context.bot, target_chat_id, delay, update.effective_chat.id))

async def run_looping_task(bot, target_chat_id, delay, owner_chat_id):
    """Cycle through images and captions forever."""
    current_index = 0

    while ACTIVE_LOOPS.get(target_chat_id, False):
        try:
            # 1. SCAN FOLDER
            all_files = os.listdir("photos")
            image_files = []
            for f in all_files:
                if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                    name_part = os.path.splitext(f)[0]
                    if name_part.isdigit():
                        image_files.append((int(name_part), f))
            
            image_files.sort(key=lambda x: x[0])

            if not image_files:
                await bot.send_message(chat_id=owner_chat_id, text="❌ Loop Stopped: No numbered images found.")
                ACTIVE_LOOPS[target_chat_id] = False
                break

            # 2. SELECT IMAGE & CAPTION
            img_idx = current_index % len(image_files)
            next_image_name = image_files[img_idx][1]
            image_path = os.path.join("photos", next_image_name)

            try:
                with open("caption.txt", "r", encoding="utf-8") as f:
                    lines = [line.strip() for line in f.readlines() if line.strip()]
                caption_text = lines[current_index % len(lines)] if lines else ""
            except:
                caption_text = ""

            # 3. DELETE OLD POST
            if target_chat_id in LAST_POST_HISTORY:
                try: await bot.delete_message(chat_id=target_chat_id, message_id=LAST_POST_HISTORY[target_chat_id])
                except: pass

            # 4. SEND NEW POST
            with open(image_path, 'rb') as photo_file:
                sent_msg = await bot.send_photo(chat_id=target_chat_id, photo=photo_file, caption=caption_text)
            
            # 5. PIN & SAVE
            await bot.pin_chat_message(chat_id=target_chat_id, message_id=sent_msg.message_id)
            LAST_POST_HISTORY[target_chat_id] = sent_msg.message_id

            current_index += 1

        except Exception as e:
            await bot.send_message(chat_id=owner_chat_id, text=f"❌ Error in loop: {e}")

        # 6. WAIT INTERVAL
        for _ in range(delay):
            if not ACTIVE_LOOPS.get(target_chat_id, False): break
            await asyncio.sleep(1)

async def stop_loop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    if not context.args:
        await update.message.reply_text("⚠ Usage: `/stoploop <ChatID>`")
        return
    
    chat_id = context.args[0]
    if ACTIVE_LOOPS.get(chat_id, False):
        ACTIVE_LOOPS[chat_id] = False
        await update.message.reply_text(f"🛑 Loop stopped for `{chat_id}`.")
    else:
        await update.message.reply_text(f"⚠ No loop running for `{chat_id}`.")

# ==========================================
#       MANUAL / REMOTE COMMANDS
# ==========================================
async def auto_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    if len(context.args) < 2:
        await update.message.reply_text("⚠ Usage: `/autopost <0s/1m> <ChatID> <Text>`")
        return
    
    time_str, target_chat_id = context.args[0], context.args[1]
    caption_text = ' '.join(context.args[2:])
    delay = parse_time(time_str)
    
    if delay > 0:
        await update.message.reply_text(f"⏳ Scheduled in {time_str}...")
        await asyncio.sleep(delay)

    if target_chat_id in LAST_POST_HISTORY:
        try: await context.bot.delete_message(chat_id=target_chat_id, message_id=LAST_POST_HISTORY[target_chat_id])
        except: pass

    try:
        if update.message.reply_to_message and update.message.reply_to_message.photo:
            photo_file = update.message.reply_to_message.photo[-1].file_id
            sent_msg = await context.bot.send_photo(chat_id=target_chat_id, photo=photo_file, caption=caption_text)
        else:
            if not caption_text: return
            sent_msg = await context.bot.send_message(chat_id=target_chat_id, text=caption_text)

        await context.bot.pin_chat_message(chat_id=target_chat_id, message_id=sent_msg.message_id)
        LAST_POST_HISTORY[target_chat_id] = sent_msg.message_id
        if delay == 0: await update.message.reply_text("✅ Posted & Pinned.")
    except Exception as e: await update.message.reply_text(f"❌ Error: {e}")

async def send_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    if not context.args: return
    chat_id = context.args[0] if context.args[0].startswith("-100") else update.effective_chat.id
    text = ' '.join(context.args[1:]) if context.args[0].startswith("-100") else ' '.join(context.args)
    try: await context.bot.send_message(chat_id=chat_id, text=text)
    except Exception as e: await update.message.reply_text(f"❌ {e}")

async def send_pic(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    if not update.message.reply_to_message or not update.message.reply_to_message.photo: return
    chat_id = context.args[0] if context.args and context.args[0].startswith("-100") else update.effective_chat.id
    try: await context.bot.send_photo(chat_id=chat_id, photo=update.message.reply_to_message.photo[-1].file_id)
    except Exception as e: await update.message.reply_text(f"❌ {e}")

async def pin_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    if update.effective_chat.type != "private" and update.message.reply_to_message:
        try: await context.bot.pin_chat_message(chat_id=update.effective_chat.id, message_id=update.message.reply_to_message.message_id)
        except: pass

async def unpin_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    try: await context.bot.unpin_chat_message(chat_id=update.effective_chat.id)
    except: pass

async def delete_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    try:
        await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=update.message.message_id)
        if update.message.reply_to_message: await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=update.message.reply_to_message.message_id)
    except: pass

async def get_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    await update.message.reply_text(f"🆔 Chat ID: `{update.effective_chat.id}`", parse_mode=ParseMode.MARKDOWN)

async def delete_service_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Deletes the 'Bot pinned a message' system text."""
    try:
        await update.message.delete()
    except:
        pass

if __name__ == '__main__':
    setup_local_folders()
    request_settings = HTTPXRequest(connect_timeout=60, read_timeout=60)
    application = ApplicationBuilder().token(BOT_TOKEN).request(request_settings).build()

    # Handlers
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('localpost', local_post))
    application.add_handler(CommandHandler('stoploop', stop_loop))
    application.add_handler(CommandHandler('autopost', auto_post))
    application.add_handler(CommandHandler('send', send_text))
    application.add_handler(CommandHandler('pic', send_pic))
    application.add_handler(CommandHandler('pin', pin_message))
    application.add_handler(CommandHandler('unpin', unpin_message))
    application.add_handler(CommandHandler('del', delete_message))
    application.add_handler(CommandHandler('id', get_id))
    
    # Catch and delete "Bot pinned a message" notifications
    application.add_handler(MessageHandler(filters.StatusUpdate.PINNED_MESSAGE, delete_service_message))

    print(f"✅ Bot Started for Owner: {OWNER_ID}")
    print("Press Ctrl+C to stop.")
    application.run_polling()