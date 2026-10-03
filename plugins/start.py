import re
import asyncio
from datetime import datetime, timezone, timedelta
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated

from database.database import add_user, del_user, full_userbase, is_banned_db
from helper_func import is_owner_or_admin
from config import START_PIC, OWNER_ID, LOG_CHANNEL

# --- GLOBAL BOT SETTINGS ---
BOT_SETTINGS = {
    "auto_delete_timer": 0,  # Default in seconds (0 = OFF)
    "forward_to_log": True
}

IST = timezone(timedelta(hours=5, minutes=30))

def get_ist_time():
    return datetime.now(IST).strftime("%d %b %Y • %I:%M:%S %p")

def parse_time_str(time_str: str) -> int:
    """Converts strings like 24hr, 10m, 2h, 30s, 1d into seconds."""
    match = re.match(r"^(\d+)(s|sec|m|min|mins|h|hr|hrs|d|day|days)$", time_str.lower().strip())
    if not match:
        return 0
    val = int(match.group(1))
    unit = match.group(2)
    if unit in ['s', 'sec']:
        return val
    elif unit in ['m', 'min', 'mins']:
        return val * 60
    elif unit in ['h', 'hr', 'hrs']:
        return val * 3600
    elif unit in ['d', 'day', 'days']:
        return val * 86400
    return 0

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

@Client.on_message(filters.command("start") & filters.private & ~is_owner_or_admin)
async def normal_user_start(client: Client, message: Message):
    from plugins.chatbot import CHAT_HISTORY
    user = message.from_user
    user_id = user.id
    
    if await is_banned_db(user_id):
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

    # Log New User Start in LOG_CHANNEL
    if BOT_SETTINGS["forward_to_log"] and LOG_CHANNEL:
        uname = f"@{user.username}" if user.username else "No Username"
        log_text = (
            "<blockquote><b>🟢 Usᴇʀ Sᴛᴀʀᴛᴇᴅ Bᴏᴛ</b>\n\n"
            f"<b>👤 Name:</b> {user.mention}\n"
            f"<b>🆔 ID:</b> <code>{user_id}</code>\n"
            f"<b>🔗 Username:</b> {uname}\n"
            f"<b>⏰ Time:</b> <code>{get_ist_time()}</code></blockquote>"
        )
        try:
            await client.send_message(LOG_CHANNEL, log_text, parse_mode=ParseMode.HTML)
        except Exception:
            pass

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
    sec = BOT_SETTINGS["auto_delete_timer"]
    if sec == 0:
        timer_text = "⏱️ Default Broadcast Timer: OFF"
    elif sec >= 3600:
        timer_text = f"⏱️ Default Broadcast Timer: {sec // 3600}h"
    else:
        timer_text = f"⏱️ Default Broadcast Timer: {sec // 60}m"
        
    log_text = "🟢 Log Channel: ON" if BOT_SETTINGS["forward_to_log"] else "🔴 Log Channel: OFF"
    
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(timer_text, callback_data="cb_set_timer")],
        [InlineKeyboardButton(log_text, callback_data="cb_toggle_log")],
        [InlineKeyboardButton("🚫 Banned Users List", callback_data="cb_banned_list")],
        [InlineKeyboardButton("🗑️️ Delete ALL Chats (Both Sides)", callback_data="cb_del_all_confirm", style=ButtonStyle.DANGER)],
        [InlineKeyboardButton("⬅️ Back to Home", callback_data="start_menu")]
    ])

@Client.on_callback_query(filters.regex("^cb_settings$") & is_owner_or_admin)
async def open_settings_ui(client: Client, query: CallbackQuery):
    text = (
        "<blockquote><b>📁 Bᴏᴛ Sᴇᴛᴛɪɴɢs & Cᴏɴᴛʀᴏʟs</b>\n\n"
        "• Set default Auto-Delete Timer for broadcasts.\n"
        "• Toggle Log Channel tracking.\n"
        "• View Banned Users or Wipe All Chats from both sides.</blockquote>"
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
    # Cycles through: OFF (0) -> 15m (900) -> 1h (3600) -> 6h (21600) -> 24h (86400)
    options = [0, 900, 3600, 21600, 86400]
    curr = BOT_SETTINGS["auto_delete_timer"]
    next_idx = (options.index(curr) + 1) % len(options) if curr in options else 0
    BOT_SETTINGS["auto_delete_timer"] = options[next_idx]
    
    val = BOT_SETTINGS["auto_delete_timer"]
    if val == 0:
        msg = "⏰ Default Broadcast Timer turned OFF!"
    elif val >= 3600:
        msg = f"⏰ Default Broadcast Timer set to {val // 3600} Hours!"
    else:
        msg = f"⏰ Default Broadcast Timer set to {val // 60} Minutes!"
    await query.answer(msg, show_alert=True)
    await open_settings_ui(client, query)


# ==========================================
# 3️⃣ SMART BROADCAST (TIME + PIN SUPPORT)
# ==========================================

@Client.on_callback_query(filters.regex("^cb_broadcast_info$") & is_owner_or_admin)
async def broadcast_info_ui(client: Client, query: CallbackQuery):
    text = (
        "<blockquote><b>📢 Sᴍᴀʀᴛ Bʀᴏᴀᴅᴄᴀsᴛ Gᴜɪᴅᴇ</b>\n\n"
        "Reply to any message/media with:\n\n"
        "• <code>/broadcast</code> — Normal permanent broadcast.\n"
        "• <code>/broadcast 24hr</code> — Auto-deletes from all chats after 24 hours (supports <code>10m</code>, <code>2h</code>, <code>24hr</code>, <code>1d</code>).\n"
        "• <code>/broadcast pin</code> — Broadcasts & Pins the message in user chats.\n"
        "• <code>/broadcast 24hr pin</code> — Pins the message AND auto-deletes after 24 hours!</blockquote>"
    )
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("⚙️ Default Timer Settings", callback_data="cb_settings")],
        [InlineKeyboardButton("⬅️ Back to Home", callback_data="start_menu")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_message(filters.command(["broadcast", "dbroadcast"]) & filters.private & is_owner_or_admin)
async def execute_broadcast_cmd(client: Client, message: Message):
    if not message.reply_to_message:
        return await message.reply(
            "<blockquote><b>⚠️ Reply to a message!</b>\n\n"
            "• <code>/broadcast</code>\n"
            "• <code>/broadcast 24hr</code>\n"
            "• <code>/broadcast pin</code>\n"
            "• <code>/broadcast 24hr pin</code></blockquote>",
            parse_mode=ParseMode.HTML
        )
        
    delay_seconds = BOT_SETTINGS["auto_delete_timer"]
    do_pin = False
    time_label = ""
    
    # Parse arguments like: /broadcast 24hr pin
    for arg in message.command[1:]:
        if arg.lower() == "pin":
            do_pin = True
        else:
            parsed = parse_time_str(arg)
            if parsed > 0:
                delay_seconds = parsed
                time_label = arg
            elif arg.isdigit():
                delay_seconds = int(arg) * 60
                time_label = f"{arg}m"

    if delay_seconds > 0 and not time_label:
        time_label = f"{delay_seconds // 3600}h" if delay_seconds >= 3600 else f"{delay_seconds // 60}m"

    users = await full_userbase()
    msg = message.reply_to_message
    
    mode_tags = []
    if do_pin:
        mode_tags.append("📌 Pin: ON")
    if delay_seconds > 0:
        mode_tags.append(f"⏱️ Auto-Delete: {time_label}")
    tag_str = f" ({' | '.join(mode_tags)})" if mode_tags else ""
    
    status_msg = await message.reply(f"<blockquote><i>🔄 Broadcasting to {len(users)} users{tag_str}...</i></blockquote>", parse_mode=ParseMode.HTML)
    
    sent_msgs = []
    total, success, pinned, blocked, deleted, failed = len(users), 0, 0, 0, 0, 0
    
    for uid in users:
        try:
            m = await msg.copy(uid)
            sent_msgs.append((uid, m.id))
            success += 1
            if do_pin:
                try:
                    await m.pin(both_sides=True)
                    pinned += 1
                except Exception:
                    pass
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)
            m = await msg.copy(uid)
            sent_msgs.append((uid, m.id))
            success += 1
            if do_pin:
                try:
                    await m.pin(both_sides=True)
                    pinned += 1
                except Exception:
                    pass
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
    )
    if do_pin:
        result_text += f"• <b>Pinned In Chats:</b> <code>{pinned}</code>\n"
    result_text += (
        f"• <b>Blocked/Deleted:</b> <code>{blocked + deleted}</code>\n"
        f"• <b>Failed:</b> <code>{failed}</code>"
    )
    
    if delay_seconds > 0:
        result_text += f"\n\n⏳ <i>Auto-Delete Active: Broadcast will be wiped from all chats after {time_label}.</i></blockquote>"
    else:
        result_text += "</blockquote>"
        
    await status_msg.edit_text(result_text, parse_mode=ParseMode.HTML)
    
    # Background Auto-Delete execution
    if delay_seconds > 0 and sent_msgs:
        asyncio.create_task(auto_delete_broadcast_task(client, status_msg, result_text, sent_msgs, delay_seconds, time_label))

async def auto_delete_broadcast_task(client, status_msg, result_text, sent_msgs, delay_seconds, time_label):
    await asyncio.sleep(delay_seconds)
    wiped = 0
    for chat_id, msg_id in sent_msgs:
        try:
            await client.delete_messages(chat_id, msg_id)
            wiped += 1
        except Exception:
            pass
    try:
        updated = result_text.replace(
            f"⏳ <i>Auto-Delete Active: Broadcast will be wiped from all chats after {time_label}.</i>",
            f"🗑️ <b>Auto-Deleted from <code>{wiped}</code> chats after {time_label}!</b>"
        )
        await status_msg.edit_text(updated, parse_mode=ParseMode.HTML)
    except Exception:
        pass
        
