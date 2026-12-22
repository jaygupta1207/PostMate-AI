
import os
import asyncio
import logging

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

from telegram.request import HTTPXRequest

from ai_writer import generate_linkedin_post

from linkedin import (
    create_linkedin_draft,
    create_linkedin_scheduled_post,
    create_linkedin_publish_now
)

from routine import (
    save_routine,
    load_routine,
    delete_routine,
    get_next_slot,
    format_next_slot
)


# ---------------- LOGGING ----------------

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)


# ---------------- HELPER FUNCTIONS ----------------

def extract_linkedin_post(text):
    marker = "LINKEDIN POST:"

    if marker in text:
        return text.split(marker, 1)[1].strip()

    return text.strip()


def clear_pending_post(context):
    context.user_data.pop("pending_post", None)
    context.user_data.pop("pending_image", None)
    context.user_data.pop("pending_mime_type", None)
    context.user_data.pop("awaiting_schedule", None)


def get_approval_keyboard():

    keyboard = [
        [
            InlineKeyboardButton(
                "🚀 Publish Now",
                callback_data="publish_now"
            )
        ],
        [
            InlineKeyboardButton(
                "✅ Approve (Save Draft)",
                callback_data="approve"
            ),
            InlineKeyboardButton(
                "📅 Schedule",
                callback_data="schedule"
            )
        ],
        [
            InlineKeyboardButton(
                "🔁 Weekly Routine",
                callback_data="weekly"
            ),
            InlineKeyboardButton(
                "❌ Reject",
                callback_data="reject"
            )
        ]
    ]

    return InlineKeyboardMarkup(keyboard)


# ---------------- START ----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    context.user_data.clear()

    await update.message.reply_text(
        "Hii! Welcome to PostMate AI 🤖\n\n"
        "Mujhe apna LinkedIn post idea ya certificate image bhejo.\n\n"
        "Available commands:\n"
        "/routine - Weekly routine set/change\n"
        "/myroutine - Current routine check\n"
        "/deleteroutine - Weekly routine delete\n"
        "/help - Help"
    )


# ---------------- HELP ----------------

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    await update.message.reply_text(
        "PostMate AI Help 🤖\n\n"
        "1. Text ya image + caption bhejo.\n"
        "2. AI LinkedIn post generate karega.\n"
        "3. Publish Now, Approve, Schedule, "
        "Weekly Routine ya Reject choose karo.\n\n"
        "Commands:\n"
        "/routine\n"
        "/myroutine\n"
        "/deleteroutine"
    )


# ---------------- WEEKLY ROUTINE ----------------

async def routine_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    context.user_data["awaiting_routine"] = True
    context.user_data["awaiting_schedule"] = False

    await update.message.reply_text(
        "📅 Apni weekly routine bhejo.\n\n"
        "Har line mein day aur time likho:\n\n"
        "Monday 10:00\n"
        "Wednesday 15:00\n"
        "Friday 19:00\n\n"
        "Purani routine automatically replace ho jayegi.\n"
        "Time format: 24-hour (HH:MM)"
    )


async def myroutine_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    slots = load_routine()

    if not slots:
        await update.message.reply_text(
            "Abhi koi weekly routine set nahi hai.\n"
            "/routine se set kar sakte ho."
        )
        return

    message = "📅 Tumhari Weekly Routine:\n\n"

    for slot in slots:
        message += f"• {slot['day']} - {slot['time']} IST\n"

    message += (
        "\nNext available slot:\n"
        f"{format_next_slot()}"
    )

    await update.message.reply_text(message)


async def deleteroutine_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    slots = load_routine()

    if not slots:
        await update.message.reply_text(
            "Abhi koi weekly routine set nahi hai."
        )
        return

    keyboard = [
        [
            InlineKeyboardButton(
                "✅ Yes, Delete",
                callback_data="confirm_delete_routine"
            )
        ],
        [
            InlineKeyboardButton(
                "❌ Cancel",
                callback_data="cancel_delete_routine"
            )
        ]
    ]

    await update.message.reply_text(
        "⚠️ Kya tum sure ho ki weekly routine delete karni hai?\n\n"
        "Ye action tumhari saved weekly routine ko delete kar dega.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ---------------- GENERATE LINKEDIN POST ----------------

async def create_post(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    idea,
    image_bytes=None,
    mime_type="image/jpeg"
):

    context.user_data["awaiting_routine"] = False
    context.user_data["awaiting_schedule"] = False

    await update.message.reply_text(
        "⏳ PostMate AI tumhara LinkedIn post prepare kar raha hai..."
    )

    try:
        result = await asyncio.to_thread(
            generate_linkedin_post,
            idea,
            image_bytes,
            mime_type
        )

        if not result:
            raise ValueError("AI returned an empty response.")

    except Exception:

        logger.exception("AI post generation failed")

        await update.message.reply_text(
            "❌ Post generate nahi ho payi.\n"
            "Thodi der baad dobara try karo."
        )
        return

    context.user_data["pending_post"] = result

    if image_bytes:
        context.user_data["pending_image"] = image_bytes
        context.user_data["pending_mime_type"] = mime_type
    else:
        context.user_data.pop("pending_image", None)
        context.user_data.pop("pending_mime_type", None)

    keyboard = get_approval_keyboard()

    chunks = [
        result[i:i + 4000]
        for i in range(0, len(result), 4000)
    ]

    for index, chunk in enumerate(chunks):

        if index == len(chunks) - 1:
            await update.message.reply_text(
                chunk,
                reply_markup=keyboard
            )
        else:
            await update.message.reply_text(chunk)


# ---------------- TEXT MESSAGE ----------------

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):

    text = update.message.text.strip()

    if not text:
        return

    # Weekly routine input
    if context.user_data.get("awaiting_routine"):

        slots = []

        try:
            for line in text.splitlines():

                parts = line.strip().split()

                if len(parts) != 2:
                    raise ValueError("Invalid format")

                day, time = parts

                slots.append({
                    "day": day,
                    "time": time
                })

            if save_routine(slots):

                context.user_data["awaiting_routine"] = False

                message = (
                    "✅ Weekly routine successfully save ho gayi!\n\n"
                )

                for slot in load_routine():
                    message += f"• {slot['day']} - {slot['time']} IST\n"

                message += (
                    "\nAb post generate karke Weekly Routine button "
                    "se next available slot par schedule kar sakte ho."
                )

                await update.message.reply_text(message)

            else:
                await update.message.reply_text(
                    "Routine save nahi hui. Format check karke dobara bhejo."
                )

        except Exception:

            logger.exception("Routine input failed")

            await update.message.reply_text(
                "❌ Format galat hai.\n\n"
                "Example:\n"
                "Monday 10:00\n"
                "Wednesday 15:00\n"
                "Friday 19:00"
            )

        return

    # Manual scheduling input
    if context.user_data.get("awaiting_schedule"):

        pending_post = context.user_data.get("pending_post")

        if not pending_post:

            context.user_data["awaiting_schedule"] = False

            await update.message.reply_text(
                "Koi pending post nahi hai. Pehle post generate karo."
            )
            return

        post_text = extract_linkedin_post(pending_post)

        image_bytes = context.user_data.get("pending_image")

        mime_type = context.user_data.get(
            "pending_mime_type",
            "image/jpeg"
        )

        await update.message.reply_text(
            "⏳ Buffer mein post schedule kar raha hoon..."
        )

        try:
            result = await asyncio.to_thread(
                create_linkedin_scheduled_post,
                post_text,
                text,
                image_bytes,
                mime_type
            )

        except Exception:

            logger.exception("Manual scheduling failed")

            await update.message.reply_text(
                "❌ Scheduling mein error aaya. Dobara try karo."
            )
            return

        if result.get("success"):

            clear_pending_post(context)

            await update.message.reply_text(
                "✅ Post successfully scheduled!\n\n"
                f"Date & Time: {text} IST\n"
                "Text aur image Buffer mein schedule ho gaye hain."
            )

        else:

            await update.message.reply_text(
                "❌ Scheduling failed:\n"
                f"{result.get('message')}\n\n"
                "Dobara date/time bhejo."
            )

        return

    # Normal post idea
    await create_post(update, context, text)


# ---------------- IMAGE MESSAGE ----------------

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not update.message.caption:

        await update.message.reply_text(
            "Image ke saath ek short description bhi bhejo."
        )
        return

    try:
        photo = update.message.photo[-1]

        telegram_file = await context.bot.get_file(photo.file_id)

        image_bytes = bytes(
            await telegram_file.download_as_bytearray()
        )

        await create_post(
            update,
            context,
            update.message.caption,
            image_bytes,
            "image/jpeg"
        )

    except Exception:

        logger.exception("Image processing failed")

        await update.message.reply_text(
            "❌ Image process nahi ho payi. Dobara try karo."
        )


# ---------------- APPROVAL HANDLER ----------------

async def approval_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query

    await query.answer()

    action = query.data

    # Delete routine confirmation
    if action == "confirm_delete_routine":

        deleted = delete_routine()

        if deleted:
            await query.edit_message_text(
                "🗑️ Weekly routine successfully delete ho gayi."
            )
        else:
            await query.edit_message_text(
                "Koi saved weekly routine nahi mili."
            )

        return

    # Cancel routine deletion
    if action == "cancel_delete_routine":

        await query.edit_message_text(
            "❌ Delete cancel kar diya gaya.\n"
            "Tumhari weekly routine safe hai."
        )
        return

    pending_post = context.user_data.get("pending_post")

    if not pending_post:

        await query.message.reply_text(
            "Koi pending post nahi hai. Pehle post generate karo."
        )
        return

    image_bytes = context.user_data.get("pending_image")

    mime_type = context.user_data.get(
        "pending_mime_type",
        "image/jpeg"
    )

    post_text = extract_linkedin_post(pending_post)

    # PUBLISH NOW
    if action == "publish_now":

        await query.message.reply_text(
            "⏳ Buffer ke through LinkedIn par post publish kar raha hoon..."
        )

        try:
            result = await asyncio.to_thread(
                create_linkedin_publish_now,
                post_text,
                image_bytes,
                mime_type
            )

        except Exception:

            logger.exception("Immediate publishing failed")

            await query.message.reply_text(
                "❌ Publish request fail ho gayi. "
                "Pending post safe hai, dobara try kar sakte ho."
            )
            return

        if result.get("success"):

            clear_pending_post(context)

            await query.message.reply_text(
                "🚀 Buffer ne tumhari post immediate publishing ke liye "
                "accept kar li hai!\n\n"
                "Text aur image dono submit ho gaye hain.\n"
                "LinkedIn par publication status Buffer mein check kar sakte ho."
            )

        else:

            await query.message.reply_text(
                "❌ Publish request failed:\n"
                f"{result.get('message')}\n\n"
                "Tumhari pending post safe hai."
            )

    # APPROVE / SAVE DRAFT
    elif action == "approve":

        await query.message.reply_text(
            "⏳ Buffer Drafts mein save kar raha hoon..."
        )

        try:
            result = await asyncio.to_thread(
                create_linkedin_draft,
                post_text,
                image_bytes,
                mime_type
            )

        except Exception:

            logger.exception("Buffer draft creation failed")

            await query.message.reply_text(
                "❌ Buffer mein post save nahi ho payi."
            )
            return

        if result.get("success"):

            clear_pending_post(context)

            await query.message.reply_text(
                "✅ Post approved!\n\n"
                "Text aur image Buffer ke Drafts mein save ho gaye hain.\n"
                "Abhi LinkedIn par publish nahi hui hai."
            )

        else:

            await query.message.reply_text(
                "❌ Buffer error:\n"
                f"{result.get('message')}"
            )

    # MANUAL SCHEDULE
    elif action == "schedule":

        context.user_data["awaiting_schedule"] = True
        context.user_data["awaiting_routine"] = False

        await query.message.reply_text(
            "📅 Post schedule karne ke liye date aur time bhejo.\n\n"
            "Format:\n"
            "2026-12-24 10:00\n\n"
            "Time IST mein dena."
        )

    # WEEKLY ROUTINE
    elif action == "weekly":

        next_slot = get_next_slot()

        if next_slot is None:

            await query.message.reply_text(
                "❌ Weekly routine set nahi hai.\n"
                "Pehle /routine command se routine set karo."
            )
            return

        scheduled_at = next_slot.strftime("%Y-%m-%d %H:%M")

        await query.message.reply_text(
            "⏳ Weekly routine ke next slot par schedule kar raha hoon..."
        )

        try:
            result = await asyncio.to_thread(
                create_linkedin_scheduled_post,
                post_text,
                scheduled_at,
                image_bytes,
                mime_type
            )

        except Exception:

            logger.exception("Weekly scheduling failed")

            await query.message.reply_text(
                "❌ Scheduling mein error aaya."
            )
            return

        if result.get("success"):

            clear_pending_post(context)

            await query.message.reply_text(
                "✅ Post successfully scheduled!\n\n"
                f"Next available slot: {scheduled_at} IST\n\n"
                "Text aur image Buffer mein schedule ho gaye hain."
            )

        else:

            await query.message.reply_text(
                "❌ Scheduling failed:\n"
                f"{result.get('message')}"
            )

    # REJECT
    elif action == "reject":

        clear_pending_post(context)

        context.user_data["awaiting_routine"] = False

        await query.message.reply_text(
            "❌ Post rejected. Pending post aur image delete kar diye gaye."
        )


# ---------------- ERROR HANDLER ----------------

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):

    logger.exception(
        "An unexpected error occurred:",
        exc_info=context.error
    )


# ---------------- RENDER WEBHOOK ----------------

def main():

    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    render_url = os.getenv("RENDER_EXTERNAL_URL")
    port = int(os.getenv("PORT", "10000"))
    webhook_path = os.getenv("WEBHOOK_PATH")
    webhook_secret = os.getenv("WEBHOOK_SECRET")

    if not all([
        bot_token,
        render_url,
        webhook_path,
        webhook_secret
    ]):
        raise RuntimeError(
            "Missing environment variables. "
            "Check Render environment settings."
        )

    request = HTTPXRequest(
        connection_pool_size=20,
        connect_timeout=30,
        read_timeout=30,
        write_timeout=30
    )

    app = (
        Application.builder()
        .token(bot_token)
        .request(request)
        .build()
    )

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("routine", routine_command))
    app.add_handler(CommandHandler("myroutine", myroutine_command))
    app.add_handler(CommandHandler("deleteroutine", deleteroutine_command))

    # Messages
    app.add_handler(
        MessageHandler(filters.PHOTO, handle_photo)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_text
        )
    )

    # Buttons
    app.add_handler(
        CallbackQueryHandler(approval_handler)
    )

    # Errors
    app.add_error_handler(error_handler)

    print("PostMate AI webhook server is starting...")

    app.run_webhook(
        listen="0.0.0.0",
        port=port,
        url_path=webhook_path,
        webhook_url=f"{render_url.rstrip('/')}/{webhook_path}",
        secret_token=webhook_secret
    )


if __name__ == "__main__":
    main()
