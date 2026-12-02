
import os
import re
import asyncio
import logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# ---------------- CONFIGURATION ----------------

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
ARCHIVE_CHANNEL_ID = int(os.getenv("ARCHIVE_CHANNEL_ID", "0"))

WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
RENDER_URL = os.getenv("RENDER_EXTERNAL_URL")

BOT_USERNAME = "Velvet18_Media_Bot"

WAIT_TITLE = "wait_title"
WAIT_DESCRIPTION = "wait_description"
WAIT_COVER = "wait_cover"


# ---------------- ADMIN CHECK ----------------

def is_admin(update: Update) -> bool:
    return (
        update.effective_user is not None
        and update.effective_user.id == ADMIN_ID
    )


# ---------------- START ----------------

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user
    payload = context.args[0] if context.args else None

    if payload:
        match = re.fullmatch(r"v(\d+)", payload)

        if not match:
            await update.message.reply_text(
                "این لینک معتبر نیست."
            )
            return

        archive_message_id = int(match.group(1))

        if not ARCHIVE_CHANNEL_ID:
            await update.message.reply_text(
                "سرویس دریافت ویدیو فعلاً آماده نیست."
            )
            return

        try:
            sent = await context.bot.copy_message(
                chat_id=update.effective_chat.id,
                from_chat_id=ARCHIVE_CHANNEL_ID,
                message_id=archive_message_id,
            )

            await update.message.reply_text(
                "⏳ این ویدیو پس از ۲۰ ثانیه از چت حذف می‌شود."
            )

            asyncio.create_task(
                delete_video_later(
                    context.bot,
                    update.effective_chat.id,
                    sent.message_id,
                )
            )

        except Exception:
            logger.exception("Video delivery failed")

            await update.message.reply_text(
                "متأسفانه دریافت این ویدیو ممکن نشد. "
                "لطفاً بعداً دوباره امتحان کن."
            )

        return

    if is_admin(update):
        await update.message.reply_text(
            "سلام مدیر VELVET 18 ❤️\n\n"
            "برای ساخت لینک اختصاصی، یک ویدیو برای من بفرست.\n\n"
            "برای لغو عملیات از /cancel استفاده کن."
        )
    else:
        await update.message.reply_text(
            "به ربات VELVET 18 خوش آمدی ❤️\n\n"
            "برای دریافت ویدیو، از لینک اختصاصی همان ویدیو "
            "در کانال استفاده کن."
        )


# ---------------- DELETE VIDEO ----------------

async def delete_video_later(
    bot,
    chat_id: int,
    message_id: int
):
    await asyncio.sleep(20)

    try:
        await bot.delete_message(
            chat_id=chat_id,
            message_id=message_id,
        )

    except Exception:
        logger.exception("Could not delete video message")


# ---------------- CANCEL ----------------

async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not is_admin(update):
        await update.message.reply_text(
            "شما اجازه مدیریت ربات را ندارید."
        )
        return

    context.user_data.clear()

    await update.message.reply_text(
        "عملیات لغو شد."
    )


# ---------------- RECEIVE VIDEO ----------------

async def receive_video(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not is_admin(update):
        await update.message.reply_text(
            "شما اجازه مدیریت ربات را ندارید."
        )
        return

    if not ARCHIVE_CHANNEL_ID:
        await update.message.reply_text(
            "شناسه کانال آرشیو هنوز تنظیم نشده است."
        )
        return

    try:
        archived = await context.bot.copy_message(
            chat_id=ARCHIVE_CHANNEL_ID,
            from_chat_id=update.effective_chat.id,
            message_id=update.message.message_id,
        )

        context.user_data.clear()

        context.user_data["archive_message_id"] = (
            archived.message_id
        )

        context.user_data["state"] = WAIT_TITLE

        await update.message.reply_text(
            "✅ ویدیو با موفقیت در آرشیو ذخیره شد.\n\n"
            "حالا عنوان ویدیو را بفرست."
        )

    except Exception:
        logger.exception("Archive upload failed")

        await update.message.reply_text(
            "ذخیره ویدیو در آرشیو ناموفق بود.\n"
            "دسترسی ربات به کانال را بررسی کن."
        )


# ---------------- RECEIVE TITLE ----------------

async def receive_title(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not is_admin(update):
        return

    title = update.message.text.strip()

    if not title:
        await update.message.reply_text(
            "عنوان نمی‌تواند خالی باشد."
        )
        return

    context.user_data["title"] = title
    context.user_data["state"] = WAIT_DESCRIPTION

    await update.message.reply_text(
        "عنوان ذخیره شد ✅\n\n"
        "حالا توضیحات ویدیو را بفرست."
    )


# ---------------- RECEIVE DESCRIPTION ----------------

async def receive_description(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not is_admin(update):
        return

    description = update.message.text.strip()

    if not description:
        await update.message.reply_text(
            "توضیحات نمی‌تواند خالی باشد."
        )
        return

    context.user_data["description"] = description
    context.user_data["state"] = WAIT_COVER

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "بدون کاور ادامه بده",
                callback_data="skip_cover"
            )
        ]
    ])

    await update.message.reply_text(
        "توضیحات ذخیره شد ✅\n\n"
        "اگر عکس کاور داری، همین‌جا بفرست.\n"
        "اگر کاور نمی‌خواهی، دکمه زیر را بزن.",
        reply_markup=keyboard,
    )


# ---------------- SMART TEXT HANDLER ----------------

async def receive_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not is_admin(update):
        await update.message.reply_text(
            "این بخش فقط برای مدیر ربات فعال است."
        )
        return

    state = context.user_data.get("state")

    if state == WAIT_TITLE:
        await receive_title(update, context)

    elif state == WAIT_DESCRIPTION:
        await receive_description(update, context)

    else:
        await update.message.reply_text(
            "برای شروع، یک ویدیو برای ربات بفرست."
        )


# ---------------- RECEIVE COVER ----------------

async def receive_cover(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not is_admin(update):
        await update.message.reply_text(
            "این بخش فقط برای مدیر ربات فعال است."
        )
        return

    if context.user_data.get("state") != WAIT_COVER:
        await update.message.reply_text(
            "ابتدا یک ویدیو ارسال کن و مراحل را کامل کن."
        )
        return

    context.user_data["cover"] = (
        update.message.photo[-1].file_id
    )

    await finish_video_setup(update, context)


# ---------------- SKIP COVER ----------------

async def skip_cover(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query

    await query.answer()

    if query.from_user.id != ADMIN_ID:
        return

    if context.user_data.get("state") != WAIT_COVER:
        await query.message.reply_text(
            "این عملیات دیگر فعال نیست."
        )
        return

    await query.edit_message_reply_markup(
        reply_markup=None
    )

    await finish_video_setup(update, context)


# ---------------- FINISH VIDEO SETUP ----------------

async def finish_video_setup(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    data = context.user_data

    archive_id = data.get("archive_message_id")
    title = data.get("title")
    description = data.get("description")

    if not archive_id or not title or description is None:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text="اطلاعات ویدیو ناقص است. دوباره از ابتدا شروع کن."
        )

        context.user_data.clear()
        return

    link = (
        f"https://t.me/{BOT_USERNAME}"
        f"?start=v{archive_id}"
    )

    post_text = (
        f"🎬 {title}\n\n"
        f"{description}\n\n"
        f"▶️ مشاهده ویدیو:\n"
        f"{link}"
    )

    cover = data.get("cover")

    try:
        if cover:
            if len(post_text) <= 1024:
                await context.bot.send_photo(
                    chat_id=ADMIN_ID,
                    photo=cover,
                    caption=post_text,
                )
            else:
                await context.bot.send_photo(
                    chat_id=ADMIN_ID,
                    photo=cover,
                )

                await context.bot.send_message(
                    chat_id=ADMIN_ID,
                    text=post_text,
                )

        else:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=post_text,
            )

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                "✅ لینک اختصاصی آماده شد!\n\n"
                "پیام بالا را می‌توانی در کانال اصلی "
                "VELVET 18 منتشر کنی.\n\n"
                "برای ساخت لینک بعدی، ویدیوی بعدی را بفرست."
            ),
        )

    except Exception:
        logger.exception("Post preparation failed")

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text="ساخت پیام انتشار ناموفق بود."
        )

    context.user_data.clear()


# ---------------- MAIN ----------------

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is missing")

    if not ADMIN_ID:
        raise RuntimeError("ADMIN_ID is missing")

    if not ARCHIVE_CHANNEL_ID:
        raise RuntimeError("ARCHIVE_CHANNEL_ID is missing")

    if not WEBHOOK_SECRET:
        raise RuntimeError("WEBHOOK_SECRET is missing")

    if not RENDER_URL:
        raise RuntimeError("RENDER_EXTERNAL_URL is missing")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("cancel", cancel)
    )

    app.add_handler(
        MessageHandler(
            filters.VIDEO & filters.ChatType.PRIVATE,
            receive_video,
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT
            & ~filters.COMMAND
            & filters.ChatType.PRIVATE,
            receive_text,
        )
    )

    app.add_handler(
        MessageHandler(
            filters.PHOTO & filters.ChatType.PRIVATE,
            receive_cover,
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            skip_cover,
            pattern="^skip_cover$"
        )
    )

    app.run_webhook(
        listen="0.0.0.0",
        port=int(os.environ.get("PORT", "10000")),
        url_path="telegram",
        webhook_url=f"{RENDER_URL}/telegram",
        secret_token=WEBHOOK_SECRET,
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
