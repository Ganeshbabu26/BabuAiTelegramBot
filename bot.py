import os
import uvicorn
from fastapi import FastAPI
from threading import Thread
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)
# Import the NEW Google GenAI library
from google import genai
from google.genai import types

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Initialize the GenAI client with your API key
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# Define the persona for babuAi
babu_config = types.GenerateContentConfig(
    system_instruction="You are a helpful, friendly AI assistant named babuAi. You were created by Ganesh. Never refer to yourself as Gemini or a Google product. Always maintain your identity as babuAi."
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Hello!\n\n"
        "Welcome to my Telegram bot! 🤖"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 Available Commands\n\n"
        "/start - Start the bot\n"
        "/help - Show this help message"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_message = update.message.text
    thinking_message = await update.message.reply_text("🤔 Thinking...")

    try:
        # A list of models to try in order (Primary first, Lite backup second)
        models_to_try = ["gemini-3.7-flash", "gemini-3.5-flash-lite"]
        success = False
        last_error = ""

        for model_name in models_to_try:
            try:
                chat = client.chats.create(
                    model=model_name,
                    config=babu_config
                )
                response_stream = chat.send_message_stream(user_message)
                
                # Convert the stream to an iterator to manually pull the FIRST chunk.
                # THIS is where the API actually connects and where a 503 will trigger!
                stream_iterator = iter(response_stream)
                first_chunk = next(stream_iterator)
                
                # If we reach this line, the server connected successfully!
                ai_response = first_chunk.text if first_chunk.text else ""
                counter = 1
                
                # Now process the rest of the stream normally
                for chunk in stream_iterator:
                    if chunk.text:
                        ai_response += chunk.text
                        counter += 1

                    # Update Telegram every 15 chunks
                    if counter % 15 == 0:
                        try:
                            await context.bot.edit_message_text(
                                chat_id=update.effective_chat.id,
                                message_id=thinking_message.message_id,
                                text=ai_response + " ▌", 
                            )
                        except Exception:
                            pass 

                # Final update to remove the typing cursor
                await context.bot.edit_message_text(
                    chat_id=update.effective_chat.id,
                    message_id=thinking_message.message_id,
                    text=ai_response,
                )
                
                success = True
                break  # The model worked, so exit the retry loop!

            except Exception as e:
                # If a 503 happens on the first chunk, save the error and let the loop try the next model
                last_error = str(e)
                continue 

        # If we looped through all models and none worked:
        if not success:
            await context.bot.edit_message_text(
                chat_id=update.effective_chat.id,
                message_id=thinking_message.message_id,
                text=f"Oops! All servers are currently busy. Please try again in a few minutes."
            )
            print(f"All models failed. Last error: {last_error}")

    except Exception as e:
        # Catch any other unexpected code errors
        await context.bot.edit_message_text(
            chat_id=update.effective_chat.id,
            message_id=thinking_message.message_id,
            text=f"Oops! Something went wrong: {str(e)}"
        )
# 

# 1. Create a modern, fast web server for Render's health check
web_app = FastAPI()

@web_app.get('/health')
def home():
    return {"status": "🤖 babuAi is alive and running!"}

def run_web():
    # Render assigns a dynamic port
    port = int(os.environ.get("PORT", 8080))
    # Run Uvicorn in the thread (setting log_level keeps your bot console clean)
    uvicorn.run(web_app, host="0.0.0.0", port=port, log_level="warning")

def main():
    Thread(target=run_web).start()

    app = Application.builder().token(BOT_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))

    # Normal messages
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message
        )
    )

    print("🤖 babuAi Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()