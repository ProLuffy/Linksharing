import asyncio
import pyromod.listen # Required for Ask function
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from bot import Bot
from config import START_PIC
from helper_func import is_owner_or_admin
from database.database import database

# Naya Database Collection Settings ke liye
db_settings = database['link_settings']

# Fetch Settings
async def get_del_settings():
    doc = await db_settings.find_one({"_id": "config"})
    if not doc:
        doc = {"expiry_mode": True, "expiry_time": 5}
        await db_settings.insert_one({"_id": "config", **doc})
    return doc

# Update Settings
async def update_del_setting(key, value):
    await db_settings.update_one({"_id": "config"}, {"$set": {key: value}}, upsert=True)

# Translator for Small Caps
def to_small_caps(text):
    normal = "abcdefghijklmnopqrstuvwxyz"
    small  = "ᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ"
    trans = str.maketrans(normal, small)
    return text.lower().translate(trans)

@Bot.on_message(filters.command('delete') & filters.private & is_owner_or_admin)
async def delete_cmd_panel(client: Bot, message: Message):
    settings = await get_del_settings()
    mode_text = "ᴏɴ" if settings['expiry_mode'] else "ᴏғғ"
    time_val = settings['expiry_time']
    
    caption = to_small_caps(f"⚙️ sᴇᴛᴛɪɴɢs ᴘᴀɴᴇʟ\n\nᴇxᴘɪʀʏ ᴍᴏᴅᴇ: {mode_text}\nᴇxᴘɪʀᴇ ᴛɪᴍᴇ: {time_val} ᴍɪɴs")
    
    buttons = [
        [InlineKeyboardButton("ᴇxᴘɪʀʏ ᴍᴏᴅᴇ", callback_data="del_mode"),
         InlineKeyboardButton("ᴇxᴘɪʀᴇ ᴛɪᴍᴇ", callback_data="del_time")],
        [InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]
    ]
    
    await message.reply_photo(
        photo=START_PIC,
        caption=f"<b>{caption}</b>",
        reply_markup=InlineKeyboardMarkup(buttons)
    )

@Bot.on_callback_query(filters.regex(r"^del_") & is_owner_or_admin)
async def delete_callbacks(client: Bot, query: CallbackQuery):
    data = query.data
    settings = await get_del_settings()
    
    if data == "del_main":
        mode_text = "ᴏɴ" if settings['expiry_mode'] else "ᴏғғ"
        time_val = settings['expiry_time']
        caption = to_small_caps(f"⚙️ sᴇᴛᴛɪɴɢs ᴘᴀɴᴇʟ\n\nᴇxᴘɪʀʏ ᴍᴏᴅᴇ: {mode_text}\nᴇxᴘɪʀᴇ ᴛɪᴍᴇ: {time_val} ᴍɪɴs")
        
        buttons = [
            [InlineKeyboardButton("ᴇxᴘɪʀʏ ᴍᴏᴅᴇ", callback_data="del_mode"),
             InlineKeyboardButton("ᴇxᴘɪʀᴇ ᴛɪᴍᴇ", callback_data="del_time")],
            [InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]
        ]
        await query.message.edit_caption(f"<b>{caption}</b>", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "del_mode":
        mode_text = "ᴏɴ" if settings['expiry_mode'] else "ᴏғғ"
        caption = to_small_caps(f"⚙️ ᴇxᴘɪʀʏ ᴍᴏᴅᴇ sᴇᴛᴛɪɴɢs\n\nᴄᴜʀʀᴇɴᴛ sᴛᴀᴛᴜs: {mode_text}")
        
        buttons = [
            [InlineKeyboardButton(f"ᴛᴏɢɢʟᴇ ᴍᴏᴅᴇ: {mode_text}", callback_data="del_toggle_mode")],
            [InlineKeyboardButton("‹ Bᴀᴄᴋ", callback_data="del_main"), InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]
        ]
        await query.message.edit_caption(f"<b>{caption}</b>", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "del_time":
        time_val = settings['expiry_time']
        caption = to_small_caps(f"⚙️ ᴇxᴘɪʀᴇ ᴛɪᴍᴇ sᴇᴛᴛɪɴɢs\n\nᴄᴜʀʀᴇɴᴛ ᴛɪᴍᴇ: {time_val} ᴍɪɴs")
        
        buttons = [
            [InlineKeyboardButton("sᴇᴛ ᴛɪᴍᴇʀ ⏱", callback_data="del_set_timer")],
            [InlineKeyboardButton("‹ Bᴀᴄᴋ", callback_data="del_main"), InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]
        ]
        await query.message.edit_caption(f"<b>{caption}</b>", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "del_toggle_mode":
        new_mode = not settings['expiry_mode']
        await update_del_setting("expiry_mode", new_mode)
        
        mode_text = "ᴏɴ" if new_mode else "ᴏғғ"
        caption = to_small_caps(f"⚙️ ᴇxᴘɪʀʏ ᴍᴏᴅᴇ sᴇᴛᴛɪɴɢs\n\nᴄᴜʀʀᴇɴᴛ sᴛᴀᴛᴜs: {mode_text}")
        
        buttons = [
            [InlineKeyboardButton(f"ᴛᴏɢɢʟᴇ ᴍᴏᴅᴇ: {mode_text}", callback_data="del_toggle_mode")],
            [InlineKeyboardButton("‹ Bᴀᴄᴋ", callback_data="del_main"), InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]
        ]
        await query.message.edit_caption(f"<b>{caption}</b>", reply_markup=InlineKeyboardMarkup(buttons))
        await query.answer(f"Expiry Mode set to {mode_text}!", show_alert=True)

    elif data == "del_set_timer":
        await query.message.delete() # Temporary delete UI to ask
        try:
            ask_msg = await query.message.chat.ask("<b>⏳ Send new expire time in minutes (e.g. 5, 10, 30):</b>", timeout=60)
            if ask_msg.text and ask_msg.text.isdigit():
                new_time = int(ask_msg.text)
                await update_del_setting("expiry_time", new_time)
                await ask_msg.reply("<b>✅ Expiry time updated successfully!\n👉 Send /delete to see changes.</b>")
            else:
                await ask_msg.reply("<b>❌ Invalid input. Please provide a valid number.</b>")
        except Exception as e:
            await client.send_message(query.message.chat.id, "<b>⏱ Time setting cancelled or timed out.</b>")
      
