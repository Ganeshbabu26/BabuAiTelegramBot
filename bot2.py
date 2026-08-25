import os
import time
import uvicorn

from threading import Thread
from dotenv import load_dotenv
from fastapi import FastAPI

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

from google import genai
from google.genai import types


# ============================================================
# LOAD ENVIRONMENT VARIABLES
# ============================================================

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
CUSTOM_INSTRUCTIONS=os.getenv("CUSTOM_INSTRUCTIONS")

# ============================================================
# VALIDATE ENVIRONMENT VARIABLES
# ============================================================

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is missing from environment variables.")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY is missing from environment variables.")

if not CUSTOM_INSTRUCTIONS:
    raise ValueError("CUSTOM_INSTRUCTIONS is missing !!")
# ============================================================
# GEMINI CLIENT
# ============================================================

client = genai.Client(
    api_key=GEMINI_API_KEY
)


# ============================================================
# GEMINI MODEL
# ============================================================

MODEL_NAME = "gemini-3.5-flash-lite"


# ============================================================
# BABUAI CONFIGURATION
# ============================================================

babu_config = types.GenerateContentConfig(
    system_instruction=CUSTOM_INSTRUCTIONS
)


# ============================================================
# /start COMMAND
# ============================================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    await update.message.reply_text(
        "👋 Hello!\n\n"
        "Welcome to babuAi! 🤖\n\n"
        "I am your AI assistant. "
        "Send me any message and I will try to help you."
    )


# ============================================================
# /help COMMAND
# ============================================================

async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    await update.message.reply_text(
        "🤖 babuAi Commands\n\n"
        "/start - Start the bot\n"
        "/help - Show available commands\n\n"
        "You can also simply send me a message."
    )


# ============================================================
# HANDLE USER MESSAGE
# ============================================================

async def handle_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user_message = update.message.text

    if not user_message:
        return


    # ========================================================
    # SEND THINKING MESSAGE
    # ========================================================

    thinking_message = await update.message.reply_text(
        "🤔 Thinking..."
    )


    try:

        print("\n" + "=" * 60)
        print("📩 NEW MESSAGE")
        print("=" * 60)
        print(f"User: {user_message}")
        print(f"Model: {MODEL_NAME}")


        # ====================================================
        # START GEMINI STREAM
        # ====================================================

        response_stream = client.models.generate_content_stream(
            model=MODEL_NAME,
            contents=user_message,
            config=babu_config
        )


        ai_response = ""

        # Last Telegram update time
        last_update_time = time.monotonic()


        # ====================================================
        # READ GEMINI STREAM
        # ====================================================

        for chunk in response_stream:

            if chunk.text:

                ai_response += chunk.text


            # =================================================
            # UPDATE TELEGRAM EVERY ~0.8 SECONDS
            # =================================================

            current_time = time.monotonic()

            if (
                current_time - last_update_time >= 0.8
                and ai_response.strip()
            ):

                try:

                    await context.bot.edit_message_text(
                        chat_id=update.effective_chat.id,
                        message_id=thinking_message.message_id,
                        text=ai_response + " ▌"
                    )

                except Exception:
                    pass

                last_update_time = current_time


        # ====================================================
        # CHECK EMPTY RESPONSE
        # ====================================================

        if not ai_response.strip():

            raise Exception(
                "Gemini returned an empty response."
            )


        # ====================================================
        # FINAL RESPONSE
        # ====================================================

        await context.bot.edit_message_text(
            chat_id=update.effective_chat.id,
            message_id=thinking_message.message_id,
            text=ai_response
        )


        print("✅ Response completed")
        print("=" * 60)


    # ========================================================
    # ERROR HANDLING
    # ========================================================

    except Exception as e:

        print("\n" + "=" * 60)
        print("❌ GEMINI ERROR")
        print("=" * 60)
        print(str(e))
        print("=" * 60)


        try:

            await context.bot.edit_message_text(
                chat_id=update.effective_chat.id,
                message_id=thinking_message.message_id,
                text=(
                    "⚠️ Sorry, I couldn't process your request "
                    "right now.\n\n"
                    "Please try again."
                )
            )

        except Exception:

            pass


# ============================================================
# FASTAPI SERVER
# ============================================================

web_app = FastAPI()


# ============================================================
# HEALTH CHECK
# ============================================================

@web_app.get("/health")
def health_check():

    return {
        "status": "🤖 babuAi is alive and running!"
    }


# ============================================================
# RUN FASTAPI
# ============================================================

def run_web():

    port = int(
        os.environ.get(
            "PORT",
            8080
        )
    )

    uvicorn.run(
        web_app,
        host="0.0.0.0",
        port=port,
        log_level="warning"
    )


# ============================================================
# MAIN
# ============================================================

def main():

    # ========================================================
    # START FASTAPI IN BACKGROUND
    # ========================================================

    web_thread = Thread(
        target=run_web,
        daemon=True
    )

    web_thread.start()


    # ========================================================
    # CREATE TELEGRAM APPLICATION
    # ========================================================

    app = (
        Application
        .builder()
        .token(BOT_TOKEN)
        .build()
    )


    # ========================================================
    # COMMAND HANDLERS
    # ========================================================

    app.add_handler(
        CommandHandler(
            "start",
            start
        )
    )

    app.add_handler(
        CommandHandler(
            "help",
            help_command
        )
    )


    # ========================================================
    # MESSAGE HANDLER
    # ========================================================

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message
        )
    )


    # ========================================================
    # START BOT
    # ========================================================

    print("\n" + "=" * 60)
    print("🤖 BABUAI TELEGRAM BOT")
    print("=" * 60)
    print(f"🧠 Model: {MODEL_NAME}")
    print("🚀 Bot is running...")
    print("🌐 FastAPI health server is running...")
    print("=" * 60 + "\n")


    app.run_polling()


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()