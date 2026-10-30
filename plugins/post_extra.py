import asyncio
from pyrogram import Client, filters
from pyrogram.types import (
    Message, CallbackQuery, ChatMemberUpdated,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from pyrogram.enums import ChatMemberStatus, ParseMode
from pyrogram.errors import FloodWait, ChatAdminRequired

from database.database import get_channels
from helper_func import is_owner_or_admin
from plugins.feature import POST_STATE, preview_markup as post_actions_markup

# ==========================================
# 1️⃣ WELCOME & LEAVE SYSTEM
# ==========================================

# Settings Memory (In future, move this to DB)
WELCOME_SETTINGS = {
    "is_active": True,
    "welcome_text": "<b>👋 ᴡᴇʟᴄᴏᴍᴇ {mention} ᴛᴏ {title}!</b>",
    "leave_text": "<b>😢 {mention} ʟᴇғᴛ {title}. ᴡᴇ ᴡɪʟʟ ᴍɪss ʏᴏᴜ!</b>"
}

# --- UI TOGGLE LOGIC ---
@Client.on_callback_query(filters.regex("^(welcome_msg|leave_msg)$") & is_owner_or_admin)
async def welcome_ui(client: Client, query: CallbackQuery):
    status = "🟢 ON" if WELCOME_SETTINGS["is_active"] else "🔴 OFF"
    
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"Toggle System: {status}", callback_data="toggle_welcome")],
        [InlineKeyboardButton("⬅️ Back", callback_data="start_menu"), InlineKeyboardButton("✖️ Close", callback_data="close")]
    ])
    
    text = (
        "<b>👋 Wᴇʟᴄᴏᴍᴇ & Lᴇᴀᴠᴇ Sᴇᴛᴛɪɴɢs</b>\n\n"
        "Here you can turn the Auto-Welcome and Auto-Leave messages ON or OFF for all your connected channels.\n"
        "(Custom text customization can be added in DB later)."
    )
    
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^toggle_welcome$") & is_owner_or_admin)
async def toggle_welcome_system(client: Client, query: CallbackQuery):
    WELCOME_SETTINGS["is_active"] = not WELCOME_SETTINGS["is_active"]
    await welcome_ui(client, query)

# --- ACTUAL EVENT TRACKER (Group=1 to avoid clashing with feature.py) ---
@Client.on_chat_member_updated(filters.channel, group=1)
async def handle_new_members(client: Client, update: ChatMemberUpdated):
    if not WELCOME_SETTINGS["is_active"]:
        return
        
    chat_id = update.chat.id
    active_channels = await get_channels()
    if chat_id not in active_channels:
        return
        
    new_member = update.new_chat_member
    old_member = update.old_chat_member
    
    user = (new_member.user if new_member else old_member.user) if (new_member or old_member) else None
    if not user or user.is_bot:
        return
        
    user_mention = user.mention
    chat_title = update.chat.title
    
    try:
        if new_member and new_member.status == ChatMemberStatus.MEMBER and (not old_member or old_member.status == ChatMemberStatus.LEFT):
            text = WELCOME_SETTINGS["welcome_text"].format(mention=user_mention, title=chat_title)
            msg = await client.send_message(chat_id, text, parse_mode=ParseMode.HTML)
            asyncio.create_task(auto_delete_msg(msg, 120))
            
        elif new_member and new_member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
            text = WELCOME_SETTINGS["leave_text"].format(mention=user_mention, title=chat_title)
            msg = await client.send_message(chat_id, text, parse_mode=ParseMode.HTML)
            asyncio.create_task(auto_delete_msg(msg, 120))
            
    except Exception as e:
        print(f"Welcome Msg Error in {chat_id}: {e}")

async def auto_delete_msg(message, delay_seconds):
    await asyncio.sleep(delay_seconds)
    try:
        await message.delete()
    except Exception:
        pass


# ==========================================
# 2️⃣ PIN POST FEATURE
# ==========================================
@Client.on_callback_query(filters.regex("^pin_post$"))
async def execute_pin_post(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    
    if user_id not in POST_STATE or "message_obj" not in POST_STATE[user_id]:
        return await query.answer("❌ No post found in memory!", show_alert=True)
        
    channels = await get_channels()
    if not channels:
        return await query.answer("❌ No channels connected!", show_alert=True)
        
    await query.message.edit_text("<blockquote><i>📌 Sending and Pinning post in channels...</i></blockquote>", parse_mode=ParseMode.HTML)
    
    post_data = POST_STATE[user_id]
    msg_to_send = post_data["message_obj"]
    buttons = post_data.get("buttons")
    
    success = 0
    for ch_id in channels:
        try:
            sent_msg = await msg_to_send.copy(chat_id=ch_id, reply_markup=buttons)
            await sent_msg.pin(both_sides=True)
            success += 1
        except Exception as e:
            print(f"Failed to pin in {ch_id}: {e}")
            
    del POST_STATE[user_id]
    await query.message.edit_text(f"<b>✅ Pᴏsᴛ Sᴇɴᴛ & Pɪɴɴᴇᴅ ɪɴ {success} Cʜᴀɴɴᴇʟs!</b>", parse_mode=ParseMode.HTML)


# ==========================================
# 3️⃣ SCHEDULE POST & DELETE FEATURE
# ==========================================
@Client.on_callback_query(filters.regex("^(schedule_post|schedule_del)$"))
async def ask_schedule_time(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    action = query.data
    
    if user_id not in POST_STATE:
        return await query.answer("❌ No post found in memory!", show_alert=True)
        
    POST_STATE[user_id]["state"] = f"WAITING_FOR_TIME_{action}"
    
    text = (
        "<b>⏰ Sᴇᴛ Sᴄʜᴇᴅᴜʟᴇ Tɪᴍᴇ</b>\n\n"
        "Send the delay time in minutes. For example:\n"
        "<code>10</code> (For 10 minutes)\n"
        "<code>60</code> (For 1 hour)\n\n"
        "<i>(Send 'cancel' to abort)</i>"
    )
    await query.message.edit_text(text, parse_mode=ParseMode.HTML)

@Client.on_message(filters.private & is_owner_or_admin, group=-2)
async def catch_schedule_time(client: Client, message: Message):
    user_id = message.from_user.id
    
    if user_id not in POST_STATE:
        return
        
    state = POST_STATE[user_id].get("state", "")
    if not state.startswith("WAITING_FOR_TIME_"):
        return
        
    if message.text.lower() == "cancel":
        POST_STATE[user_id]["state"] = "READY_TO_POST"
        await message.reply("Cancelled schedule.", reply_markup=post_actions_markup())
        return message.stop_propagation()

    try:
        minutes = int(message.text)
        seconds = minutes * 60
    except ValueError:
        await message.reply("❌ Invalid format! Send numbers only (e.g., 10)")
        return message.stop_propagation()

    action = "schedule_post" if "schedule_post" in state else "schedule_del"
    post_data = POST_STATE.pop(user_id) 
    
    if action == "schedule_post":
        await message.reply(f"<b>✅ Pᴏsᴛ Sᴄʜᴇᴅᴜʟᴇᴅ!</b>\nIt will be sent automatically after {minutes} minutes.", parse_mode=ParseMode.HTML)
        asyncio.create_task(background_post_sender(client, post_data, seconds))
    else:
        await message.reply(f"<b>✅ Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ Sᴄʜᴇᴅᴜʟᴇᴅ!</b>\nPost will be sent now and deleted after {minutes} minutes.", parse_mode=ParseMode.HTML)
        asyncio.create_task(background_post_deleter(client, post_data, seconds))
        
    message.stop_propagation()

# --- BACKGROUND TASKS ---
async def background_post_sender(client, post_data, delay_seconds):
    await asyncio.sleep(delay_seconds)
    msg_to_send = post_data["message_obj"]
    buttons = post_data.get("buttons")
    channels = await get_channels()
    
    for ch_id in channels:
        try:
            await msg_to_send.copy(chat_id=ch_id, reply_markup=buttons)
        except Exception:
            pass
        await asyncio.sleep(0.5)

async def background_post_deleter(client, post_data, delay_seconds):
    msg_to_send = post_data["message_obj"]
    buttons = post_data.get("buttons")
    channels = await get_channels()
    
    sent_messages = []
    for ch_id in channels:
        try:
            m = await msg_to_send.copy(chat_id=ch_id, reply_markup=buttons)
            sent_messages.append(m)
        except Exception:
            pass
        await asyncio.sleep(0.5)
        
    await asyncio.sleep(delay_seconds)
    
    for m in sent_messages:
        try:
            await m.delete()
        except Exception:
            pass
            
