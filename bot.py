import os
import logging
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

MAX_POLLS = 50

# chat_id -> {"admin_id": int, "branding_mode": bool, "polls": list}
sessions = {}


def get_session(chat_id: int) -> dict:
    if chat_id not in sessions:
        sessions[chat_id] = {
            "admin_id": None,
            "branding_mode": False,
            "polls": [],
        }
    return sessions[chat_id]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Namaste! 👋\n\n"
        "Is bot ka use karne ke liye:\n"
        "1. Admin /branding send kare — branding mode shuru hoga\n"
        "2. Uske baad quiz polls send karo (max 50)\n"
        "3. /convert send karo — bot saare polls wapas bhejega "
        "with 【@DrQuizRobot】 question ke end mein, anonymous mode mein"
    )


async def branding_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    session = get_session(chat_id)

    if session["admin_id"] is None:
        session["admin_id"] = user_id

    if session["admin_id"] != user_id:
        await update.message.reply_text(
            "❌ Sirf admin is command ka use kar sakta hai."
        )
        return

    session["branding_mode"] = True
    session["polls"] = []
    await update.message.reply_text(
        "✅ Branding mode ON!\n\n"
        f"Ab mujhe quiz polls bhejo (maximum {MAX_POLLS}).\n"
        "Jab sab polls bhej do, /convert likho."
    )


async def convert_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    session = get_session(chat_id)

    if session["admin_id"] != user_id:
        await update.message.reply_text(
            "❌ Sirf admin is command ka use kar sakta hai."
        )
        return

    if not session["branding_mode"]:
        await update.message.reply_text(
            "⚠️ Pehle /branding command use karo aur polls bhejo."
        )
        return

    polls = session["polls"]
    if not polls:
        await update.message.reply_text(
            "⚠️ Koi poll nahi mila. Pehle /branding send karo aur phir quiz polls bhejo."
        )
        return

    session["branding_mode"] = False

    await update.message.reply_text(
        f"✅ {len(polls)} poll(s) mil gaye! Ab branded polls bhej raha hoon... 🚀"
    )

    for i, poll_data in enumerate(polls, 1):
        branded_question = poll_data["question"] + "\n【@DrQuizRobot】"

        options = poll_data["options"]
        if len(branded_question) > 300:
            branded_question = branded_question[:297] + "…"

        try:
            await context.bot.send_poll(
                chat_id=chat_id,
                question=branded_question,
                options=options,
                type="quiz",
                correct_option_id=poll_data["correct_option_id"],
                is_anonymous=True,
                explanation=poll_data.get("explanation", None),
            )
        except Exception as e:
            logger.error(f"Poll {i} bhejne mein error: {e}")
            await update.message.reply_text(
                f"⚠️ Poll #{i} bhejne mein error aaya: {e}"
            )

    session["polls"] = []
    await update.message.reply_text("🎉 Sab polls successfully bhej diye!")


async def handle_poll(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    session = get_session(chat_id)

    if not session["branding_mode"]:
        return

    message = update.message
    if message is None:
        return

    poll = message.poll
    if poll is None:
        return

    if poll.type != "quiz":
        await message.reply_text(
            "⚠️ Yeh quiz poll nahi hai! Sirf quiz type polls hi bhejo "
            "(jinmein ek sahi jawab hota hai)."
        )
        return

    if len(session["polls"]) >= MAX_POLLS:
        await message.reply_text(
            f"⚠️ Maximum {MAX_POLLS} polls ki limit aa gayi. "
            "Ab /convert send karo."
        )
        return

    poll_data = {
        "question": poll.question,
        "options": [opt.text for opt in poll.options],
        "correct_option_id": poll.correct_option_id,
        "explanation": poll.explanation if poll.explanation else None,
    }

    session["polls"].append(poll_data)
    count = len(session["polls"])
    remaining = MAX_POLLS - count

    await message.reply_text(
        f"✅ Poll #{count} save ho gaya!\n"
        f"📊 Total: {count}/{MAX_POLLS} polls\n"
        + (f"🔢 {remaining} aur bhej sakte ho." if remaining > 0 else "⚠️ Limit full! Ab /convert bhejo.")
    )


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable set nahi hai!")

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("branding", branding_command))
    app.add_handler(CommandHandler("convert", convert_command))
    app.add_handler(MessageHandler(filters.POLL, handle_poll))

    logger.info("Bot shuru ho raha hai...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
