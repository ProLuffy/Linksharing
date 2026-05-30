# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ 
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, CallbackQuery
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import MessageNotModified
from pyrogram.types import InlineKeyboardButton as PyroButton

from bot import Bot
from config import START_PIC
from helper_func import is_owner_or_admin
from database.database import database

# --- NATIVE KURIGRAM COLORED BUTTONS ---
class Button(PyroButton):
    def __init__(self, text, callback_data=None, url=None, web_app=None,
                 login_url=None, user_id=None, switch_inline_query=None,
                 switch_inline_query_current_chat=None, callback_game=None,
                 requires_password=None, pay=None, copy_text=None,
                 icon_custom_emoji_id=None, style=None):
        if style is None:
            lower_text = text.lower()
            if any(x in lower_text for x in ["close", "cancel", "delete", "ban", "❌", "✖️", "back", "⬅️", "del", "remove", "➖", "🗑", "previous"]):
                style = ButtonStyle.DANGER
            elif any(x in lower_text for x in ["done", "download", "✅", "📥", "success", "add", "➕", "start", "join", "watch", "next", "proceed"]):
                style = ButtonStyle.SUCCESS
            else:
                style = ButtonStyle.PRIMARY

        super().__init__(text, callback_data=callback_data, url=url, web_app=web_app,
                         login_url=login_url, user_id=user_id, switch_inline_query=switch_inline_query,
                         switch_inline_query_current_chat=switch_inline_query_current_chat,
                         callback_game=callback_game, requires_password=requires_password,
                         pay=pay, copy_text=copy_text, icon_custom_emoji_id=icon_custom_emoji_id,
                         style=style)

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
        [Button("ᴇxᴘɪʀʏ ᴍᴏᴅᴇ", callback_data="del_mode", style=ButtonStyle.PRIMARY),
         Button("ᴇxᴘɪʀᴇ ᴛɪᴍᴇ", callback_data="del_time", style=ButtonStyle.PRIMARY)],
        [Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
    ]
    
    await message.reply_photo(
        photo=START_PIC,
        caption=f"<blockquote expandable><b>{caption}</b></blockquote>",
        reply_markup=InlineKeyboardMarkup(buttons),
        parse_mode=ParseMode.HTML
    )

@Bot.on_callback_query(filters.regex(r"^del_") & is_owner_or_admin)
async def delete_callbacks(client: Bot, query: CallbackQuery):
    data = query.data
    settings = await get_del_settings()
    
    try:
        if data == "del_main":
            mode_text = "ᴏɴ" if settings['expiry_mode'] else "ᴏғғ"
            time_val = settings['expiry_time']
            caption = to_small_caps(f"⚙️ sᴇᴛᴛɪɴɢs ᴘᴀɴᴇʟ\n\nᴇxᴘɪʀʏ ᴍᴏᴅᴇ: {mode_text}\nᴇxᴘɪʀᴇ ᴛɪᴍᴇ: {time_val} ᴍɪɴs")
            
            buttons = [
                [Button("ᴇxᴘɪʀʏ ᴍᴏᴅᴇ", callback_data="del_mode", style=ButtonStyle.PRIMARY),
                 Button("ᴇxᴘɪʀᴇ ᴛɪᴍᴇ", callback_data="del_time", style=ButtonStyle.PRIMARY)],
                [Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
            ]
            await query.message.edit_caption(f"<blockquote expandable><b>{caption}</b></blockquote>", reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

        elif data == "del_mode":
            mode_text = "ᴏɴ" if settings['expiry_mode'] else "ᴏғғ"
            caption = to_small_caps(f"⚙️ ᴇxᴘɪʀʏ ᴍᴏᴅᴇ sᴇᴛᴛɪɴɢs\n\nᴄᴜʀʀᴇɴᴛ sᴛᴀᴛᴜs: {mode_text}")
            
            buttons = [
                [Button(f"ᴛᴏɢɢʟᴇ ᴍᴏᴅᴇ: {mode_text}", callback_data="del_toggle_mode", style=ButtonStyle.SUCCESS if settings['expiry_mode'] else ButtonStyle.DANGER)],
                [Button("‹ Bᴀᴄᴋ", callback_data="del_main", style=ButtonStyle.PRIMARY), Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
            ]
            await query.message.edit_caption(f"<blockquote expandable><b>{caption}</b></blockquote>", reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

        elif data == "del_time":
            time_val = settings['expiry_time']
            caption = to_small_caps(f"⚙️ ᴇxᴘɪʀᴇ ᴛɪᴍᴇ sᴇᴛᴛɪɴɢs\n\nᴄᴜʀʀᴇɴᴛ ᴛɪᴍᴇ: {time_val} ᴍɪɴs")
            
            buttons = [
                [Button("sᴇᴛ ᴛɪᴍᴇʀ ⏱", callback_data="del_set_timer", style=ButtonStyle.SUCCESS)],
                [Button("‹ Bᴀᴄᴋ", callback_data="del_main", style=ButtonStyle.PRIMARY), Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
            ]
            await query.message.edit_caption(f"<blockquote expandable><b>{caption}</b></blockquote>", reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

        elif data == "del_toggle_mode":
            new_mode = not settings['expiry_mode']
            await update_del_setting("expiry_mode", new_mode)
            
            mode_text = "ᴏɴ" if new_mode else "ᴏғғ"
            caption = to_small_caps(f"⚙️ ᴇxᴘɪʀʏ ᴍᴏᴅᴇ sᴇᴛᴛɪɴɢs\n\nᴄᴜʀʀᴇɴᴛ sᴛᴀᴛᴜs: {mode_text}")
            
            buttons = [
                [Button(f"ᴛᴏɢɢʟᴇ ᴍᴏᴅᴇ: {mode_text}", callback_data="del_toggle_mode", style=ButtonStyle.SUCCESS if new_mode else ButtonStyle.DANGER)],
                [Button("‹ Bᴀᴄᴋ", callback_data="del_main", style=ButtonStyle.PRIMARY), Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
            ]
            await query.message.edit_caption(f"<blockquote expandable><b>{caption}</b></blockquote>", reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
            await query.answer(f"Expiry Mode set to {mode_text}!", show_alert=True)

        elif data == "del_set_timer":
            await query.message.delete() # Temporary delete UI to ask
            try:
                ask_msg = await query.message.chat.ask("<blockquote><b>⏳ Sᴇɴᴅ ɴᴇᴡ ᴇxᴘɪʀᴇ ᴛɪᴍᴇ ɪɴ ᴍɪɴᴜᴛᴇs (ᴇ.ɢ. 5, 10, 30):</b></blockquote>", timeout=60)
                if ask_msg.text and ask_msg.text.isdigit():
                    new_time = int(ask_msg.text)
                    await update_del_setting("expiry_time", new_time)
                    await ask_msg.reply("<blockquote><b>✅ Exᴘɪʀʏ ᴛɪᴍᴇ ᴜᴘᴅᴀᴛᴇᴅ sᴜᴄᴄᴇssғᴜʟʟʏ!</b>\n👉 Sᴇɴᴅ /delete ᴛᴏ sᴇᴇ ᴄʜᴀɴɢᴇs.</blockquote>", parse_mode=ParseMode.HTML)
                else:
                    await ask_msg.reply("<blockquote><b>❌ Iɴᴠᴀʟɪᴅ ɪɴᴘᴜᴛ. Pʟᴇᴀsᴇ ᴘʀᴏᴠɪᴅᴇ ᴀ ᴠᴀʟɪᴅ ɴᴜᴍʙᴇʀ.</b></blockquote>", parse_mode=ParseMode.HTML)
            except Exception as e:
                await client.send_message(query.message.chat.id, "<blockquote><b>⏱ Tɪᴍᴇ sᴇᴛᴛɪɴɢ ᴄᴀɴᴄᴇʟʟᴇᴅ ᴏʀ ᴛɪᴍᴇᴅ ᴏᴜᴛ.</b></blockquote>", parse_mode=ParseMode.HTML)
    except MessageNotModified:
        pass
        
