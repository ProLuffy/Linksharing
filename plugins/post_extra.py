import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery
from pyrogram.enums import ParseMode
from pyrogram.errors import FloodWait, ChatAdminRequired

from database.database import get_channels
from helper_func import is_owner_or_admin
from plugins.feature import POST_STATE, post_actions_markup # Feature.py ki memory aur markup import kar rahe hain

# --- PIN POST FEATURE ---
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
            await sent_msg.pin(both_sides=True) # Yeh msg ko pin kar dega
            success += 1
        except Exception as e:
            print(f"Failed to pin in {ch_id}: {e}")
            
    del POST_STATE[user_id]
    await query.message.edit_text(f"<b>✅ Pᴏsᴛ Sᴇɴᴛ & Pɪɴɴᴇᴅ ɪɴ {success} Cʜᴀɴɴᴇʟs!</b>", parse_mode=ParseMode.HTML)


# --- SCHEDULE POST FEATURE ---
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

# Catch the time input for Scheduler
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
    post_data = POST_STATE.pop(user_id) # Memory se nikal kar local variable mein daal lo
    
    if action == "schedule_post":
        await message.reply(f"<b>✅ Pᴏsᴛ Sᴄʜᴇᴅᴜʟᴇᴅ!</b>\nIt will be sent automatically after {minutes} minutes.", parse_mode=ParseMode.HTML)
        # Background timer task start
        asyncio.create_task(background_post_sender(client, post_data, seconds))
    else:
        # Puraani post normal send hogi, par kuch time baad delete ho jayegi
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
    # Pehle post bhej do aur message IDs save kar lo
    for ch_id in channels:
        try:
            m = await msg_to_send.copy(chat_id=ch_id, reply_markup=buttons)
            sent_messages.append(m)
        except Exception:
            pass
        await asyncio.sleep(0.5)
        
    # Ab wait karo
    await asyncio.sleep(delay_seconds)
    
    # Time hone ke baad sab delete kar do
    for m in sent_messages:
        try:
            await m.delete()
        except Exception:
            pass
