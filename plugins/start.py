import asyncio
from datetime import datetime, timezone, timedelta
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated

from database.database import add_user, del_user, full_userbase, list_admins
from helper_func import is_owner_or_admin
from config import START_PIC, OWNER_ID, DATABASE_CHANNEL

# --- GLOBAL BOT SETTINGS ---
BOT_SETTINGS = {
    "auto_delete_timer": 0,  # 0 means OFF (in minutes)
    "forward_to_log": True
}

IST = timezone(timedelta(hours=5, minutes=30))

def get_ist_time():
    return datetime.now(IST).strftime("%d %b %Y • %I:%M:%S %p")

# 📱 Exact Poster Phone UI Markup for Admins
def admin_start_markup():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📁 Settings", callback_data="cb_settings")],
        [InlineKeyboardButton("👥 Admin Panel", callback_data="cb_manage_admins")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="cb_broadcast_info")],
        [InlineKeyboardButton("📊 User Count", callback_data="cb_user_count")]
    ])

# ==========================================
# 1️⃣ /START COMMAND (ADMIN vs NORMAL USER)
# ==========================================

# Normal Users ke liye /start
@Client.on_message(filters.command("start") & filters.private & ~is_owner_or_admin)
async def normal_user_start(client: Client, message: Message):
    from plugins.chatbot import BANNED_USERS, CHAT_HISTORY
    user = message.from_user
    user_id = user.id
    
    if user_id in BANNED_USERS:
        return await message.reply("<blockquote><b>🚫 You are banned from using this bot.</b></blockquote>", parse_mode=ParseMode.HTML)
        
    await add_user(user_id)
    
    welcome_text = (
        "<blockquote><b>Hello! 👋\n"
        "I'm your personal Telegram Bot.\n"
        "How can I help you today?</b>\n\n"
        "<i>💡 Send your message or media below to chat with the admin!</i></blockquote>"
    )
    sent = await message.reply(welcome_text, parse_mode=ParseMode.HTML)
    
    if user_id not in CHAT_HISTORY:
        CHAT_HISTORY[user_id] = {"user_msgs": [], "admin_msgs": []}
    CHAT_HISTORY[user_id]["user_msgs"].extend([message.id, sent.id])

    # Log New Start in Log Channel
    if BOT_SETTINGS["forward_to_log"] and DATABASE_CHANNEL:
        uname = f"@{user.username}" if user.username else "No Username"
        log_text = (
            "<blockquote><b>🟢 Usᴇʀ Sᴛᴀʀᴛᴇᴅ Bᴏᴛ</b>\n\n"
            f"<b>👤 User:</b> {user.mention}\n"
            f"<b>🆔 ID:</b> <code>{user_id}</code>\n"
            f"<b>🔗 Username:</b> {uname}\n"
            f"<b>⏰ Time:</b> <code>{get_ist_time()}</code></blockquote>"
        )
        try:
            await client.send_message(DATABASE_CHANNEL, log_text, parse_mode=ParseMode.HTML)
        except Exception:
            pass


# Admins ke liye /start (Exact Poster Look)
@Client.on_message(filters.command("start") & filters.private & is_owner_or_admin)
async def admin_start_cmd(client: Client, message: Message):
    await add_user(message.from_user.id)
    caption = (
        "<blockquote><b>Hello! 👋\n"
        "I'm your personal Telegram Bot.\n"
        "How can I help you today?</b>\n\n"
        "<i>🛡️ Admin Control Mode Active</i></blockquote>"
    )
    try:
        await message.reply_photo(
            photo=START_PIC,
            caption=caption,
            reply_markup=admin_start_markup(),
            parse_mode=ParseMode.HTML
        )
    except Exception:
        await message.reply(caption, reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)


@Client.on_callback_query(filters.regex("^(start_menu|close)$") & is_owner_or_admin)
async def nav_callbacks(client: Client, query: CallbackQuery):
    if query.data == "close":
        return await query.message.delete()
        
    caption = (
        "<blockquote><b>Hello! 👋\n"
        "I'm your personal Telegram Bot.\n"
        "How can I help you today?</b>\n\n"
        "<i>🛡️ Admin Control Mode Active</i></blockquote>"
    )
    try:
        await query.message.edit_caption(caption, reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(caption, reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)


# ==========================================
# 2️⃣ SETTINGS & AUTO-DELETE TIMER UI
# ==========================================

def settings_markup():
    timer = BOT_SETTINGS["auto_delete_timer"]
    timer_text = f"⏱️ Broadcast Auto-Delete: {timer} Mins" if timer > 0 else "⏱️️ Broadcast Auto-Delete: OFF"
    log_text = "🟢 Log Channel: ON" if BOT_SETTINGS["forward_to_log"] else "🔴 Log Channel: OFF"
    
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(timer_text, callback_data="cb_set_timer")],
        [InlineKeyboardButton(log_text, callback_data="cb_toggle_log")],
        [InlineKeyboardButton("🚫 Banned Users List", callback_data="cb_banned_list")],
        [InlineKeyboardButton("🗑️ Delete ALL Chats (Both Sides)", callback_data="cb_del_all_confirm", style=ButtonStyle.DANGER)],
        [InlineKeyboardButton("⬅️ Back to Home", callback_data="start_menu")]
    ])

@Client.on_callback_query(filters.regex("^cb_settings$") & is_owner_or_admin)
async def open_settings_ui(client: Client, query: CallbackQuery):
    text = (
        "<blockquote><b>📁 Bᴏᴛ Sᴇᴛᴛɪɴɢs & Cᴏɴᴛʀᴏʟs</b>\n\n"
        "• Configure Auto-Delete Timer for broadcasts.\n"
        "• Toggle Log Channel tracking.\n"
        "• Wipe all chats from both sides in one click.</blockquote>"
    )
    try:
        await query.message.edit_caption(text, reply_markup=settings_markup(), parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=settings_markup(), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^cb_toggle_log$") & is_owner_or_admin)
async def toggle_log_setting(client: Client, query: CallbackQuery):
    BOT_SETTINGS["forward_to_log"] = not BOT_SETTINGS["forward_to_log"]
    await open_settings_ui(client, query)

@Client.on_callback_query(filters.regex("^cb_set_timer$") & is_owner_or_admin)
async def cycle_autodelete_timer(client: Client, query: CallbackQuery):
    # Cycles through: OFF (0) -> 5m -> 15m -> 30m -> 60m -> 120m -> OFF
    options = [0, 5, 15, 30, 60, 120]
    curr = BOT_SETTINGS["auto_delete_timer"]
    next_idx = (options.index(curr) + 1) % len(options) if curr in options else 0
    BOT_SETTINGS["auto_delete_timer"] = options[next_idx]
    
    val = BOT_SETTINGS["auto_delete_timer"]
    msg = f"⏰ Broadcast Auto-Delete set to {val} minutes!" if val > 0 else "⏰ Broadcast Auto-Delete turned OFF!"
    await query.answer(msg, show_alert=True)
    await open_settings_ui(client, query)


# ==========================================
# 3️⃣ BROADCAST SYSTEM (WITH AUTO-DELETE)
# ==========================================

@Client.on_callback_query(filters.regex("^cb_broadcast_info$") & is_owner_or_admin)
async def broadcast_info_ui(client: Client, query: CallbackQuery):
    timer = BOT_SETTINGS["auto_delete_timer"]
    timer_status = f"<b>Active ({timer} Minutes)</b>" if timer > 0 else "<b>OFF (Permanent)</b>"
    
    text = (
        "<blockquote><b>📢 Bʀᴏᴀᴅᴄᴀsᴛ Mᴇssᴀɢᴇ ᴛᴏ Aʟʟ Usᴇʀs</b>\n\n"
        "• <b>How to Broadcast:</b> Reply to any message, photo, or video with <code>/broadcast</code>\n"
        "• <b>Custom Timer Broadcast:</b> Reply with <code>/dbroadcast 10</code> (deletes in 10 mins)\n\n"
        f"⏱️ <b>Default Auto-Delete Timer:</b> {timer_status}\n"
        "<i>(You can change the default timer in 📁 Settings)</i></blockquote>"
    )
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("⏱️ Change Timer in Settings", callback_data="cb_settings")],
        [InlineKeyboardButton("⬅️ Back", callback_data="start_menu")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_message(filters.command(["broadcast", "dbroadcast"]) & filters.private & is_owner_or_admin)
async def execute_broadcast_cmd(client: Client, message: Message):
    if not message.reply_to_message:
        return await message.reply("<blockquote><b>⚠️ Please reply to a message with <code>/broadcast</code> to send it to all users!</b></blockquote>", parse_mode=ParseMode.HTML)
        
    # Check if timer is given via command or settings
    delay_mins = BOT_SETTINGS["auto_delete_timer"]
    if message.command[0].lower() == "dbroadcast" and len(message.command) > 1:
        try:
            delay_mins = int(message.command[1])
        except ValueError:
            return await message.reply("❌ Invalid minutes! Example: <code>/dbroadcast 15</code>", parse_mode=ParseMode.HTML)

    users = await full_userbase()
    msg = message.reply_to_message
    timer_note = f" (Auto-Deleting in {delay_mins} mins)" if delay_mins > 0 else ""
    status_msg = await message.reply(f"<blockquote><i>🔄 Broadcasting to {len(users)} users{timer_note}...</i></blockquote>", parse_mode=ParseMode.HTML)
    
    sent_msgs = []
    total, success, blocked, deleted, failed = len(users), 0, 0, 0, 0
    
    for uid in users:
        try:
            m = await msg.copy(uid)
            sent_msgs.append((uid, m.id))
            success += 1
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)
            m = await msg.copy(uid)
            sent_msgs.append((uid, m.id))
            success += 1
        except UserIsBlocked:
            await del_user(uid)
            blocked += 1
        except InputUserDeactivated:
            await del_user(uid)
            deleted += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.08)
        
    result_text = (
        "<blockquote><b>✅ Bʀᴏᴀᴅᴄᴀsᴛ Cᴏᴍᴘʟᴇᴛᴇᴅ!</b>\n\n"
        f"• <b>Total Users:</b> <code>{total}</code>\n"
        f"• <b>Delivered:</b> <code>{success}</code>\n"
        f"• <b>Blocked/Deleted:</b> <code>{blocked + deleted}</code>\n"
        f"• <b>Failed:</b> <code>{failed}</code>"
    )
    if delay_mins > 0:
        result_text += f"\n\n⏳ <i>Auto-Delete Timer Active: Messages will be deleted from all chats in {delay_mins} minutes.</i></blockquote>"
    else:
        result_text += "</blockquote>"
        
    await status_msg.edit_text(result_text, parse_mode=ParseMode.HTML)
    
    # Run Auto-Delete if timer > 0
    if delay_mins > 0 and sent_msgs:
        await asyncio.sleep(delay_mins * 60)
        wiped = 0
        for chat_id, msg_id in sent_msgs:
            try:
                await client.delete_messages(chat_id, msg_id)
                wiped += 1
            except Exception:
                pass
        await status_msg.edit_text(
            result_text.replace("⏳ <i>Auto-Delete Timer Active:", f"🗑️ <b>Auto-Deleted from {wiped} chats!</b> <i>(Timer was:"),
            parse_mode=ParseMode.HTML
        )
        
