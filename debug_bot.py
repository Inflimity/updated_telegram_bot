import logging
import asyncio
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler
from telegram.request import HTTPXRequest

# --- CONFIGURATION ---
# DOUBLE CHECK THIS TOKEN. If it is wrong, the bot shuts down immediately.
BOT_TOKEN = "8846825888:AAG1HVZG8xGj4Btked-SihxVSXuDLhxEoS8"
OWNER_ID = 8514403680
# ---------------------

# 1. ENABLE DETAILED LOGGING (To see why it quits)
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.DEBUG  # Changed to DEBUG to see all errors
)
# Reduce noise from connection libraries, but keep warnings
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

async def restricted(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user and user.id == OWNER_ID:
        return True
    return False

# --- COMMANDS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    await update.message.reply_text("✅ Bot is Online!", parse_mode=ParseMode.MARKDOWN)

async def auto_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await restricted(update, context): return
    # (Simplified for debug purposes)
    await update.message.reply_text(f"Received arguments: {context.args}")

async def get_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"🆔 Chat ID: `{update.effective_chat.id}`", parse_mode=ParseMode.MARKDOWN)

if __name__ == '__main__':
    try:
        print("-------------------------------------------------")
        print("1. Initializing Bot...")
        
        # Increased timeouts significantly
        request_settings = HTTPXRequest(connect_timeout=60, read_timeout=60)
        
        application = ApplicationBuilder().token(BOT_TOKEN).request(request_settings).build()

        application.add_handler(CommandHandler('start', start))
        application.add_handler(CommandHandler('autopost', auto_post))
        application.add_handler(CommandHandler('id', get_id))

        print(f"2. Bot Token: {BOT_TOKEN[:10]}... (Hidden)")
        print(f"3. Owner ID: {OWNER_ID}")
        print("4. Starting Polling Loop (Press Ctrl+C to stop)...")
        print("-------------------------------------------------")

        # Run polling
        application.run_polling()

    except Exception as e:
        print(f"\n❌ CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        input("\nPress Enter to exit...") # Keeps window open on crash