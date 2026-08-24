import asyncio
from pyrogram import Client, filters
from pyrogram.types import ChatMemberUpdated, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.enums import ChatMemberStatus, ParseMode
from database.database import get_channels
from helper_func import is_owner_or_admin

WELCOME_SETTINGS = {
    "is_active": True,
    "welcome_text": "<blockquote><b>👋 ᴡᴇʟᴄᴏᴍᴇ {mention} ᴛᴏ {title}!</b></blockquote>",
    "leave_text": "<blockquote><b>😢 {mention} ʟᴇғᴛ {title}. ᴡᴇ ᴡɪʟʟ ᴍɪss ʏᴏᴜ!</b></blockquote>"
}

@Client.on_callback_query(filters.regex("^(welcome_msg|leave_msg)$") & is_owner_or_admin)
async def welcome_ui(client: Client, query: CallbackQuery):
    status = "🟢 ON" if WELCOME_SETTINGS["is_active"] else "🔴 OFF"
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"Toggle System: {status}", callback_data="toggle_welcome")],
        [InlineKeyboardButton("⬅️ Back", callback_data="start_menu"), InlineKeyboardButton("✖️ Close", callback_data="close")]
    ])
    text = "<blockquote><b>👋 Wᴇʟᴄᴏᴍᴇ & Lᴇᴀᴠᴇ Sᴇᴛᴛɪɴɢs</b>\n\nHere you can turn the Auto-Welcome and Auto-Leave messages ON or OFF for all your connected channels.</blockquote>"
    try: await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^toggle_welcome$") & is_owner_or_admin)
async def toggle_welcome_system(client: Client, query: CallbackQuery):
    WELCOME_SETTINGS["is_active"] = not WELCOME_SETTINGS["is_active"]
    await welcome_ui(client, query)

@Client.on_chat_member_updated(filters.channel, group=1)
async def handle_new_members(client: Client, update: ChatMemberUpdated):
    if not WELCOME_SETTINGS["is_active"]: return
    chat_id = update.chat.id
    active_channels = await get_channels()
    if chat_id not in active_channels: return
    new_member = update.new_chat_member
    old_member = update.old_chat_member
    user = (new_member.user if new_member else old_member.user) if (new_member or old_member) else None
    if not user or user.is_bot: return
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
    try: await message.delete()
    except: pass
        
