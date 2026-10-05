import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated

from database.database import (
    add_user, del_user, full_userbase, is_admin,
    get_all_channels, get_forward_settings
)
from config import START_PIC, OWNER_ID, ADMINS

# ==========================================
# ✨ PREMIUM CUSTOM EMOJI CONFIGURATION
# ==========================================
EMOJI = {
    "bolt": 5368324170671202286,
    "gear": 5341715473882955310,
    "check": 5206607081334906820,
    "cross": 5210952531676504517,
    "trash": 5445284980978621387,
    "back": 5359543311897998264,
    "stats": 5357315181649076022,
    "megaphone": 5328150786046175119,
    "shield": 5373141891321699086,
}

def pe(key: str, fallback: str = "✨") -> str:
    eid = EMOJI.get(key, 5368324170671202286)
    return f"<emoji id=\"{eid}\">{fallback}</emoji>"

def btn(text: str, callback_data: str, emoji_key: str, fallback_icon: str, style=None) -> InlineKeyboardButton:
    eid = EMOJI.get(emoji_key)
    kwargs = {"callback_data": callback_data}
    if eid:
        kwargs["icon_custom_emoji_id"] = int(eid)
    if style:
        kwargs["style"] = style
    return InlineKeyboardButton(f"{fallback_icon} {text}", **kwargs)

async def is_staff(user_id: int) -> bool:
    if not user_id:
        return False
    if user_id == OWNER_ID or user_id in ADMINS:
        return True
    return await is_admin(user_id)

# ==========================================
# 📝 UI TEXTS & MARKUPS
# ==========================================

AF_START_TEXT = (
    f"<blockquote>{pe('bolt', '⚡')} <b>Wᴇʟᴄᴏᴍᴇ ᴛᴏ Aᴅᴠᴀɴᴄᴇᴅ Aᴜᴛᴏ-Fᴏʀᴡᴀʀᴅᴇʀ Bᴏᴛ!</b>\n\n"
    f"Automatically route, clone, or forward posts from your <b>Main Source Channel</b> to unlimited <b>Target Channels</b> with zero latency!\n\n"
    f"• {pe('check', '✅')} <b>Smart Forward Tag Toggle</b> (Clean Copy / Forward)\n"
    f"• {pe('megaphone', '📡')} <b>Dynamic Target Channel Routing</b>\n"
    f"• {pe('gear', '🔗')} <b>Instant 5-Min (1-User) Invite Link Generator</b>\n"
    f"• {pe('shield', '🛡️')} <b>Enterprise FloodWait & Queue Protection</b></blockquote>"
)

AF_HELP_TEXT = (
    f"<blockquote>{pe('gear', '📖')} <b>Aᴜᴛᴏ-Fᴏʀᴡᴀʀᴅᴇʀ • Hᴇʟᴘ & Cᴏᴍᴍᴀɴᴅs</b>\n\n"
    f"<b>🛠️ Hᴏᴡ Tᴏ Cᴏɴғɪɢᴜʀᴇ:</b>\n"
    f"1. Make this bot <b>Admin</b> in your Main Channel & Target Channels.\n"
    f"2. Open <b>⚡ Auto-Forwarder Panel</b> and set your <b>🎯 Main Source Channel</b>.\n"
    f"3. Go to <b>📡 Target Channels</b> ➔ <b>➕ Add</b> to connect channels where posts should be delivered.\n"
    f"4. Toggle <b>🏷️ Forward Tag</b> (ON = Forwarded with tag | OFF = Copied without tag).\n"
    f"5. Use <b>👁️ View Channels</b> to generate a <b>5-Min (1 Person Limit)</b> invite link for any channel!\n\n"
    f"<b>⌨️ Aᴅᴍɪɴ Cᴏᴍᴍᴀɴᴅs:</b>\n"
    f"• <code>/start</code> — Launch Main Control Center\n"
    f"• <code>/panel</code> or <code>/forward</code> — Open Auto-Forwarder Dashboard\n"
    f"• <code>/help</code> — Display System Documentation\n"
    f"• <code>/broadcast</code> — Reply to any message to broadcast to all users\n"
    f"• <code>/addadmin [ID]</code> — Authorize a new Bot Admin (Owner only)\n"
    f"• <code>/deladmin [ID]</code> — Revoke Bot Admin access (Owner only)\n"
    f"• <code>/sysinfo</code> — Check Engine & Queue Health Status</blockquote>"
)

def get_start_markup(is_admin_user: bool):
    buttons = []
    if is_admin_user:
        buttons.append([btn("Auto-Forwarder Panel", "af_home", "bolt", "⚡", ButtonStyle.PRIMARY)])
        buttons.append([
            btn("Manage Admins", "af_admins", "shield", "👥", ButtonStyle.SUCCESS),
            btn("Bot Stats", "af_stats", "stats", "📊")
        ])
    buttons.extend([
        [btn("Help & Commands", "help_cb", "gear", "📖")],
        [btn("Close", "close_cb", "cross", "✖️", ButtonStyle.DANGER)]
    ])
    return InlineKeyboardMarkup(buttons)


# ==========================================
# 1️⃣ /START & /HELP HANDLERS
# ==========================================

@Client.on_message(filters.command("start") & filters.private)
async def start_command(client: Client, message: Message):
    user_id = message.from_user.id
    await add_user(user_id)
    staff = await is_staff(user_id)
    markup = get_start_markup(staff)
    
    try:
        await message.reply_photo(
            photo=START_PIC,
            caption=AF_START_TEXT,
            reply_markup=markup,
            parse_mode=ParseMode.HTML
        )
    except Exception:
        await message.reply(
            text=AF_START_TEXT,
            reply_markup=markup,
            parse_mode=ParseMode.HTML
        )

@Client.on_message(filters.command("help") & filters.private)
async def help_command(client: Client, message: Message):
    markup = InlineKeyboardMarkup([[btn("Back to Home", "start_cb", "back", "⬅️")]])
    await message.reply(AF_HELP_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(start_cb|help_cb|close_cb|af_stats)$"))
async def basic_nav_callbacks(client: Client, query: CallbackQuery):
    data = query.data
    user_id = query.from_user.id
    staff = await is_staff(user_id)

    if data == "close_cb":
        return await query.message.delete()

    elif data == "start_cb":
        markup = get_start_markup(staff)
        try:
            await query.message.edit_caption(AF_START_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)
        except Exception:
            await query.message.edit_text(AF_START_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)

    elif data == "help_cb":
        markup = InlineKeyboardMarkup([[btn("Back to Home", "start_cb", "back", "⬅️")]])
        try:
            await query.message.edit_caption(AF_HELP_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)
        except Exception:
            await query.message.edit_text(AF_HELP_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)

    elif data == "af_stats":
        if not staff:
            return await query.answer("🚫 Admin only!", show_alert=True)
        users = await full_userbase()
        chs = await get_all_channels()
        cfg = await get_forward_settings()
        targets = [c for c in chs if c["id"] != cfg.get("main_channel")]
        await query.answer(f"📊 Total Users: {len(users)} | Active Target Channels: {len(targets)}", show_alert=True)


# ==========================================
# 2️⃣ BROADCAST ENGINE (/broadcast)
# ==========================================

@Client.on_message(filters.command("broadcast") & filters.private)
async def broadcast_handler(client: Client, message: Message):
    if not await is_staff(message.from_user.id):
        return
    if not message.reply_to_message:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Reply to a message with <code>/broadcast</code> to send it to all users.</b></blockquote>",
            parse_mode=ParseMode.HTML
        )
    users = await full_userbase()
    msg = message.reply_to_message
    status = await message.reply(f"<blockquote>{pe('megaphone', '🔄')} <i>Broadcasting to {len(users)} users...</i></blockquote>", parse_mode=ParseMode.HTML)
    
    success, failed = 0, 0
    for uid in users:
        try:
            await msg.copy(uid)
            success += 1
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)
            await msg.copy(uid)
            success += 1
        except (UserIsBlocked, InputUserDeactivated):
            await del_user(uid)
            failed += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.08)

    await status.edit_text(
        f"<blockquote>{pe('check', '✅')} <b>Bʀᴏᴀᴅᴄᴀsᴛ Cᴏᴍᴘʟᴇᴛᴇᴅ!</b>\n\n"
        f"• <b>Total Users:</b> <code>{len(users)}</code>\n"
        f"• <b>Delivered:</b> <code>{success}</code>\n"
        f"• <b>Failed/Blocked:</b> <code>{failed}</code></blockquote>",
        parse_mode=ParseMode.HTML
    )
    
