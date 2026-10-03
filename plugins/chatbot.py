import uuid
import asyncio
from pyrogram import Client, filters
from pyrogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import UserIsBlocked

from database.database import (
    add_user, full_userbase, add_admin, remove_admin, list_admins,
    ban_user_db, unban_user_db, is_banned_db, get_banned_users, is_admin
)
from helper_func import is_owner_or_admin
from config import OWNER_ID, ADMINS, LOG_CHANNEL
from plugins.start import get_ist_time, BOT_SETTINGS, admin_start_markup, EMOJI, pe, btn

# ==========================================
# 🧠 MEMORY & TICKET TRACKING STORES
# ==========================================
MSG_TO_TICKET = {}
TICKETS = {}
CHAT_HISTORY = {} 
ACTIVE_REPLY_SESSION = {}
ADMIN_INPUT_STATE = {}


async def get_all_staff():
    db_admins = await list_admins()
    return set(db_admins + ADMINS + [OWNER_ID])

async def verify_staff_member(user_id: int) -> bool:
    if user_id == OWNER_ID or user_id in ADMINS:
        return True
    return await is_admin(user_id)


# ==========================================
# 🔍 NEW: /info COMMAND (GET FULL USER DETAILS)
# ==========================================

@Client.on_message(filters.command(["info", "whois"]) & (filters.private | filters.chat(LOG_CHANNEL)))
async def user_info_cmd(client: Client, message: Message):
    if message.from_user and not await verify_staff_member(message.from_user.id):
        return

    target_id = None
    ticket = None

    # 1. Check if command was used with an ID: /info 7155115243
    if len(message.command) >= 2:
        try:
            target_id = int(message.command[1])
        except ValueError:
            return await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Invalid User ID!</b></blockquote>", parse_mode=ParseMode.HTML)

    # 2. Check if replied to a user message in Bot DM or Log Channel
    elif message.reply_to_message:
        replied = message.reply_to_message
        t_id = MSG_TO_TICKET.get((message.chat.id, replied.id))
        
        # Also check if replied message has inline buttons containing user_id (cb_ban_7155115243_xxx)
        if not t_id and replied.reply_markup and replied.reply_markup.inline_keyboard:
            for row in replied.reply_markup.inline_keyboard:
                for b in row:
                    if b.callback_data and b.callback_data.startswith(("cb_ban_", "cb_unban_", "cb_del_user_")):
                        parts = b.callback_data.split("_")
                        for p in parts:
                            if p.isdigit() and len(p) >= 5:
                                target_id = int(p)
                                break
                    elif b.callback_data and b.callback_data.startswith(("cb_reply_", "cb_already_")):
                        t_id = b.callback_data.split("_")[-1]

        if t_id and t_id in TICKETS:
            ticket = TICKETS[t_id]
            target_id = ticket["user_id"]

    if not target_id:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️️')} <b>How to check User Info:</b>\n\n"
            f"• Swipe & Reply <code>/info</code> on any user message.\n"
            f"• Or send <code>/info [User_ID]</code> directly.</blockquote>",
            parse_mode=ParseMode.HTML
        )

    # Fetch live details from Telegram or fallback to Ticket memory
    try:
        tg_user = await client.get_users(target_id)
        full_name = f"{tg_user.first_name or ''} {tg_user.last_name or ''}".strip()
        mention = tg_user.mention
        uname = f"@{tg_user.username}" if tg_user.username else "None"
        dc_id = getattr(tg_user, "dc_id", "Unknown")
    except Exception:
        full_name = ticket.get("user_name", "Unknown User") if ticket else "Unknown User"
        mention = f"<a href='tg://user?id={target_id}'>{full_name}</a>"
        uname = ticket.get("username", "None") if ticket else "None"
        dc_id = "N/A"

    is_banned = await is_banned_db(target_id)
    ban_status = f"{pe('ban', '🚫')} Banned" if is_banned else f"{pe('check', '🟢')} Active (Not Banned)"
    msg_time = ticket.get("time", get_ist_time()) if ticket else "N/A"
    replied_status = f"✅ Yes (by {ticket['replied_by']})" if (ticket and ticket.get("replied")) else "⏳ Pending Reply"
    msg_preview = ticket.get("text_preview", "Media / Message") if ticket else "Direct Lookup"

    info_text = (
        f"<blockquote>{pe('msg', '📩')} <b>Uѕᴇʀ Mᴇssᴀɢᴇ Iɴғᴏʀᴍᴀᴛɪᴏɴ</b>\n\n"
        f"{pe('admin', '👤')} <b>Name:</b> {mention} (<code>{full_name}</code>)\n"
        f"{pe('star', '🆔')} <b>User ID:</b> <code>{target_id}</code>\n"
        f"{pe('msg', '🔗')} <b>Username:</b> {uname}\n"
        f"{pe('settings', '🌐')} <b>Profile Link:</b> <a href='tg://user?id={target_id}'>Click Here</a>\n"
        f"{pe('timer', '⏰')} <b>Msg Time:</b> <code>{msg_time}</code>\n"
        f"{pe('eye', '📊')} <b>Status:</b> {ban_status}\n"
        f"{pe('reply', '💬')} <b>Reply Status:</b> {replied_status}\n\n"
        f"{pe('star', '📝')} <b>Msg Content:</b> <i>{msg_preview}</i></blockquote>"
    )

    info_msg = await message.reply(info_text, parse_mode=ParseMode.HTML)
    if target_id in CHAT_HISTORY and message.chat.id != LOG_CHANNEL:
        CHAT_HISTORY[target_id]["admin_msgs"].append((message.chat.id, info_msg.id))
        CHAT_HISTORY[target_id]["admin_msgs"].append((message.chat.id, message.id))


# ==========================================
# 1️⃣ USER COUNT (/user & Button)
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
# 2️⃣ ADD / REMOVE ADMIN IN BOT (UP TO 15)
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
# 3️⃣ TICKET MARKUP (EVERY BUTTON HAS EMOJI)
# ==========================================

async def build_ticket_markup(ticket_id: str, user_id: int):
    ticket = TICKETS.get(ticket_id, {})
    replied = ticket.get("replied", False)
    replied_by = ticket.get("replied_by", "Admin")
    is_banned = await is_banned_db(user_id)

    if replied:
        reply_btn = btn(f"Replied by {replied_by}", f"cb_already_{ticket_id}", "check", "✅", ButtonStyle.PRIMARY)
    else:
        reply_btn = btn("Reply to User", f"cb_reply_{ticket_id}", "reply", "💬", ButtonStyle.SUCCESS)

    ban_btn = (
        btn("Unban User", f"cb_unban_{user_id}_{ticket_id}", "check", "🟢", ButtonStyle.SUCCESS)
        if is_banned else
        btn("Ban User", f"cb_ban_{user_id}_{ticket_id}", "ban", "🚫", ButtonStyle.DANGER)
    )

    del_btn = btn("Delete Chat", f"cb_del_user_{user_id}", "trash", "🗑️", ButtonStyle.DANGER)

    return InlineKeyboardMarkup([
        [reply_btn],
        [ban_btn, del_btn]
    ])


# ==========================================
# 4️⃣ INCOMING USER MESSAGE -> CLEAN ADMIN DM (USE /info FOR DETAILS!)
# ==========================================

@Client.on_message(filters.private & ~is_owner_or_admin & ~filters.command("start"), group=1)
async def handle_incoming_user_msg(client: Client, message: Message):
    user = message.from_user
    user_id = user.id
    
    if await is_banned_db(user_id):
        return await message.reply(
            f"<blockquote>{pe('ban', '🚫')} <b>You are banned from messaging this bot.</b></blockquote>",
            parse_mode=ParseMode.HTML
        )
        
    await add_user(user_id)
    
    if user_id not in CHAT_HISTORY:
        CHAT_HISTORY[user_id] = {"user_msgs": [], "admin_msgs": []}
    CHAT_HISTORY[user_id]["user_msgs"].append(message.id)
    
    uname = f"@{user.username}" if user.username else "None"
    time_now = get_ist_time()
    raw_preview = (message.text or message.caption or "Media File")[:100]
    
    ticket_id = str(uuid.uuid4())[:8]
    TICKETS[ticket_id] = {
        "user_id": user_id,
        "user_msg_id": message.id,
        "user_name": user.first_name,
        "username": uname,
        "time": time_now,
        "text_preview": raw_preview,
        "replied": False,
        "replied_by": None,
        "copies": []
    }
    
    markup = await build_ticket_markup(ticket_id, user_id)
    all_staff = await get_all_staff()
    
    # 1. Send CLEAN Message to all Admins & Owner in Bot DM (Reply /info to see full user details!)
    for admin_id in all_staff:
        try:
            sent = await message.copy(
                chat_id=admin_id,
                reply_markup=markup
            )
            MSG_TO_TICKET[(admin_id, sent.id)] = ticket_id
            TICKETS[ticket_id]["copies"].append((admin_id, sent.id))
            CHAT_HISTORY[user_id]["admin_msgs"].append((admin_id, sent.id))
        except Exception:
            pass

    # 2. Send Detailed Log to LOG_CHANNEL (Only if enabled in Settings)
    if BOT_SETTINGS.get("forward_to_log", False) and LOG_CHANNEL:
        header = (
            f"<blockquote>{pe('msg', '📩')} <b>Nᴇᴡ Mᴇssᴀɢᴇ Fʀᴏᴍ Usᴇʀ!</b>\n"
            f"{pe('admin', '👤')} <b>Name:</b> {user.mention}\n"
            f"{pe('star', '🆔')} <b>ID:</b> <code>{user_id}</code>\n"
            f"{pe('msg', '🔗')} <b>Username:</b> {uname}\n"
            f"{pe('timer', '⏰')} <b>Time:</b> <code>{time_now}</code></blockquote>"
        )
        try:
            if message.media:
                orig_cap = message.caption.html if message.caption else ""
                log_cap = f"{header}\n\n{pe('star', '💬')} <b>Message:</b>\n{orig_cap}" if orig_cap else header
                log_sent = await message.copy(chat_id=LOG_CHANNEL, caption=log_cap, reply_markup=markup, parse_mode=ParseMode.HTML)
            else:
                log_text = f"{header}\n\n{pe('star', '💬')} <b>Message:</b>\n{message.text.html}"
                log_sent = await client.send_message(chat_id=LOG_CHANNEL, text=log_text, reply_markup=markup, parse_mode=ParseMode.HTML)
                
            MSG_TO_TICKET[(LOG_CHANNEL, log_sent.id)] = ticket_id
            TICKETS[ticket_id]["copies"].append((LOG_CHANNEL, log_sent.id))
        except Exception as e:
            print(f"Log Channel Error: {e}")


# ==========================================
# 5️⃣ REPLY EXECUTION (CLEAN NATURAL REPLY TO USER)
# ==========================================

async def process_and_deliver_reply(client: Client, admin_name: str, admin_id: int, ticket_id: str, reply_msg: Message):
    ticket = TICKETS.get(ticket_id)
    if not ticket:
        return await reply_msg.reply(f"<blockquote>{pe('cross', '❌')} <b>Ticket expired or not found!</b></blockquote>", parse_mode=ParseMode.HTML)

    # 🔒 1-Reply Lock Check
    if ticket["replied"]:
        return await reply_msg.reply(
            f"<blockquote>{pe('ban', '⚠️')} <b>Already Replied!</b>\n"
            f"This message was already answered by <b>{ticket['replied_by']}</b>. Only 1 reply per message is allowed!</blockquote>",
            parse_mode=ParseMode.HTML
        )

    target_user_id = ticket["user_id"]
    user_orig_msg_id = ticket.get("user_msg_id")
    
    if target_user_id not in CHAT_HISTORY:
        CHAT_HISTORY[target_user_id] = {"user_msgs": [], "admin_msgs": []}

    try:
        # 1. Deliver CLEAN reply to User (Quotes user's original message!)
        try:
            sent_to_user = await reply_msg.copy(
                chat_id=target_user_id,
                reply_to_message_id=user_orig_msg_id
            )
        except Exception:
            sent_to_user = await reply_msg.copy(chat_id=target_user_id)

        # Lock Ticket immediately!
        ticket["replied"] = True
        ticket["replied_by"] = admin_name

        CHAT_HISTORY[target_user_id]["user_msgs"].append(sent_to_user.id)
        if reply_msg.chat.id != LOG_CHANNEL:
            CHAT_HISTORY[target_user_id]["admin_msgs"].append((reply_msg.chat.id, reply_msg.id))

        # 2. Update Buttons on ALL Admin Copies & Log Channel Copy to show "✅ Replied by [Admin]"
        updated_markup = await build_ticket_markup(ticket_id, target_user_id)
        for c_id, m_id in ticket["copies"]:
            try:
                await client.edit_message_reply_markup(chat_id=c_id, message_id=m_id, reply_markup=updated_markup)
            except Exception:
                pass

        # 3. Confirm in Admin DM
        confirm = await reply_msg.reply(
            f"<blockquote>{pe('check', '✅')} <b>Reply Sent!</b></blockquote>",
            parse_mode=ParseMode.HTML
        )
        if reply_msg.chat.id != LOG_CHANNEL:
            CHAT_HISTORY[target_user_id]["admin_msgs"].append((reply_msg.chat.id, confirm.id))

        # 4. 👁️ Notify ALL OTHER ADMINS what was replied
        all_staff = await get_all_staff()
        other_admins = [a for a in all_staff if a != admin_id]
        time_now = get_ist_time()

        log_header = (
            f"<blockquote>{pe('eye', '👁️')} <b>Aᴅᴍɪɴ Rᴇᴘʟʏ Aʟᴇʀᴛ</b>\n"
            f"{pe('admin', '🛡️')} <b>Replied By:</b> <b>{admin_name}</b> (<code>{admin_id}</code>)\n"
            f"{pe('star', '🎯')} <b>To User ID:</b> <code>{target_user_id}</code>\n"
            f"{pe('timer', '⏰')} <b>Time:</b> <code>{time_now}</code></blockquote>"
        )

        for other_id in other_admins:
            try:
                if reply_msg.media:
                    cap = reply_msg.caption.html if reply_msg.caption else ""
                    m = await reply_msg.copy(chat_id=other_id, caption=f"{log_header}\n\n{pe('msg', '💬')} <b>Reply Sent:</b>\n{cap}", parse_mode=ParseMode.HTML)
                else:
                    m = await client.send_message(chat_id=other_id, text=f"{log_header}\n\n{pe('msg', '💬')} <b>Reply Sent:</b>\n{reply_msg.text.html}", parse_mode=ParseMode.HTML)
                CHAT_HISTORY[target_user_id]["admin_msgs"].append((other_id, m.id))
            except Exception:
                pass

        if BOT_SETTINGS.get("forward_to_log", False) and LOG_CHANNEL and reply_msg.chat.id != LOG_CHANNEL:
            try:
                if reply_msg.media:
                    cap = reply_msg.caption.html if reply_msg.caption else ""
                    await reply_msg.copy(chat_id=LOG_CHANNEL, caption=f"{log_header}\n\n{pe('msg', '💬')} <b>Reply Sent:</b>\n{cap}", parse_mode=ParseMode.HTML)
                else:
                    await client.send_message(chat_id=LOG_CHANNEL, text=f"{log_header}\n\n{pe('msg', '💬')} <b>Reply Sent:</b>\n{reply_msg.text.html}", parse_mode=ParseMode.HTML)
            except Exception:
                pass

    except UserIsBlocked:
        await reply_msg.reply(f"<blockquote>{pe('cross', '❌')} <b>Cannot send reply: User has blocked the bot.</b></blockquote>", parse_mode=ParseMode.HTML)
    except Exception as e:
        await reply_msg.reply(f"<blockquote>{pe('cross', '❌')} <b>Error sending reply:</b> <code>{e}</code></blockquote>", parse_mode=ParseMode.HTML)


# --- METHOD A: Click "💬 Reply to User" Button ---
@Client.on_callback_query(filters.regex("^cb_already_"))
async def already_replied_alert(client: Client, query: CallbackQuery):
    ticket_id = query.data.split("_")[-1]
    ticket = TICKETS.get(ticket_id, {})
    replied_by = ticket.get("replied_by", "an Admin")
    await query.answer(f"🔒 This message was already answered by {replied_by}!", show_alert=True)

@Client.on_callback_query(filters.regex("^cb_reply_"))
async def start_button_reply_session(client: Client, query: CallbackQuery):
    if not await verify_staff_member(query.from_user.id):
        return await query.answer("🚫 Access Denied! You are not an Admin.", show_alert=True)

    ticket_id = query.data.split("_")[-1]
    ticket = TICKETS.get(ticket_id)
    if not ticket:
        return await query.answer("❌ Ticket expired from memory! Swipe & Reply to the message instead.", show_alert=True)

    if ticket["replied"]:
        return await query.answer(f"⚠️ Already replied by {ticket['replied_by']}!", show_alert=True)

    cancel_markup = InlineKeyboardMarkup([[btn("Cancel Reply", f"cb_cancel_reply_{query.message.chat.id}", "cross", "✖️", ButtonStyle.DANGER)]])
    prompt_text = (
        f"<blockquote>{pe('reply', '💬')} <b>Rᴇᴘʟʏɪɴɢ ᴛᴏ Usᴇʀ <code>{ticket['user_id']}</code></b>\n\n"
        f"{pe('star', '✨')} Send your message or media below:</blockquote>"
    )
    prompt_msg = await query.message.reply(prompt_text, reply_markup=cancel_markup, parse_mode=ParseMode.HTML)

    session_data = {
        "ticket_id": ticket_id,
        "admin_name": query.from_user.first_name,
        "admin_id": query.from_user.id,
        "prompt_id": prompt_msg.id
    }
    ACTIVE_REPLY_SESSION[query.message.chat.id] = session_data
    ACTIVE_REPLY_SESSION[query.from_user.id] = session_data
    await query.answer("💬 Send your reply now!", show_alert=False)

@Client.on_callback_query(filters.regex("^cb_cancel_reply_"))
async def cancel_reply_session_cb(client: Client, query: CallbackQuery):
    if not await verify_staff_member(query.from_user.id):
        return await query.answer("🚫 Only Admins can cancel!", show_alert=True)
    ACTIVE_REPLY_SESSION.pop(query.message.chat.id, None)
    ACTIVE_REPLY_SESSION.pop(query.from_user.id, None)
    await query.message.edit_text(f"<blockquote>{pe('cross', '❌')} <b>Reply session cancelled.</b></blockquote>", parse_mode=ParseMode.HTML)

# Catch Next Message when in ACTIVE_REPLY_SESSION
@Client.on_message((filters.private | filters.chat(LOG_CHANNEL)) & ~filters.command(["start", "cancel", "user", "users", "ban", "unban", "delchat", "broadcast", "dbroadcast", "addadmin", "deladmin", "id", "setemoji", "info", "whois"]), group=0)
async def catch_button_reply_msg(client: Client, message: Message):
    if message.reply_to_message and (message.chat.id, message.reply_to_message.id) in MSG_TO_TICKET:
        return

    session = None
    if message.chat.id in ACTIVE_REPLY_SESSION:
        session = ACTIVE_REPLY_SESSION.pop(message.chat.id)
        ACTIVE_REPLY_SESSION.pop(session["admin_id"], None)
    elif message.from_user and message.from_user.id in ACTIVE_REPLY_SESSION:
        session = ACTIVE_REPLY_SESSION.pop(message.from_user.id)
        ACTIVE_REPLY_SESSION.pop(LOG_CHANNEL, None)

    if not session:
        return

    if message.from_user and not await verify_staff_member(message.from_user.id):
        return

    admin_name = message.from_user.first_name if message.from_user else (message.author_signature or session["admin_name"])
    admin_id = message.from_user.id if message.from_user else session["admin_id"]

    await process_and_deliver_reply(client, admin_name, admin_id, session["ticket_id"], message)
    message.stop_propagation()


# --- METHOD B: Swipe & Reply in Admin Bot DM (or Log Channel) ---
@Client.on_message((filters.private | filters.chat(LOG_CHANNEL)) & filters.reply, group=2)
async def handle_swipe_reply(client: Client, message: Message):
    if message.text and message.text.startswith(("/", "!")):
        return

    replied_msg = message.reply_to_message
    ticket_id = MSG_TO_TICKET.get((message.chat.id, replied_msg.id))

    # Fallback: Extract user_id from inline buttons if bot restarted!
    if not ticket_id and replied_msg.reply_markup and replied_msg.reply_markup.inline_keyboard:
        for row in replied_msg.reply_markup.inline_keyboard:
            for b in row:
                if b.callback_data and b.callback_data.startswith(("cb_ban_", "cb_unban_")):
                    parts = b.callback_data.split("_")
                    if len(parts) >= 3 and parts[2].isdigit():
                        uid = int(parts[2])
                        ticket_id = parts[3] if len(parts) > 3 else f"legacy_{replied_msg.id}"
                        if ticket_id not in TICKETS:
                            TICKETS[ticket_id] = {"user_id": uid, "user_msg_id": None, "replied": False, "replied_by": None, "copies": [(message.chat.id, replied_msg.id)]}
                        break

    if not ticket_id:
        replied_text = replied_msg.text or replied_msg.caption or ""
        if "Rᴇᴘʟʏɪɴɢ ᴛᴏ Usᴇʀ" in replied_text or "REPLYING TO USER" in replied_text.upper():
            for num in replied_text.split():
                if num.isdigit() and len(num) >= 6:
                    uid = int(num)
                    ticket_id = f"prompt_{replied_msg.id}"
                    TICKETS[ticket_id] = {"user_id": uid, "user_msg_id": None, "replied": False, "replied_by": None, "copies": []}
                    break

    if not ticket_id:
        return

    if message.from_user:
        if not await verify_staff_member(message.from_user.id):
            return await message.reply(f"<blockquote>{pe('ban', '🚫')} <b>Access Denied! You are not an Admin of this bot.</b></blockquote>", parse_mode=ParseMode.HTML)
        admin_name = message.from_user.first_name
        admin_id = message.from_user.id
    elif message.chat.id == LOG_CHANNEL:
        admin_name = message.author_signature or "Channel Admin"
        admin_id = OWNER_ID
    else:
        return

    ACTIVE_REPLY_SESSION.pop(message.chat.id, None)
    ACTIVE_REPLY_SESSION.pop(admin_id, None)
    await process_and_deliver_reply(client, admin_name, admin_id, ticket_id, message)


# ==========================================
# 6️⃣ BAN / UNBAN USER (PM & LOG CHANNEL)
# ==========================================

@Client.on_callback_query(filters.regex("^cb_(ban|unban)_"))
async def toggle_ban_callback(client: Client, query: CallbackQuery):
    if not await verify_staff_member(query.from_user.id):
        return await query.answer("🚫 Only Admins can ban/unban users!", show_alert=True)

    parts = query.data.split("_")
    action = parts[1]
    target_id = int(parts[2])
    ticket_id = parts[3] if len(parts) > 3 else None
    
    if action == "ban":
        await ban_user_db(target_id)
        await query.answer(f"🚫 User {target_id} has been Banned!", show_alert=True)
    else:
        await unban_user_db(target_id)
        await query.answer(f"🟢 User {target_id} has been Unbanned!", show_alert=True)
        
    if ticket_id and ticket_id in TICKETS:
        new_markup = await build_ticket_markup(ticket_id, target_id)
        for c_id, m_id in TICKETS[ticket_id]["copies"]:
            try:
                await client.edit_message_reply_markup(chat_id=c_id, message_id=m_id, reply_markup=new_markup)
            except Exception:
                pass

@Client.on_message(filters.command(["ban", "unban"]) & (filters.private | filters.chat(LOG_CHANNEL)))
async def ban_unban_cmd(client: Client, message: Message):
    if message.from_user and not await verify_staff_member(message.from_user.id):
        return
    target_id = None
    if len(message.command) >= 2:
        try:
            target_id = int(message.command[1])
        except ValueError:
            return await message.reply(f"{pe('cross', '❌')} Invalid User ID!", parse_mode=ParseMode.HTML)
    elif message.reply_to_message:
        t_id = MSG_TO_TICKET.get((message.chat.id, message.reply_to_message.id))
        if t_id and t_id in TICKETS:
            target_id = TICKETS[t_id]["user_id"]
        
    if not target_id:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Usage:</b> Reply to a user's message or send <code>/ban [User_ID]</code> / <code>/unban [User_ID]</code></blockquote>",
            parse_mode=ParseMode.HTML
        )
        
    if message.command[0].lower() == "ban":
        await ban_user_db(target_id)
        await message.reply(f"<blockquote>{pe('ban', '🚫')} <b>User <code>{target_id}</code> has been Banned!</b></blockquote>", parse_mode=ParseMode.HTML)
    else:
        await unban_user_db(target_id)
        await message.reply(f"<blockquote>{pe('check', '🟢')} <b>User <code>{target_id}</code> has been Unbanned!</b></blockquote>", parse_mode=ParseMode.HTML)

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
# 7️⃣ DELETE CHAT BOTH SIDES (/start STAYS SAFE!)
# ==========================================

async def clear_user_history_both_sides(client: Client, user_id: int):
    if user_id not in CHAT_HISTORY:
        return 0
    data = CHAT_HISTORY.pop(user_id)
    deleted_count = 0
    
    user_msg_ids = data.get("user_msgs", [])
    if user_msg_ids:
        try:
            await client.delete_messages(chat_id=user_id, message_ids=user_msg_ids)
            deleted_count += len(user_msg_ids)
        except Exception:
            pass
            
    admin_msgs = data.get("admin_msgs", [])
    admin_grouped = {}
    for adm_id, m_id in admin_msgs:
        admin_grouped.setdefault(adm_id, []).append(m_id)
        
    for adm_id, m_ids in admin_grouped.items():
        try:
            await client.delete_messages(chat_id=adm_id, message_ids=m_ids)
            deleted_count += len(m_ids)
        except Exception:
            pass
            
    return deleted_count

@Client.on_callback_query(filters.regex("^cb_del_user_"))
async def del_single_user_chat_cb(client: Client, query: CallbackQuery):
    if not await verify_staff_member(query.from_user.id):
        return await query.answer("🚫 Only Admins can delete chats!", show_alert=True)

    target_id = int(query.data.split("_")[-1])
    await query.answer("🗑️ Deleting chat from both sides (keeping /start safe)...", show_alert=False)
    count = await clear_user_history_both_sides(client, target_id)
    
    if query.message.chat.id == LOG_CHANNEL:
        await query.answer(f"✅ Deleted {count} messages from both sides for user {target_id}!", show_alert=True)
    else:
        try:
            await query.message.delete()
        except Exception:
            pass

@Client.on_message(filters.command("delchat") & (filters.private | filters.chat(LOG_CHANNEL)))
async def del_single_user_chat_cmd(client: Client, message: Message):
    if message.from_user and not await verify_staff_member(message.from_user.id):
        return
    target_id = None
    if len(message.command) >= 2:
        try:
            target_id = int(message.command[1])
        except ValueError:
            return await message.reply(f"{pe('cross', '❌')} Invalid User ID!", parse_mode=ParseMode.HTML)
    elif message.reply_to_message:
        t_id = MSG_TO_TICKET.get((message.chat.id, message.reply_to_message.id))
        if t_id and t_id in TICKETS:
            target_id = TICKETS[t_id]["user_id"]
        
    if not target_id:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Usage:</b> Reply to a user's message with <code>/delchat</code> or send <code>/delchat [User_ID]</code></blockquote>",
            parse_mode=ParseMode.HTML
        )
        
    count = await clear_user_history_both_sides(client, target_id)
    await message.reply(
        f"<blockquote>{pe('trash', '🗑️')} <b>Cleared <code>{count}</code> messages from both sides for user <code>{target_id}</code>!</b>\n"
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
        f"This will permanently delete <b>ALL active chat histories</b> from both the Users' side and Admins' side (keeping <code>/start</code> safe)!</blockquote>"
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
