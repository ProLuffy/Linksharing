import asyncio
from pyrogram import Client, filters
from pyrogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from pyrogram.enums import ParseMode, ButtonStyle

from database.database import (
    add_user, full_userbase, add_admin, remove_admin, list_admins,
    ban_user_db, unban_user_db, is_banned_db, get_banned_users, is_admin
)
from helper_func import is_owner_or_admin
from config import OWNER_ID, ADMINS, LOG_CHANNEL
from plugins.start import get_ist_time, BOT_SETTINGS, admin_start_markup, EMOJI, pe, btn

# ==========================================
# 🧠 SILENT MESSAGE TRACKER (FOR /delchat)
# ==========================================
# Map: {user_id: [msg_id_1, msg_id_2, ...]} -> Stores all messages in user's chat (except /start)
CHAT_HISTORY = {}
ADMIN_INPUT_STATE = {}


async def verify_staff_member(user_id: int) -> bool:
    if user_id == OWNER_ID or user_id in ADMINS:
        return True
    return await is_admin(user_id)

def track_msg(user_id: int, msg_id: int):
    if user_id not in CHAT_HISTORY:
        CHAT_HISTORY[user_id] = []
    if msg_id not in CHAT_HISTORY[user_id]:
        CHAT_HISTORY[user_id].append(msg_id)


# ==========================================
# 1️⃣ SILENT TRACKING & BAN ENFORCEMENT
# ==========================================

@Client.on_message(filters.private & ~filters.command(["start", "info", "whois", "ban", "unban", "delchat", "user", "users", "broadcast", "dbroadcast", "addadmin", "deladmin", "removeadmin", "id", "setemoji"]), group=1)
async def silent_chat_tracker(client: Client, message: Message):
    user = message.from_user
    chat_id = message.chat.id

    # If a normal user sends a message
    if user and not await verify_staff_member(user.id):
        user_id = user.id
        
        # 🚫 If User is Banned -> Delete their message & block interaction
        if await is_banned_db(user_id):
            try:
                await message.delete()
            except Exception:
                pass
            ban_warn = await message.reply(
                f"<blockquote>{pe('ban', '🚫')} <b>You are banned from messaging this bot.</b></blockquote>",
                parse_mode=ParseMode.HTML
            )
            track_msg(user_id, ban_warn.id)
            return

        await add_user(user_id)
        track_msg(user_id, message.id)

        # Optional: Send to LOG_CHANNEL only if turned ON in Settings
        if BOT_SETTINGS.get("forward_to_log", False) and LOG_CHANNEL:
            uname = f"@{user.username}" if user.username else "None"
            header = (
                f"<blockquote>{pe('msg', '📩')} <b>Uѕᴇʀ Mᴇssᴀɢᴇ Lᴏɢ</b>\n"
                f"{pe('admin', '👤')} <b>Name:</b> {user.mention}\n"
                f"{pe('star', '🆔')} <b>ID:</b> <code>{user_id}</code>\n"
                f"{pe('msg', '🔗')} <b>Username:</b> {uname}\n"
                f"{pe('timer', '⏰')} <b>Time:</b> <code>{get_ist_time()}</code></blockquote>"
            )
            markup = InlineKeyboardMarkup([
                [btn("Ban User", f"cb_ban_{user_id}", "ban", "🚫", ButtonStyle.DANGER),
                 btn("Delete Chat", f"cb_del_user_{user_id}", "trash", "🗑️", ButtonStyle.DANGER)]
            ])
            try:
                if message.media:
                    cap = message.caption.html if message.caption else ""
                    await message.copy(LOG_CHANNEL, caption=f"{header}\n\n{cap}", reply_markup=markup, parse_mode=ParseMode.HTML)
                else:
                    await client.send_message(LOG_CHANNEL, f"{header}\n\n{pe('star', '💬')} <b>Message:</b>\n{message.text.html}", reply_markup=markup, parse_mode=ParseMode.HTML)
            except Exception:
                pass
    else:
        # Message sent inside a user's chat via Telegraph App -> Track it for Both-Side Delete!
        track_msg(chat_id, message.id)


# ==========================================
# 2️⃣ /info COMMAND (CHECK USER DETAILS)
# ==========================================

@Client.on_message(filters.command(["info", "whois"]) & (filters.private | filters.chat(LOG_CHANNEL)))
async def user_info_cmd(client: Client, message: Message):
    # Security check: If a normal user types /info in their own chat, ignore it
    if message.from_user and not await verify_staff_member(message.from_user.id) and not message.from_user.is_bot:
        # However, if Admin typed /info from Telegraph Bot Client, allow it!
        pass

    target_id = None

    # 1. /info 7155115243
    if len(message.command) >= 2:
        try:
            target_id = int(message.command[1])
        except ValueError:
            return await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Invalid User ID!</b></blockquote>", parse_mode=ParseMode.HTML)

    # 2. Replied to a message with /info
    elif message.reply_to_message:
        replied = message.reply_to_message
        if replied.from_user and not replied.from_user.is_bot:
            target_id = replied.from_user.id
        elif replied.forward_from:
            target_id = replied.forward_from.id
        else:
            text_content = replied.text or replied.caption or ""
            if "ID:" in text_content:
                for line in text_content.split("\n"):
                    if "ID:" in line:
                        try:
                            target_id = int(line.split("ID:")[1].strip().split()[0])
                            break
                        except Exception:
                            pass

    # 3. Used directly inside a User's chat in Telegraph App
    if not target_id and message.chat.id > 0 and message.chat.id != OWNER_ID:
        target_id = message.chat.id

    if not target_id:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Usage:</b>\n"
            f"• Reply <code>/info</code> to any user message.\n"
            f"• Or send <code>/info [User_ID]</code></blockquote>",
            parse_mode=ParseMode.HTML
        )

    try:
        tg_user = await client.get_users(target_id)
        full_name = f"{tg_user.first_name or ''} {tg_user.last_name or ''}".strip()
        mention = tg_user.mention
        uname = f"@{tg_user.username}" if tg_user.username else "None"
        dc_id = getattr(tg_user, "dc_id", "N/A")
    except Exception:
        full_name = "Unknown User"
        mention = f"<a href='tg://user?id={target_id}'>User</a>"
        uname = "None"
        dc_id = "N/A"

    is_banned = await is_banned_db(target_id)
    ban_status = f"{pe('ban', '🚫')} Banned" if is_banned else f"{pe('check', '🟢')} Active"
    tracked_count = len(CHAT_HISTORY.get(target_id, []))

    info_text = (
        f"<blockquote>{pe('msg', '📩')} <b>Uѕᴇʀ Iɴғᴏʀᴍᴀᴛɪᴏɴ</b>\n\n"
        f"{pe('admin', '👤')} <b>Name:</b> {mention} (<code>{full_name}</code>)\n"
        f"{pe('star', '🆔')} <b>User ID:</b> <code>{target_id}</code>\n"
        f"{pe('msg', '🔗')} <b>Username:</b> {uname}\n"
        f"{pe('settings', '🌐')} <b>Profile Link:</b> <a href='tg://user?id={target_id}'>Click Here</a>\n"
        f"{pe('stats', '📡')} <b>Data Center (DC):</b> <code>{dc_id}</code>\n"
        f"{pe('eye', '📊')} <b>Status:</b> {ban_status}\n"
        f"{pe('trash', '💬')} <b>Tracked Msgs:</b> <code>{tracked_count}</code>\n"
        f"{pe('timer', '⏰')} <b>Checked At:</b> <code>{get_ist_time()}</code></blockquote>"
    )

    markup = InlineKeyboardMarkup([
        [
            btn("Unban User", f"cb_unban_{target_id}", "check", "🟢", ButtonStyle.SUCCESS)
            if is_banned else
            btn("Ban User", f"cb_ban_{target_id}", "ban", "🚫", ButtonStyle.DANGER),
            btn("Delete Chat", f"cb_del_user_{target_id}", "trash", "🗑️", ButtonStyle.DANGER)
        ]
    ])

    sent = await message.reply(info_text, reply_markup=markup, parse_mode=ParseMode.HTML)
    track_msg(target_id, message.id)
    track_msg(target_id, sent.id)


# ==========================================
# 3️⃣ USER COUNT (/user & Button)
# ==========================================

@Client.on_message(filters.command(["user", "users"]) & filters.private & is_owner_or_admin)
async def user_count_cmd(client: Client, message: Message):
    users = await full_userbase()
    banned = await get_banned_users()
    await message.reply(
        f"<blockquote>{pe('stats', '📊')} <b>Tᴏᴛᴀʟ Bᴏᴛ Usᴇʀs:</b> <code>{len(users)}</code>\n"
        f"{pe('ban', '🚫')} <b>Bᴀɴɴᴇᴅ Usᴇʀs:</b> <code>{len(banned)}</code></blockquote>",
        parse_mode=ParseMode.HTML
    )

@Client.on_callback_query(filters.regex("^cb_user_count$") & is_owner_or_admin)
async def user_count_cb(client: Client, query: CallbackQuery):
    users = await full_userbase()
    banned = await get_banned_users()
    text = (
        f"<blockquote>{pe('stats', '📊')} <b>Bᴏᴛ Usᴇʀ Sᴛᴀᴛɪsᴛɪᴄs</b>\n\n"
        f"• <b>Total Users:</b> <code>{len(users)}</code>\n"
        f"• <b>Banned Users:</b> <code>{len(banned)}</code>\n"
        f"• <b>Active Tracked Chats:</b> <code>{len(CHAT_HISTORY)}</code></blockquote>"
    )
    markup = InlineKeyboardMarkup([
        [btn("Refresh", "cb_user_count", "stats", "🔄", ButtonStyle.PRIMARY)],
        [btn("Back to Home", "start_menu", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 4️⃣ ADD / REMOVE ADMIN IN BOT (UP TO 15)
# ==========================================

@Client.on_callback_query(filters.regex("^cb_manage_admins$") & is_owner_or_admin)
async def manage_admins_ui(client: Client, query: CallbackQuery):
    admins = await list_admins()
    text = (
        f"<blockquote>{pe('admin', '👥')} <b>Aᴅᴍɪɴ Pᴀɴᴇʟ ({len(admins)}/15)</b>\n\n"
        f"{pe('star', '👑')} <b>Owner ID:</b> <code>{OWNER_ID}</code>\n\n"
        f"{pe('admin', '🛡️')} <b>Added Admins ({len(admins)}/15):</b>\n"
    )
    if not admins:
        text += "<i>No extra admins added in DB yet.</i>"
    else:
        for idx, adm in enumerate(admins, 1):
            text += f"{idx}. <code>{adm}</code>\n"
    text += f"\n{pe('msg', '💡')} <i>Commands: /addadmin [ID] or /deladmin [ID]</i></blockquote>"
    
    markup = InlineKeyboardMarkup([
        [btn("Add Admin", "cb_add_admin", "check", "➕", ButtonStyle.SUCCESS),
         btn("Remove Admin", "cb_rem_admin", "cross", "➖", ButtonStyle.DANGER)],
        [btn("Back to Home", "start_menu", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_message(filters.command(["addadmin", "deladmin", "removeadmin"]) & filters.private & filters.user(OWNER_ID))
async def admin_cmds(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Usage:</b>\n<code>/addadmin [User_ID]</code>\n<code>/deladmin [User_ID]</code></blockquote>",
            parse_mode=ParseMode.HTML
        )
    try:
        target_id = int(message.command[1])
    except ValueError:
        return await message.reply(f"{pe('cross', '❌')} Invalid User ID!", parse_mode=ParseMode.HTML)
        
    cmd = message.command[0].lower()
    admins = await list_admins()
    
    if cmd == "addadmin":
        if len(admins) >= 15:
            return await message.reply(f"<blockquote>{pe('ban', '❌')} <b>Limit Reached! Max 15 admins allowed.</b></blockquote>", parse_mode=ParseMode.HTML)
        await add_admin(target_id)
        await message.reply(f"<blockquote>{pe('check', '✅')} <b>User <code>{target_id}</code> added as Admin! ({len(admins)+1}/15)</b></blockquote>", parse_mode=ParseMode.HTML)
    else:
        await remove_admin(target_id)
        await message.reply(f"<blockquote>{pe('trash', '🗑️')} <b>User <code>{target_id}</code> removed from Admins!</b></blockquote>", parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(cb_add_admin|cb_rem_admin)$") & is_owner_or_admin)
async def ask_admin_id(client: Client, query: CallbackQuery):
    if query.from_user.id != OWNER_ID:
        return await query.answer("❌ Only the Bot Owner can add or remove admins!", show_alert=True)
        
    admins = await list_admins()
    if query.data == "cb_add_admin" and len(admins) >= 15:
        return await query.answer("❌ Limit Reached! Maximum 15 admins allowed.", show_alert=True)
        
    action = "ADD" if query.data == "cb_add_admin" else "REM"
    ADMIN_INPUT_STATE[query.from_user.id] = action
    
    prompt = (
        f"<blockquote>{pe('check', '➕')} <b>Aᴅᴅ Nᴇᴡ Aᴅᴍɪɴ</b>\n\nSend the <b>User ID</b> of the user you want to make Admin:\n<i>(Send 'cancel' to abort)</i></blockquote>"
        if action == "ADD" else
        f"<blockquote>{pe('cross', '➖')} <b>Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ</b>\n\nSend the <b>User ID</b> of the Admin you want to remove:\n<i>(Send 'cancel' to abort)</i></blockquote>"
    )
    markup = InlineKeyboardMarkup([[btn("Cancel", "cb_cancel_input", "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(prompt, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(prompt, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^cb_cancel_input$") & is_owner_or_admin)
async def cancel_admin_input_cb(client: Client, query: CallbackQuery):
    ADMIN_INPUT_STATE.pop(query.from_user.id, None)
    await manage_admins_ui(client, query)

@Client.on_message(filters.private & filters.user(OWNER_ID), group=-3)
async def catch_admin_input(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in ADMIN_INPUT_STATE:
        return
    
    action = ADMIN_INPUT_STATE.pop(user_id)
    if message.text and message.text.lower() == "cancel":
        await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Cancelled.</b></blockquote>", reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)
        return message.stop_propagation()
        
    try:
        target_id = int(message.text.strip())
    except Exception:
        await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Invalid User ID! Use numbers only.</b></blockquote>", reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)
        return message.stop_propagation()
        
    if action == "ADD":
        admins = await list_admins()
        if len(admins) >= 15:
            await message.reply(f"<blockquote>{pe('ban', '❌')} <b>Cannot add more than 15 admins!</b></blockquote>", parse_mode=ParseMode.HTML)
        else:
            await add_admin(target_id)
            await message.reply(f"<blockquote>{pe('check', '✅')} <b>User <code>{target_id}</code> added as Admin! ({len(admins)+1}/15)</b></blockquote>", reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)
    else:
        await remove_admin(target_id)
        await message.reply(f"<blockquote>{pe('trash', '🗑️')} <b>User <code>{target_id}</code> removed from Admins!</b></blockquote>", reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)
        
    message.stop_propagation()


# ==========================================
# 5️⃣ BAN / UNBAN USER (WORKS IN CHAT & BY ID)
# ==========================================

@Client.on_callback_query(filters.regex("^cb_(ban|unban)_"))
async def toggle_ban_callback(client: Client, query: CallbackQuery):
    if not await verify_staff_member(query.from_user.id):
        return await query.answer("🚫 Only Admins can ban/unban users!", show_alert=True)

    parts = query.data.split("_")
    action = parts[1]
    target_id = int(parts[2])
    
    if action == "ban":
        await ban_user_db(target_id)
        await query.answer(f"🚫 User {target_id} has been Banned!", show_alert=True)
    else:
        await unban_user_db(target_id)
        await query.answer(f"🟢 User {target_id} has been Unbanned!", show_alert=True)
        
    is_banned = (action == "ban")
    new_markup = InlineKeyboardMarkup([
        [
            btn("Unban User", f"cb_unban_{target_id}", "check", "🟢", ButtonStyle.SUCCESS)
            if is_banned else
            btn("Ban User", f"cb_ban_{target_id}", "ban", "🚫", ButtonStyle.DANGER),
            btn("Delete Chat", f"cb_del_user_{target_id}", "trash", "🗑️", ButtonStyle.DANGER)
        ]
    ])
    try:
        await query.message.edit_reply_markup(reply_markup=new_markup)
    except Exception:
        pass

@Client.on_message(filters.command(["ban", "unban"]) & (filters.private | filters.chat(LOG_CHANNEL)))
async def ban_unban_cmd(client: Client, message: Message):
    target_id = None
    if len(message.command) >= 2:
        try:
            target_id = int(message.command[1])
        except ValueError:
            return await message.reply(f"{pe('cross', '❌')} Invalid User ID!", parse_mode=ParseMode.HTML)
    elif message.reply_to_message and message.reply_to_message.from_user:
        target_id = message.reply_to_message.from_user.id
    elif message.chat.id > 0 and message.chat.id != OWNER_ID:
        target_id = message.chat.id
        
    if not target_id:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Usage:</b>\n"
            f"• Send <code>/ban [User_ID]</code> or <code>/unban [User_ID]</code>\n"
            f"• Or reply <code>/ban</code> to the user's message in Telegraph!</blockquote>",
            parse_mode=ParseMode.HTML
        )
        
    try:
        await message.delete()
    except Exception:
        pass

    if message.command[0].lower() == "ban":
        await ban_user_db(target_id)
        m = await client.send_message(
            message.chat.id,
            f"<blockquote>{pe('ban', '🚫')} <b>User <code>{target_id}</code> has been Banned!</b></blockquote>",
            parse_mode=ParseMode.HTML
        )
        track_msg(target_id, m.id)
    else:
        await unban_user_db(target_id)
        m = await client.send_message(
            message.chat.id,
            f"<blockquote>{pe('check', '🟢')} <b>User <code>{target_id}</code> has been Unbanned!</b></blockquote>",
            parse_mode=ParseMode.HTML
        )
        track_msg(target_id, m.id)

@Client.on_callback_query(filters.regex("^cb_banned_list$") & is_owner_or_admin)
async def show_banned_list(client: Client, query: CallbackQuery):
    banned = await get_banned_users()
    if not banned:
        return await query.answer("✅ No users are currently banned.", show_alert=True)
    text = f"<blockquote>{pe('ban', '🚫')} <b>Bᴀɴɴᴇᴅ Usᴇʀs Lɪsᴛ:</b>\n\n" + "\n".join([f"• <code>{u}</code>" for u in banned]) + "\n\n<i>Use /unban [ID] to unban.</i></blockquote>"
    markup = InlineKeyboardMarkup([[btn("Back to Settings", "cb_settings", "back", "⬅️")]])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 6️⃣ DELETE CHAT BOTH SIDES (/start STAYS SAFE!)
# ==========================================

async def clear_user_history_both_sides(client: Client, user_id: int, latest_msg_id: int = None):
    msg_ids = list(CHAT_HISTORY.pop(user_id, []))
    
    # Also sweep recent message IDs in case any messages were sent from Telegraph App directly!
    if latest_msg_id:
        start_sweep = max(2, latest_msg_id - 100)
        for mid in range(start_sweep, latest_msg_id + 1):
            if mid not in msg_ids:
                msg_ids.append(mid)

    if not msg_ids:
        return 0

    deleted_count = 0
    # Delete in chunks of 100 (Telegram API limit)
    for i in range(0, len(msg_ids), 100):
        chunk = msg_ids[i:i + 100]
        try:
            await client.delete_messages(chat_id=user_id, message_ids=chunk)
            deleted_count += len(chunk)
        except Exception:
            pass
            
    return deleted_count

@Client.on_callback_query(filters.regex("^cb_del_user_"))
async def del_single_user_chat_cb(client: Client, query: CallbackQuery):
    if not await verify_staff_member(query.from_user.id):
        return await query.answer("🚫 Only Admins can delete chats!", show_alert=True)

    target_id = int(query.data.split("_")[-1])
    await query.answer("🗑️ Deleting chat from both sides (keeping /start safe)...", show_alert=False)
    count = await clear_user_history_both_sides(client, target_id, query.message.id if query.message.chat.id == target_id else None)
    
    if query.message.chat.id == LOG_CHANNEL:
        await query.answer(f"✅ Wiped chat for user {target_id}!", show_alert=True)
    else:
        try:
            await query.message.delete()
        except Exception:
            pass

@Client.on_message(filters.command("delchat") & (filters.private | filters.chat(LOG_CHANNEL)))
async def del_single_user_chat_cmd(client: Client, message: Message):
    target_id = None
    if len(message.command) >= 2:
        try:
            target_id = int(message.command[1])
        except ValueError:
            return await message.reply(f"{pe('cross', '❌')} Invalid User ID!", parse_mode=ParseMode.HTML)
    elif message.reply_to_message and message.reply_to_message.from_user:
        target_id = message.reply_to_message.from_user.id
    elif message.chat.id > 0:
        target_id = message.chat.id
        
    if not target_id:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Usage:</b>\n"
            f"• Send <code>/delchat</code> inside the user's chat in Telegraph.\n"
            f"• Or send <code>/delchat [User_ID]</code></blockquote>",
            parse_mode=ParseMode.HTML
        )

    try:
        await message.delete()
    except Exception:
        pass
        
    sweep_up_to = message.id if message.chat.id == target_id else None
    count = await clear_user_history_both_sides(client, target_id, sweep_up_to)
    
    if message.chat.id != target_id:
        await client.send_message(
            message.chat.id,
            f"<blockquote>{pe('trash', '🗑️')} <b>Cleared chat from both sides for user <code>{target_id}</code>!</b>\n"
            f"{pe('check', '✨')} <i>(/start command kept safe)</i></blockquote>",
            parse_mode=ParseMode.HTML
        )

@Client.on_callback_query(filters.regex("^cb_del_all_confirm$") & is_owner_or_admin)
async def confirm_del_all_chats(client: Client, query: CallbackQuery):
    markup = InlineKeyboardMarkup([
        [btn("Yes, Delete ALL Chats", "cb_del_all_execute", "trash", "🗑️", ButtonStyle.DANGER)],
        [btn("Cancel", "cb_settings", "back", "⬅️")]
    ])
    text = (
        f"<blockquote>{pe('ban', '⚠️')} <b>Aʀᴇ ʏᴏᴜ sᴜʀᴇ?</b>\n\n"
        f"This will permanently delete <b>ALL active chat histories</b> from both sides across all users (keeping <code>/start</code> safe)!</blockquote>"
    )
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^cb_del_all_execute$") & is_owner_or_admin)
async def execute_del_all_chats(client: Client, query: CallbackQuery):
    await query.answer("🔄 Wiping all chats from both sides...", show_alert=False)
    all_tracked_users = list(CHAT_HISTORY.keys())
    total_wiped = 0
    
    for uid in all_tracked_users:
        total_wiped += await clear_user_history_both_sides(client, uid)
        await asyncio.sleep(0.15)
        
    text = (
        f"<blockquote>{pe('check', '✅')} <b>Aʟʟ Cʜᴀᴛs Wɪᴘᴇᴅ!</b>\n\n"
        f"Deleted <code>{total_wiped}</code> messages across <code>{len(all_tracked_users)}</code> user chats from both sides (<code>/start</code> kept intact).</blockquote>"
    )
    markup = InlineKeyboardMarkup([[btn("Back to Home", "start_menu", "back", "⬅️")]])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
