# +++ Made By Obito [@i_killed_my_clan] +++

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

# ==========================================
# ✨ PREMIUM CUSTOM EMOJI IDs (KURIGRAM)
# ==========================================
# Official Telegram Animated Pack IDs + Dynamic /setemoji Updater!
EMOJI = {
    "wave": 5472055112702629499,       # 👋 Animated Wave
    "settings": 5341715473882955310,   # ⚙️ Animated Gear
    "admin": 5373141891321699086,      # 🛡️ Admin Shield
    "broadcast": 5328150786046175119,  # 📢 Megaphone
    "stats": 5357315181649076022,      # 📊 Stats Chart
    "check": 5206607081334906820,      # ✅ Animated Check
    "cross": 5210952531676504517,      # ❌ Animated Cross
    "trash": 5445284980978621387,      # 🗑️ Trash / Delete
    "ban": 5240241223632954241,        # 🚫 Ban Icon
    "timer": 5382194935057372936,      # ⏱️ Timer Clock
    "back": 5359543311897998264,       # ⬅️ Back Arrow
    "star": 5368324170671202286,       # ✨ Sparkles
    "msg": 5352843764454919532,        # 💬 Chat Bubble
    "eye": 5411225014148014586,        # 👁️ Eye / Log
    "reply": 5352843764454919532,      # 💬 Reply Icon
    "lock": 5373141891321699086,       # 🔒 Lock Icon
}

def pe(key: str, fallback: str = "✨") -> str:
    """Returns HTML custom emoji tag with fallback."""
    eid = EMOJI.get(key, 5368324170671202286)
    return f"<emoji id=\"{eid}\">{fallback}</emoji>"

def btn(text: str, callback_data: str, emoji_key: str, fallback_icon: str, style=None) -> InlineKeyboardButton:
    """Creates an Inline Button with BOTH icon_custom_emoji_id AND visible icon so it never looks blank!"""
    eid = EMOJI.get(emoji_key)
    full_label = f"{fallback_icon} {text}"
    kwargs = {"callback_data": callback_data}
    if eid:
        kwargs["icon_custom_emoji_id"] = int(eid)
    if style:
        kwargs["style"] = style
    return InlineKeyboardButton(full_label, **kwargs)

BOT_SETTINGS = {
    "auto_delete_timer": 0,
    "forward_to_log": True
}

IST = timezone(timedelta(hours=5, minutes=30))

def get_ist_time():
    return datetime.now(IST).strftime("%d %b %Y • %I:%M:%S %p")

def parse_time_str(time_str: str) -> int:
    match = re.match(r"^(\d+)(s|sec|m|min|mins|h|hr|hrs|d|day|days)$", time_str.lower().strip())
    if not match:
        return 0
    val, unit = int(match.group(1)), match.group(2)
    if unit in ['s', 'sec']: return val
    elif unit in ['m', 'min', 'mins']: return val * 60
    elif unit in ['h', 'hr', 'hrs']: return val * 3600
    elif unit in ['d', 'day', 'days']: return val * 86400
    return 0

def admin_start_markup():
    return InlineKeyboardMarkup([
        [btn("Settings", "cb_settings", "settings", "📁", ButtonStyle.PRIMARY)],
        [btn("Admin Panel", "cb_manage_admins", "admin", "👥", ButtonStyle.SUCCESS)],
        [btn("Broadcast", "cb_broadcast_info", "broadcast", "📢", ButtonStyle.PRIMARY)],
        [btn("User Count", "cb_user_count", "stats", "📊")]
    ])

# 🛠️ Command to inspect or live-apply your own Premium Emojis!
@Client.on_message(filters.command(["id", "setemoji"]) & filters.private & is_owner_or_admin)
async def handle_custom_emoji_cmd(client: Client, message: Message):
    target = message.reply_to_message or message
    entities = target.entities or target.caption_entities or []
    custom_ids = [int(ent.custom_emoji_id) for ent in entities if ent.custom_emoji_id]
    
    if not custom_ids:
        return await message.reply(
            f"<blockquote>{pe('cross', '❌')} <b>How to use:</b>\n\n"
            f"• Send <code>/id [your_premium_emoji]</code> to get its ID.\n"
            f"• Send <code>/setemoji key [your_premium_emoji]</code> to set it live on buttons!\n"
            f"<b>Keys:</b> <code>reply</code>, <code>ban</code>, <code>trash</code>, <code>check</code>, <code>cross</code>, <code>settings</code>, <code>admin</code>, <code>broadcast</code>, <code>stats</code>, <code>star</code>, <code>msg</code></blockquote>",
            parse_mode=ParseMode.HTML
        )

    if message.command[0].lower() == "setemoji" and len(message.command) >= 2:
        key = message.command[1].lower()
        if key in EMOJI:
            EMOJI[key] = custom_ids[0]
            return await message.reply(
                f"<blockquote>{pe('check', '✅')} <b>Updated <code>{key}</code> Emoji ID to:</b> <code>{custom_ids[0]}</code>\n"
                f"Preview: <emoji id=\"{custom_ids[0]}\">✨</emoji></blockquote>",
                parse_mode=ParseMode.HTML
            )

    found = [f"• <emoji id=\"{cid}\">✨</emoji> : <code>{cid}</code>" for cid in custom_ids]
    await message.reply(
        f"<blockquote>{pe('star', '✨')} <b>Pʀᴇᴍɪᴜᴍ Eᴍᴏᴊɪ IDs:</b>\n\n" + "\n".join(found) +
        "\n\n<i>Tip: Use <code>/setemoji reply [emoji]</code> to apply it to buttons!</i></blockquote>",
        parse_mode=ParseMode.HTML
    )

# ==========================================
# 1️⃣ /START COMMAND (START MSG IS NOT DELETED)
# ==========================================

@Client.on_message(filters.command("start") & filters.private & ~is_owner_or_admin)
async def normal_user_start(client: Client, message: Message):
    user = message.from_user
    user_id = user.id
    
    if await is_banned_db(user_id):
        return await message.reply(f"<blockquote>{pe('ban', '🚫')} <b>You are banned from using this bot.</b></blockquote>", parse_mode=ParseMode.HTML)
        
    await add_user(user_id)
    
    welcome_text = (
        f"<blockquote><b>Hello! {pe('wave', '👋')}\n"
        f"I'm your personal Telegram Bot.\n"
        f"How can I help you today?</b>\n\n"
        f"{pe('msg', '💬')} <i>Send your message or media below to chat with the admin!</i></blockquote>"
    )
    await message.reply(welcome_text, parse_mode=ParseMode.HTML)

    if BOT_SETTINGS["forward_to_log"] and LOG_CHANNEL:
        uname = f"@{user.username}" if user.username else "No Username"
        log_text = (
            f"<blockquote>{pe('check', '🟢')} <b>Uѕᴇʀ Sᴛᴀʀᴛᴇᴅ Bᴏᴛ</b>\n\n"
            f"{pe('admin', '👤')} <b>Name:</b> {user.mention}\n"
            f"{pe('star', '🆔')} <b>ID:</b> <code>{user_id}</code>\n"
            f"{pe('msg', '🔗')} <b>Username:</b> {uname}\n"
            f"{pe('timer', '⏰')} <b>Time:</b> <code>{get_ist_time()}</code></blockquote>"
        )
        try:
            await client.send_message(LOG_CHANNEL, log_text, parse_mode=ParseMode.HTML)
        except Exception:
            pass

@Client.on_message(filters.command("start") & filters.private & is_owner_or_admin)
async def admin_start_cmd(client: Client, message: Message):
    await add_user(message.from_user.id)
    caption = (
        f"<blockquote><b>Hello! {pe('wave', '👋')}\n"
        f"I'm your personal Telegram Bot.\n"
        f"How can I help you today?</b>\n\n"
        f"{pe('admin', '🛡️')} <i>Admin Control Mode Active</i></blockquote>"
    )
    try:
        await message.reply_photo(photo=START_PIC, caption=caption, reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)
    except Exception:
        await message.reply(caption, reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(start_menu|close)$") & is_owner_or_admin)
async def nav_callbacks(client: Client, query: CallbackQuery):
    if query.data == "close":
        return await query.message.delete()
    caption = (
        f"<blockquote><b>Hello! {pe('wave', '👋')}\n"
        f"I'm your personal Telegram Bot.\n"
        f"How can I help you today?</b>\n\n"
        f"{pe('admin', '🛡️')} <i>Admin Control Mode Active</i></blockquote>"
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
    timer_text = "Default Timer: OFF" if sec == 0 else (f"Default Timer: {sec // 3600}h" if sec >= 3600 else f"Default Timer: {sec // 60}m")
    log_on = BOT_SETTINGS["forward_to_log"]
    log_text = "Log Channel: ON" if log_on else "Log Channel: OFF"
    log_style = ButtonStyle.SUCCESS if log_on else ButtonStyle.DANGER
    log_key = "check" if log_on else "cross"
    log_fb = "🟢" if log_on else "🔴"
    
    return InlineKeyboardMarkup([
        [btn(timer_text, "cb_set_timer", "timer", "⏱️", ButtonStyle.PRIMARY)],
        [btn(log_text, "cb_toggle_log", log_key, log_fb, log_style)],
        [btn("Banned Users List", "cb_banned_list", "ban", "🚫")],
        [btn("Delete ALL Chats (Both Sides)", "cb_del_all_confirm", "trash", "🗑️", ButtonStyle.DANGER)],
        [btn("Back to Home", "start_menu", "back", "⬅️")]
    ])

@Client.on_callback_query(filters.regex("^cb_settings$") & is_owner_or_admin)
async def open_settings_ui(client: Client, query: CallbackQuery):
    text = (
        f"<blockquote>{pe('settings', '📁')} <b>Bᴏᴛ Sᴇᴛᴛɪɴɢs & Cᴏɴᴛʀᴏʟs</b>\n\n"
        f"• Set default Auto-Delete Timer for broadcasts.\n"
        f"• Toggle Log Channel tracking.\n"
        f"• View Banned Users or Wipe All Chats (keeps /start safe).</blockquote>"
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
    options = [0, 900, 3600, 21600, 86400]
    curr = BOT_SETTINGS["auto_delete_timer"]
    next_idx = (options.index(curr) + 1) % len(options) if curr in options else 0
    BOT_SETTINGS["auto_delete_timer"] = options[next_idx]
    val = BOT_SETTINGS["auto_delete_timer"]
    msg = "⏰ Default Broadcast Timer turned OFF!" if val == 0 else (f"⏰ Default Timer: {val // 3600} Hours!" if val >= 3600 else f"⏰ Default Timer: {val // 60} Minutes!")
    await query.answer(msg, show_alert=True)
    await open_settings_ui(client, query)

# ==========================================
# 3️⃣ SMART BROADCAST (TIME + PIN SUPPORT)
# ==========================================

@Client.on_callback_query(filters.regex("^cb_broadcast_info$") & is_owner_or_admin)
async def broadcast_info_ui(client: Client, query: CallbackQuery):
    text = (
        f"<blockquote>{pe('broadcast', '📢')} <b>Sᴍᴀʀᴛ Bʀᴏᴀᴅᴄᴀsᴛ Gᴜɪᴅᴇ</b>\n\n"
        f"Reply to any message/media with:\n\n"
        f"• <code>/broadcast</code> — Normal permanent broadcast.\n"
        f"• <code>/broadcast 24hr</code> — Auto-deletes after 24 hours (supports <code>10m</code>, <code>2h</code>, <code>24hr</code>, <code>1d</code>).\n"
        f"• <code>/broadcast pin</code> — Broadcasts & Pins in user chats.\n"
        f"• <code>/broadcast 24hr pin</code> — Pins AND auto-deletes after 24 hours!</blockquote>"
    )
    markup = InlineKeyboardMarkup([
        [btn("Default Timer Settings", "cb_settings", "timer", "⏱️", ButtonStyle.PRIMARY)],
        [btn("Back to Home", "start_menu", "back", "⬅️️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_message(filters.command(["broadcast", "dbroadcast"]) & filters.private & is_owner_or_admin)
async def execute_broadcast_cmd(client: Client, message: Message):
    if not message.reply_to_message:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Reply to a message!</b>\n\n"
            f"• <code>/broadcast</code>\n"
            f"• <code>/broadcast 24hr</code>\n"
            f"• <code>/broadcast pin</code>\n"
            f"• <code>/broadcast 24hr pin</code></blockquote>",
            parse_mode=ParseMode.HTML
        )
        
    delay_seconds = BOT_SETTINGS["auto_delete_timer"]
    do_pin = False
    time_label = ""
    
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
    if do_pin: mode_tags.append("📌 Pin: ON")
    if delay_seconds > 0: mode_tags.append(f"⏱️ Auto-Delete: {time_label}")
    tag_str = f" ({' | '.join(mode_tags)})" if mode_tags else ""
    
    status_msg = await message.reply(f"<blockquote>{pe('broadcast', '🔄')} <i>Broadcasting to {len(users)} users{tag_str}...</i></blockquote>", parse_mode=ParseMode.HTML)
    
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
                except Exception: pass
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)
            m = await msg.copy(uid)
            sent_msgs.append((uid, m.id))
            success += 1
            if do_pin:
                try:
                    await m.pin(both_sides=True)
                    pinned += 1
                except Exception: pass
        except (UserIsBlocked, InputUserDeactivated):
            await del_user(uid)
            blocked += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.08)
        
    result_text = (
        f"<blockquote>{pe('check', '✅')} <b>Bʀᴏᴀᴅᴄᴀsᴛ Cᴏᴍᴘʟᴇᴛᴇᴅ!</b>\n\n"
        f"• <b>Total Users:</b> <code>{total}</code>\n"
        f"• <b>Delivered:</b> <code>{success}</code>\n"
    )
    if do_pin: result_text += f"• <b>Pinned In Chats:</b> <code>{pinned}</code>\n"
    result_text += f"• <b>Blocked/Deleted:</b> <code>{blocked + deleted}</code>\n• <b>Failed:</b> <code>{failed}</code>"
    
    if delay_seconds > 0:
        result_text += f"\n\n{pe('timer', '⏳')} <i>Auto-Delete Active: Broadcast will be wiped from all chats after {time_label}.</i></blockquote>"
    else:
        result_text += "</blockquote>"
        
    await status_msg.edit_text(result_text, parse_mode=ParseMode.HTML)
    
    if delay_seconds > 0 and sent_msgs:
        asyncio.create_task(auto_delete_broadcast_task(client, status_msg, result_text, sent_msgs, delay_seconds, time_label))

async def auto_delete_broadcast_task(client, status_msg, result_text, sent_msgs, delay_seconds, time_label):
    await asyncio.sleep(delay_seconds)
    wiped = 0
    for chat_id, msg_id in sent_msgs:
        try:
            await client.delete_messages(chat_id, msg_id)
            wiped += 1
        except Exception: pass
    try:
        updated = result_text.replace(
            f"<i>Auto-Delete Active: Broadcast will be wiped from all chats after {time_label}.</i>",
            f"<b>Auto-Deleted from <code>{wiped}</code> chats after {time_label}!</b>"
        )
        await status_msg.edit_text(updated, parse_mode=ParseMode.HTML)
    except Exception: pass
        
