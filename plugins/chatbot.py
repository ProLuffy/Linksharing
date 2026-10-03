# +++ Made By Obito [@i_killed_my_clan] +++
import asyncio
from pyrogram import Client, filters
from pyrogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import UserIsBlocked

from database.database import (
    add_user, full_userbase, add_admin, remove_admin, list_admins
)
from helper_func import is_owner_or_admin
from config import OWNER_ID, DATABASE_CHANNEL
from plugins.start import get_ist_time, BOT_SETTINGS, admin_start_markup

# ==========================================
# 🧠 MEMORY & TRACKING STORES
# ==========================================
BANNED_USERS = set()

# Map: {(admin_id, admin_msg_id): user_id}
MSG_MAP = {} 

# Map: {user_id: {"user_msgs": [msg_ids], "admin_msgs": [(chat_id, msg_id)]}}
CHAT_HISTORY = {} 

ADMIN_INPUT_STATE = {}


# ==========================================
# 1️⃣ USER COUNT (/user & Button)
# ==========================================

@Client.on_message(filters.command(["user", "users"]) & filters.private & is_owner_or_admin)
async def user_count_cmd(client: Client, message: Message):
    users = await full_userbase()
    await message.reply(
        f"<blockquote><b>📊 Tᴏᴛᴀʟ Bᴏᴛ Usᴇʀs:</b> <code>{len(users)}</code>\n"
        f"<b>🚫 Bᴀɴɴᴇᴅ Usᴇʀs:</b> <code>{len(BANNED_USERS)}</code></blockquote>",
        parse_mode=ParseMode.HTML
    )

@Client.on_callback_query(filters.regex("^cb_user_count$") & is_owner_or_admin)
async def user_count_cb(client: Client, query: CallbackQuery):
    users = await full_userbase()
    text = (
        "<blockquote><b>📊 Bᴏᴛ Usᴇʀ Sᴛᴀᴛɪsᴛɪᴄs</b>\n\n"
        f"• <b>Total Users:</b> <code>{len(users)}</code>\n"
        f"• <b>Banned Users:</b> <code>{len(BANNED_USERS)}</code>\n"
        f"• <b>Active Tracked Chats:</b> <code>{len(CHAT_HISTORY)}</code></blockquote>"
    )
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Refresh", callback_data="cb_user_count")],
        [InlineKeyboardButton("⬅️ Back", callback_data="start_menu")]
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
        f"<blockquote><b>👥 Aᴅᴍɪɴ Pᴀɴᴇʟ ({len(admins)}/15)</b>\n\n"
        f"<b>👑 Owner ID:</b> <code>{OWNER_ID}</code>\n\n"
        f"<b>🛡️ Added Admins ({len(admins)}):</b>\n"
    )
    if not admins:
        text += "<i>No extra admins added yet.</i>"
    else:
        for idx, adm in enumerate(admins, 1):
            text += f"{idx}. <code>{adm}</code>\n"
    text += "\n<i>💡 You can also use /addadmin [ID] or /deladmin [ID]</i></blockquote>"
    
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Add Admin", callback_data="cb_add_admin", style=ButtonStyle.SUCCESS),
         InlineKeyboardButton("➖ Remove Admin", callback_data="cb_rem_admin", style=ButtonStyle.DANGER)],
        [InlineKeyboardButton("⬅️ Back to Home", callback_data="start_menu")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_message(filters.command(["addadmin", "deladmin", "removeadmin"]) & filters.private & filters.user(OWNER_ID))
async def admin_cmds(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply("<blockquote><b>⚠️ Usage:</b>\n<code>/addadmin [User_ID]</code>\n<code>/deladmin [User_ID]</code></blockquote>", parse_mode=ParseMode.HTML)
    try:
        target_id = int(message.command[1])
    except ValueError:
        return await message.reply("❌ Invalid User ID!")
        
    cmd = message.command[0].lower()
    admins = await list_admins()
    
    if cmd == "addadmin":
        if len(admins) >= 15:
            return await message.reply("<blockquote><b>❌ Limit Reached! You can only add up to 15 admins.</b></blockquote>", parse_mode=ParseMode.HTML)
        await add_admin(target_id)
        await message.reply(f"<blockquote><b>✅ User <code>{target_id}</code> added as Admin! ({len(admins)+1}/15)</b></blockquote>", parse_mode=ParseMode.HTML)
    else:
        await remove_admin(target_id)
        await message.reply(f"<blockquote><b>🗑️ User <code>{target_id}</code> removed from Admins!</b></blockquote>", parse_mode=ParseMode.HTML)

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
        "<blockquote><b>➕ Aᴅᴅ Nᴇᴡ Aᴅᴍɪɴ</b>\n\nSend the <b>User ID</b> of the user you want to make Admin:\n<i>(Send 'cancel' to abort)</i></blockquote>"
        if action == "ADD" else
        "<blockquote><b>➖ Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ</b>\n\nSend the <b>User ID</b> of the Admin you want to remove:\n<i>(Send 'cancel' to abort)</i></blockquote>"
    )
    markup = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Cancel", callback_data="cb_cancel_input")]])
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
        await message.reply("<blockquote><b>❌ Cancelled.</b></blockquote>", reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)
        return message.stop_propagation()
        
    try:
        target_id = int(message.text.strip())
    except Exception:
        await message.reply("<blockquote><b>❌ Invalid User ID! Use numbers only.</b></blockquote>", reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)
        return message.stop_propagation()
        
    if action == "ADD":
        admins = await list_admins()
        if len(admins) >= 15:
            await message.reply("<blockquote><b>❌ Cannot add more than 15 admins!</b></blockquote>", parse_mode=ParseMode.HTML)
        else:
            await add_admin(target_id)
            await message.reply(f"<blockquote><b>✅ User <code>{target_id}</code> added as Admin! ({len(admins)+1}/15)</b></blockquote>", reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)
    else:
        await remove_admin(target_id)
        await message.reply(f"<blockquote><b>🗑️ User <code>{target_id}</code> removed from Admins!</b></blockquote>", reply_markup=admin_start_markup(), parse_mode=ParseMode.HTML)
        
    message.stop_propagation()


# ==========================================
# 3️⃣ CHAT & REPLY + LOG CHANNEL + SEE ALL REPLIES
# ==========================================

def user_msg_control_markup(user_id: int):
    is_banned = user_id in BANNED_USERS
    ban_btn = (
        InlineKeyboardButton("🟢 Unban User", callback_data=f"cb_unban_{user_id}", style=ButtonStyle.SUCCESS)
        if is_banned else
        InlineKeyboardButton("🚫 Ban User", callback_data=f"cb_ban_{user_id}", style=ButtonStyle.DANGER)
    )
    return InlineKeyboardMarkup([
        [ban_btn, InlineKeyboardButton("🗑️ Delete Chat (Both Sides)", callback_data=f"cb_del_user_{user_id}")]
    ])

# 📩 Incoming Message from Normal User -> Send to Admins + Log Channel
@Client.on_message(filters.private & ~is_owner_or_admin & ~filters.command("start"), group=1)
async def handle_incoming_user_msg(client: Client, message: Message):
    user = message.from_user
    user_id = user.id
    
    if user_id in BANNED_USERS:
        return await message.reply("<blockquote><b>🚫 You are banned from messaging this bot.</b></blockquote>", parse_mode=ParseMode.HTML)
        
    await add_user(user_id)
    
    if user_id not in CHAT_HISTORY:
        CHAT_HISTORY[user_id] = {"user_msgs": [], "admin_msgs": []}
    CHAT_HISTORY[user_id]["user_msgs"].append(message.id)
    
    uname = f"@{user.username}" if user.username else "None"
    time_now = get_ist_time()
    
    header = (
        f"<blockquote><b>📩 Nᴇᴡ Mᴇssᴀɢᴇ Rᴇᴄᴇɪᴠᴇᴅ!</b>\n"
        f"<b>👤 User:</b> {user.mention}\n"
        f"<b>🆔 ID:</b> <code>{user_id}</code>\n"
        f"<b>🔗 Username:</b> {uname}\n"
        f"<b>⏰ Time:</b> <code>{time_now}</code>\n"
        f"<i>💡 Swipe & Reply to this message to answer.</i></blockquote>"
    )
    
    # 1. Send to all Admins & Owner
    admins = await list_admins()
    all_staff = set(admins + [OWNER_ID])
    
    for admin_id in all_staff:
        try:
            if message.media:
                orig_cap = message.caption.html if message.caption else ""
                full_cap = f"{header}\n\n<b>💬 Message:</b>\n{orig_cap}" if orig_cap else header
                sent = await message.copy(
                    chat_id=admin_id,
                    caption=full_cap,
                    reply_markup=user_msg_control_markup(user_id),
                    parse_mode=ParseMode.HTML
                )
            else:
                full_text = f"{header}\n\n<b>💬 Message:</b>\n{message.text.html}"
                sent = await client.send_message(
                    chat_id=admin_id,
                    text=full_text,
                    reply_markup=user_msg_control_markup(user_id),
                    parse_mode=ParseMode.HTML
                )
                
            MSG_MAP[(admin_id, sent.id)] = user_id
            CHAT_HISTORY[user_id]["admin_msgs"].append((admin_id, sent.id))
        except Exception:
            pass

    # 2. Send Detailed Log to DATABASE_CHANNEL (Log Channel)
    if BOT_SETTINGS.get("forward_to_log", True) and DATABASE_CHANNEL:
        try:
            if message.media:
                orig_cap = message.caption.html if message.caption else ""
                log_cap = f"{header}\n\n<b>💬 Content:</b>\n{orig_cap}" if orig_cap else header
                await message.copy(chat_id=DATABASE_CHANNEL, caption=log_cap, parse_mode=ParseMode.HTML)
            else:
                log_text = f"{header}\n\n<b>💬 Message:</b>\n{message.text.html}"
                await client.send_message(chat_id=DATABASE_CHANNEL, text=log_text, parse_mode=ParseMode.HTML)
        except Exception as e:
            print(f"Log Channel Error: {e}")


# 📤 Admin Replies to User -> Deliver to User + Show to All Other Admins + Log Channel
@Client.on_message(filters.private & is_owner_or_admin & filters.reply, group=2)
async def handle_admin_reply(client: Client, message: Message):
    # Ignore if it's a broadcast command reply
    if message.text and message.text.startswith(("/broadcast", "/dbroadcast")):
        return
        
    admin = message.from_user
    admin_id = admin.id
    replied_id = message.reply_to_message.id
    
    target_user_id = MSG_MAP.get((admin_id, replied_id))
    
    # Fallback ID extraction if bot restarted
    if not target_user_id:
        replied_text = message.reply_to_message.text or message.reply_to_message.caption or ""
        if "ID:" in replied_text:
            try:
                for line in replied_text.split("\n"):
                    if "ID:" in line:
                        target_user_id = int(line.split("ID:")[1].strip().split()[0])
                        break
            except Exception:
                pass
                
    if not target_user_id:
        return
        
    if target_user_id not in CHAT_HISTORY:
        CHAT_HISTORY[target_user_id] = {"user_msgs": [], "admin_msgs": []}
        
    time_now = get_ist_time()
    
    try:
        # 1. Send Reply to Target User
        sent_to_user = await message.copy(chat_id=target_user_id)
        CHAT_HISTORY[target_user_id]["user_msgs"].append(sent_to_user.id)
        CHAT_HISTORY[target_user_id]["admin_msgs"].append((admin_id, message.id))
        
        reply_confirm = await message.reply("<blockquote><b>✅ Reply Delivered!</b></blockquote>", parse_mode=ParseMode.HTML)
        CHAT_HISTORY[target_user_id]["admin_msgs"].append((admin_id, reply_confirm.id))
        
        # 2. 👁️ SEE ALL ADMIN REPLIES (Notify other admins + Log Channel)
        admins = await list_admins()
        all_staff = set(admins + [OWNER_ID])
        other_admins = [a for a in all_staff if a != admin_id]
        
        admin_uname = f"@{admin.username}" if admin.username else "None"
        log_header = (
            f"<blockquote><b>👁️️ Aᴅᴍɪɴ Rᴇᴘʟʏ Lᴏɢ</b>\n"
            f"<b>🛡️ Replied By:</b> {admin.mention} (<code>{admin_id}</code> | {admin_uname})\n"
            f"<b>🎯 To User ID:</b> <code>{target_user_id}</code>\n"
            f"<b>⏰ Time:</b> <code>{time_now}</code></blockquote>"
        )
        
        # Send to other admins
        for other_id in other_admins:
            try:
                if message.media:
                    cap = message.caption.html if message.caption else ""
                    m = await message.copy(chat_id=other_id, caption=f"{log_header}\n\n<b>💬 Reply:</b>\n{cap}", parse_mode=ParseMode.HTML)
                else:
                    m = await client.send_message(chat_id=other_id, text=f"{log_header}\n\n<b>💬 Reply:</b>\n{message.text.html}", parse_mode=ParseMode.HTML)
                CHAT_HISTORY[target_user_id]["admin_msgs"].append((other_id, m.id))
            except Exception:
                pass
                
        # Send to Log Channel
        if BOT_SETTINGS.get("forward_to_log", True) and DATABASE_CHANNEL:
            try:
                if message.media:
                    cap = message.caption.html if message.caption else ""
                    await message.copy(chat_id=DATABASE_CHANNEL, caption=f"{log_header}\n\n<b>💬 Reply:</b>\n{cap}", parse_mode=ParseMode.HTML)
                else:
                    await client.send_message(chat_id=DATABASE_CHANNEL, text=f"{log_header}\n\n<b>💬 Reply:</b>\n{message.text.html}", parse_mode=ParseMode.HTML)
            except Exception:
                pass
                    
    except UserIsBlocked:
        await message.reply("<blockquote><b>❌ Cannot send reply: The user has blocked the bot.</b></blockquote>", parse_mode=ParseMode.HTML)
    except Exception as e:
        await message.reply(f"<blockquote><b>❌ Error sending reply:</b> <code>{e}</code></blockquote>", parse_mode=ParseMode.HTML)


# ==========================================
# 4️⃣ BAN / UNBAN USER IN CHAT SEPARATELY
# ==========================================

@Client.on_callback_query(filters.regex("^cb_(ban|unban)_") & is_owner_or_admin)
async def toggle_ban_callback(client: Client, query: CallbackQuery):
    action, target_str = query.data.split("_")[1], query.data.split("_")[2]
    target_id = int(target_str)
    
    if action == "ban":
        BANNED_USERS.add(target_id)
        await query.answer(f"🚫 User {target_id} has been Banned!", show_alert=True)
    else:
        BANNED_USERS.discard(target_id)
        await query.answer(f"🟢 User {target_id} has been Unbanned!", show_alert=True)
        
    try:
        await query.message.edit_reply_markup(user_msg_control_markup(target_id))
    except Exception:
        pass

@Client.on_message(filters.command(["ban", "unban"]) & filters.private & is_owner_or_admin)
async def ban_unban_cmd(client: Client, message: Message):
    target_id = None
    if len(message.command) >= 2:
        try:
            target_id = int(message.command[1])
        except ValueError:
            return await message.reply("❌ Invalid User ID!")
    elif message.reply_to_message:
        target_id = MSG_MAP.get((message.from_user.id, message.reply_to_message.id))
        
    if not target_id:
        return await message.reply("<blockquote><b>⚠️ Usage:</b> Reply to a user's message or send <code>/ban [User_ID]</code> / <code>/unban [User_ID]</code></blockquote>", parse_mode=ParseMode.HTML)
        
    if message.command[0].lower() == "ban":
        BANNED_USERS.add(target_id)
        await message.reply(f"<blockquote><b>🚫 User <code>{target_id}</code> has been Banned!</b></blockquote>", parse_mode=ParseMode.HTML)
    else:
        BANNED_USERS.discard(target_id)
        await message.reply(f"<blockquote><b>🟢 User <code>{target_id}</code> has been Unbanned!</b></blockquote>", parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^cb_banned_list$") & is_owner_or_admin)
async def show_banned_list(client: Client, query: CallbackQuery):
    if not BANNED_USERS:
        return await query.answer("✅ No users are currently banned.", show_alert=True)
    text = "<blockquote><b>🚫 Bᴀɴɴᴇᴅ Usᴇʀs Lɪsᴛ:</b>\n\n" + "\n".join([f"• <code>{u}</code>" for u in BANNED_USERS]) + "\n\n<i>Use /unban [ID] to unban.</i></blockquote>"
    markup = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Back to Settings", callback_data="cb_settings")]])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 5️⃣ DELETE CHAT BOTH SIDES (SINGLE & ALL)
# ==========================================

async def clear_user_history_both_sides(client: Client, user_id: int):
    if user_id not in CHAT_HISTORY:
        return 0
    data = CHAT_HISTORY.pop(user_id)
    deleted_count = 0
    
    # 1. Delete from User's PM
    user_msg_ids = data.get("user_msgs", [])
    if user_msg_ids:
        try:
            await client.delete_messages(chat_id=user_id, message_ids=user_msg_ids)
            deleted_count += len(user_msg_ids)
        except Exception:
            pass
            
    # 2. Delete from Admins' PMs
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

# Delete Single User Chat via Button
@Client.on_callback_query(filters.regex("^cb_del_user_") & is_owner_or_admin)
async def del_single_user_chat_cb(client: Client, query: CallbackQuery):
    target_id = int(query.data.split("_")[-1])
    await query.answer("🗑️ Deleting chat for this user from both sides...", show_alert=False)
    await clear_user_history_both_sides(client, target_id)
    try:
        await query.message.delete()
    except Exception:
        pass

# Delete Single User Chat via Command (/delchat [user_id] or reply)
@Client.on_message(filters.command("delchat") & filters.private & is_owner_or_admin)
async def del_single_user_chat_cmd(client: Client, message: Message):
    target_id = None
    if len(message.command) >= 2:
        try:
            target_id = int(message.command[1])
        except ValueError:
            return await message.reply("❌ Invalid User ID!")
    elif message.reply_to_message:
        target_id = MSG_MAP.get((message.from_user.id, message.reply_to_message.id))
        
    if not target_id:
        return await message.reply("<blockquote><b>⚠️ Usage:</b> Reply to a user's message with <code>/delchat</code> or send <code>/delchat [User_ID]</code></blockquote>", parse_mode=ParseMode.HTML)
        
    count = await clear_user_history_both_sides(client, target_id)
    await message.reply(f"<blockquote><b>🗑️ Cleared <code>{count}</code> messages from both sides for user <code>{target_id}</code>!</b></blockquote>", parse_mode=ParseMode.HTML)

# Delete ALL Users Chat Confirmation
@Client.on_callback_query(filters.regex("^cb_del_all_confirm$") & is_owner_or_admin)
async def confirm_del_all_chats(client: Client, query: CallbackQuery):
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Yes, Delete ALL Chats", callback_data="cb_del_all_execute", style=ButtonStyle.DANGER)],
        [InlineKeyboardButton("⬅️ Cancel", callback_data="cb_settings")]
    ])
    text = "<blockquote><b>⚠️ Aʀᴇ ʏᴏᴜ sᴜʀᴇ?</b>\n\nThis will permanently delete <b>ALL active chat histories</b> from both the Users' side and Admins' side!</blockquote>"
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
        
    MSG_MAP.clear()
    text = f"<blockquote><b>✅ Aʟʟ Cʜᴀᴛs Wɪᴘᴇᴅ!</b>\n\nDeleted <code>{total_wiped}</code> messages across <code>{len(all_tracked_users)}</code> user chats from both sides.</blockquote>"
    markup = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Back to Home", callback_data="start_menu")]])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
