# +++ Modified By obito [telegram username: @i_killed_my_clan]

import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated

from database.database import (
    add_user, del_user, full_userbase, is_admin, get_all_channels, 
    get_forward_settings, list_admins, add_admin, remove_admin
)
from config import START_PIC, OWNER_ID, ADMINS

ADMIN_INPUT_STATE = {}

# ==========================================
# ✨ UI ELEMENTS & EMOJI SYSTEM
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
    if eid: kwargs["icon_custom_emoji_id"] = int(eid)
    if style: kwargs["style"] = style
    return InlineKeyboardButton(f"{fallback_icon} {text}", **kwargs)

async def is_staff(user_id: int) -> bool:
    if not user_id: return False
    if user_id == OWNER_ID or user_id in ADMINS: return True
    return await is_admin(user_id)

# ==========================================
# 📝 OBFUSCATED UI TEXTS (CLIENT PROOF)
# ==========================================
AF_START_TEXT = (
    f"<blockquote>{pe('bolt', '⚡')} <b>Nᴇxᴜs Nᴏᴅᴇ Rᴏᴜᴛᴇʀ V2.0</b>\n\n"
    f"Advanced network relay system to seamlessly synchronize data packets from <b>Source Nodes</b> to multiple <b>Destination Nodes</b> via private Hub Clusters.\n\n"
    f"• {pe('check', '✅')} <b>Stealth Mode / Tag Mode Toggle</b>\n"
    f"• {pe('megaphone', '📡')} <b>Multi-Cluster Sync Hubs</b>\n"
    f"• {pe('gear', '🔗')} <b>Temp Auth Link Generator</b></blockquote>"
)

AF_HELP_TEXT = (
    f"<blockquote>{pe('gear', '📖')} <b>Nᴇxᴜs Rᴏᴜᴛᴇʀ • Sʏsᴛᴇᴍ Gᴜɪᴅᴇ</b>\n\n"
    f"<b>🛠️ Iɴɪᴛɪᴀʟ Sᴇᴛᴜᴘ:</b>\n"
    f"1. Ensure the system has clearance (Admin) in your nodes.\n"
    f"2. Launch the <b>⚡ Control Panel</b>.\n"
    f"3. Go to <b>🌐 Configure Sync Hubs</b> and deploy a new cluster.\n"
    f"4. Attach your Source (Main) and Destination (Target) nodes.\n"
    f"5. Toggle <b>🏷️ Tag Mode</b> based on your stealth requirements.\n\n"
    f"<b>⌨️ Exᴇᴄᴜᴛɪᴠᴇ Cᴏᴍᴍᴀɴᴅs:</b>\n"
    f"• <code>/start</code> — Reboot Interface\n"
    f"• <code>/router</code> — Open Main Network Dashboard\n"
    f"• <code>/help</code> — Read System Docs\n"
    f"• <code>/broadcast</code> — Global Transmission to all users\n"
    f"• <code>/addadmin [ID]</code> — Grant Security Clearance\n"
    f"• <code>/deladmin [ID]</code> — Revoke Clearance</blockquote>"
)

def get_start_markup(is_admin_user: bool):
    buttons = []
    if is_admin_user:
        buttons.append([btn("Network Control Panel", "af_home", "bolt", "⚡", ButtonStyle.PRIMARY)])
        buttons.append([
            btn("Security Clearance", "af_admins", "shield", "🔐", ButtonStyle.SUCCESS),
            btn("Telemetry", "af_stats", "stats", "📊")
        ])
    buttons.extend([
        [btn("System Documentation", "help_cb", "gear", "📖")],
        [btn("Close Interface", "close_cb", "cross", "✖️", ButtonStyle.DANGER)]
    ])
    return InlineKeyboardMarkup(buttons)


# ==========================================
# 1️⃣ /START & NAVIGATION
# ==========================================
@Client.on_message(filters.command("start") & filters.private)
async def start_command(client: Client, message: Message):
    user_id = message.from_user.id
    await add_user(user_id)
    staff = await is_staff(user_id)
    markup = get_start_markup(staff)
    
    try:
        await message.reply_photo(photo=START_PIC, caption=AF_START_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await message.reply(text=AF_START_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_message(filters.command("help") & filters.private)
async def help_command(client: Client, message: Message):
    markup = InlineKeyboardMarkup([[btn("Return to Dashboard", "start_cb", "back", "⬅️")]])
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
        markup = InlineKeyboardMarkup([[btn("Return to Dashboard", "start_cb", "back", "⬅️")]])
        try:
            await query.message.edit_caption(AF_HELP_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)
        except Exception:
            await query.message.edit_text(AF_HELP_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)
    elif data == "af_stats":
        if not staff: return await query.answer("🚫 Access Denied!", show_alert=True)
        users = await full_userbase()
        chs = await get_all_channels()
        await query.answer(f"📊 Registered Users: {len(users)}\n🌐 Synced Nodes: {len(chs)}", show_alert=True)


# ==========================================
# 2️⃣ ADMIN MANAGEMENT (SECURITY CLEARANCE)
# ==========================================
@Client.on_callback_query(filters.regex("^af_admins$"))
async def af_admins_ui(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Unauthorized personnel!", show_alert=True)
    ADMIN_INPUT_STATE.pop(query.from_user.id, None)
    admins = await list_admins()
    text = (
        f"<blockquote>{pe('shield', '🔐')} <b>Sᴇᴄᴜʀɪᴛʏ Cʟᴇᴀʀᴀɴᴄᴇ Lᴇᴠᴇʟs</b>\n\n"
        f"<b>👑 Supreme Commander:</b> <code>{OWNER_ID}</code>\n"
        f"<b>🛡️ Authorized Personnel:</b>\n" +
        ("\n".join([f"• <code>{a}</code>" for a in admins]) if admins else "<i>No extra staff authorized.</i>") +
        "\n\n<i>💡 Use buttons below or /addadmin [ID] commands.</i></blockquote>"
    )
    markup = InlineKeyboardMarkup([
        [btn("Grant Clearance", "af_add_admin", "check", "➕", ButtonStyle.SUCCESS),
         btn("Revoke Clearance", "af_rem_admin", "cross", "➖", ButtonStyle.DANGER)],
        [btn("⬅️ Return to Dashboard", "start_cb", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(af_add_admin|af_rem_admin)$"))
async def af_ask_admin_id(client: Client, query: CallbackQuery):
    if query.from_user.id != OWNER_ID:
        return await query.answer("🚫 Only the Supreme Commander can alter staff clearances!", show_alert=True)
    ADMIN_INPUT_STATE[query.from_user.id] = query.data
    prompt = (
        f"<blockquote>{pe('check', '➕')} <b>Gʀᴀɴᴛ Cʟᴇᴀʀᴀɴᴄᴇ</b>\n\nSend the <b>User ID</b> of the person to authorize:</blockquote>"
        if query.data == "af_add_admin" else
        f"<blockquote>{pe('cross', '➖')} <b>Rᴇᴠᴏᴋᴇ Cʟᴇᴀʀᴀɴᴄᴇ</b>\n\nSend the <b>User ID</b> of the staff to remove:</blockquote>"
    )
    markup = InlineKeyboardMarkup([[btn("Cancel Operation", "af_admins", "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(prompt, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(prompt, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_message(filters.command(["addadmin", "deladmin", "removeadmin"]) & filters.private & filters.user(OWNER_ID))
async def admin_commands(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Syntax:</b>\n<code>/addadmin [User_ID]</code>\n<code>/deladmin [User_ID]</code></blockquote>",
            parse_mode=ParseMode.HTML
        )
    try:
        target_id = int(message.command[1])
    except ValueError:
        return await message.reply("❌ Invalid Node/User ID format!")

    if message.command[0].lower() == "addadmin":
        await add_admin(target_id)
        await message.reply(f"<blockquote>{pe('check', '✅')} <b>Clearance granted to <code>{target_id}</code>!</b></blockquote>", parse_mode=ParseMode.HTML)
    else:
        await remove_admin(target_id)
        await message.reply(f"<blockquote>{pe('trash', '🗑️')} <b>Clearance revoked for <code>{target_id}</code>!</b></blockquote>", parse_mode=ParseMode.HTML)

# --- Admin Manual Input Catcher ---
@Client.on_message(filters.private & ~filters.command(["start", "help", "router", "forward", "settings", "broadcast", "addadmin", "deladmin", "removeadmin"]), group=-3)
async def catch_admin_inputs(client: Client, message: Message):
    if not message.from_user: return
    uid = message.from_user.id
    if uid not in ADMIN_INPUT_STATE: return
    
    action = ADMIN_INPUT_STATE.pop(uid)
    try:
        target_id = int(message.text.strip())
    except Exception:
        await message.reply("❌ Invalid User ID!")
        return message.stop_propagation()

    markup = InlineKeyboardMarkup([[btn("Back to Security Panel", "af_admins", "back", "⬅️")]])
    if action == "af_add_admin":
        await add_admin(target_id)
        await message.reply(f"<blockquote>{pe('check', '✅')} <b>Clearance granted to <code>{target_id}</code>!</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
    else:
        await remove_admin(target_id)
        await message.reply(f"<blockquote>{pe('trash', '🗑️')} <b>Clearance revoked for <code>{target_id}</code>!</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
    return message.stop_propagation()


# ==========================================
# 3️⃣ GLOBAL TRANSMISSION (/broadcast)
# ==========================================
@Client.on_message(filters.command("broadcast") & filters.private)
async def broadcast_handler(client: Client, message: Message):
    if not await is_staff(message.from_user.id):
        return
    if not message.reply_to_message:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Reply to a payload with <code>/broadcast</code> to transmit to all network users.</b></blockquote>",
            parse_mode=ParseMode.HTML
        )
    users = await full_userbase()
    msg = message.reply_to_message
    status = await message.reply(f"<blockquote>{pe('megaphone', '🔄')} <i>Initiating global transmission to {len(users)} nodes...</i></blockquote>", parse_mode=ParseMode.HTML)
    
    success, failed = 0, 0
    for uid in users:
        try:
            if msg.text:
                await client.send_message(chat_id=uid, text=msg.text.html, reply_markup=msg.reply_markup, parse_mode=ParseMode.HTML)
            else:
                await msg.copy(chat_id=uid, caption=msg.caption.html if msg.caption else "", reply_markup=msg.reply_markup, parse_mode=ParseMode.HTML)
            success += 1
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)
            try:
                if msg.text:
                    await client.send_message(chat_id=uid, text=msg.text.html, reply_markup=msg.reply_markup, parse_mode=ParseMode.HTML)
                else:
                    await msg.copy(chat_id=uid, caption=msg.caption.html if msg.caption else "", reply_markup=msg.reply_markup, parse_mode=ParseMode.HTML)
                success += 1
            except Exception:
                failed += 1
        except (UserIsBlocked, InputUserDeactivated):
            await del_user(uid)
            failed += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.08)

    await status.edit_text(
        f"<blockquote>{pe('check', '✅')} <b>Tʀᴀɴsᴍɪssɪᴏɴ Cᴏᴍᴘʟᴇᴛᴇᴅ!</b>\n\n"
        f"• <b>Network Size:</b> <code>{len(users)}</code>\n"
        f"• <b>Successful Relays:</b> <code>{success}</code>\n"
        f"• <b>Dead Nodes:</b> <code>{failed}</code></blockquote>",
        parse_mode=ParseMode.HTML
    )
    
