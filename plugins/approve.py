# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ 
import os
import asyncio
import config
from pyrogram import Client, filters
from pyrogram.types import Message, User, ChatJoinRequest, ChatMemberUpdated, InlineKeyboardMarkup
from pyrogram.enums import ChatMemberStatus, ParseMode, ButtonStyle
from pyrogram.types import InlineKeyboardButton as PyroButton

from database.database import set_approval_off, is_approval_off, database
from helper_func import is_owner_or_admin
from bot import Bot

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

APPROVAL_WAIT_TIME = 2
AUTO_APPROVE_ENABLED = True

# Naya Collection: Pending aur joined users ka access record karne ke liye
req_db = database['pending_requests']

# --- 1. LEAVE KARNE PAR ACCESS HATANE KA LOGIC ---
@Bot.on_chat_member_updated()
async def handle_Chatmembers(client: Bot, update: ChatMemberUpdated):
    chat_id = update.chat.id
    
    # Agar chat member ka status update hota hai
    new_member = update.new_chat_member
    if not new_member:
        return
        
    # Agar user leave karta hai ya ban hota hai
    if new_member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
        user_id = new_member.user.id
        # Database se uska access hamesha ke liye delete kar do
        await req_db.update_one(
            {"user_id": user_id},
            {"$pull": {"channels": chat_id}}
        )

# --- 2. JOIN REQUEST AANE PAR ACCESS DENE KA LOGIC ---
@Bot.on_chat_join_request(filters.group | filters.channel)
async def autoapprove(client: Bot, message: ChatJoinRequest):
    global AUTO_APPROVE_ENABLED

    chat = message.chat
    user = message.from_user

    # 1. DATABASE ME SAVE KARO (Taki bina approve hue 'Try Again' kaam kare)
    await req_db.update_one(
        {"user_id": user.id},
        {"$addToSet": {"channels": chat.id}},
        upsert=True
    )

    # 2. Check agar Admin ne Approval OFF kiya hai (Hold Backup Mode)
    if not AUTO_APPROVE_ENABLED or await is_approval_off(chat.id):
        print(f"Request on HOLD for {user.first_name} in {chat.title}")
        return

    # Normal Auto-Approval Logic
    await asyncio.sleep(APPROVAL_WAIT_TIME)

    try:
        await client.approve_chat_join_request(chat_id=chat.id, user_id=user.id)
    except Exception as e:
        return
    
    if getattr(config, "APPROVED", "on") == "on":
        try:
            invite_link = await client.export_chat_invite_link(chat.id)
        except:
            invite_link = f"https://t.me/{chat.username}" if chat.username else ""

        buttons = [
            [Button('• ᴊᴏɪɴ ᴍʏ ᴜᴘᴅᴀᴛᴇs •', url='https://t.me/Codeflix_Bots', style=ButtonStyle.PRIMARY)],
            [Button(f'• ᴊᴏɪɴ {chat.title} •', url=invite_link, style=ButtonStyle.SUCCESS)]
        ]
        markup = InlineKeyboardMarkup(buttons)
        caption = f"<b>ʜᴇʏ {user.mention()},\n\n<blockquote expandable>ʏᴏᴜʀ ʀᴇǫᴜᴇsᴛ ᴛᴏ ᴊᴏɪɴ {chat.title} ʜᴀs ʙᴇᴇɴ ᴀᴘᴘʀᴏᴠᴇᴅ.</blockquote></b>"
        
        try:
            await client.send_photo(
                chat_id=user.id,
                photo=getattr(config, "START_PIC", 'https://telegra.ph/file/f3d3aff9ec422158feb05-d2180e3665e0ac4d32.jpg'),
                caption=caption,
                reply_markup=markup,
                parse_mode=ParseMode.HTML
            )
        except Exception:
            pass

@Bot.on_message(filters.command("reqtime") & filters.private & is_owner_or_admin)
async def set_reqtime(client: Bot, message: Message):
    global APPROVAL_WAIT_TIME
    if len(message.command) != 2 or not message.command[1].isdigit():
        return await message.reply_text("<blockquote><b>⚠️ ᴜsᴀɢᴇ:</b> <code>/reqtime {seconds}</code></blockquote>", parse_mode=ParseMode.HTML)
    
    APPROVAL_WAIT_TIME = int(message.command[1])
    await message.reply_text(f"<blockquote><b>✅ Sᴜᴄᴄᴇss!</b>\nRequest approval time set to <b>{APPROVAL_WAIT_TIME}</b> seconds.</blockquote>", parse_mode=ParseMode.HTML)

@Bot.on_message(filters.command("reqmode") & filters.private & is_owner_or_admin)
async def toggle_reqmode(client: Bot, message: Message):
    global AUTO_APPROVE_ENABLED
    if len(message.command) != 2 or message.command[1].lower() not in ["on", "off"]:
        return await message.reply_text("<blockquote><b>⚠️ ᴜsᴀɢᴇ:</b> <code>/reqmode on</code> or <code>/reqmode off</code></blockquote>", parse_mode=ParseMode.HTML)
    
    mode = message.command[1].lower()
    AUTO_APPROVE_ENABLED = (mode == "on")
    status = "ENABLED ✅" if AUTO_APPROVE_ENABLED else "DISABLED ❌"
    await message.reply_text(f"<blockquote><b>⚙️ Aᴜᴛᴏ-Aᴘᴘʀᴏᴠᴀʟ ɪs ɴᴏᴡ {status}</b></blockquote>", parse_mode=ParseMode.HTML)

@Bot.on_message(filters.command("approveoff") & filters.private & is_owner_or_admin)
async def approve_off_command(client: Bot, message: Message):
    if len(message.command) != 2 or not message.command[1].lstrip("-").isdigit():
        return await message.reply_text("<blockquote><b>⚠️ ᴜsᴀɢᴇ:</b> <code>/approveoff {channel_id}</code></blockquote>", parse_mode=ParseMode.HTML)
    
    channel_id = int(message.command[1])
    success = await set_approval_off(channel_id, True)
    if success:
        await message.reply_text(f"<blockquote><b>✅ Aᴜᴛᴏ-ᴀᴘᴘʀᴏᴠᴀʟ ɪs ɴᴏᴡ OFF ғᴏʀ ᴄʜᴀɴɴᴇʟ:</b>\n<code>{channel_id}</code></blockquote>", parse_mode=ParseMode.HTML)
    else:
        await message.reply_text(f"<blockquote><b>❌ Fᴀɪʟᴇᴅ ᴛᴏ sᴇᴛ ᴀᴜᴛᴏ-ᴀᴘᴘʀᴏᴠᴀʟ OFF.</b></blockquote>", parse_mode=ParseMode.HTML)

@Bot.on_message(filters.command("approveon") & filters.private & is_owner_or_admin)
async def approve_on_command(client: Bot, message: Message):
    if len(message.command) != 2 or not message.command[1].lstrip("-").isdigit():
        return await message.reply_text("<blockquote><b>⚠️ ᴜsᴀɢᴇ:</b> <code>/approveon {channel_id}</code></blockquote>", parse_mode=ParseMode.HTML)
    
    channel_id = int(message.command[1])
    success = await set_approval_off(channel_id, False)
    if success:
        await message.reply_text(f"<blockquote><b>✅ Aᴜᴛᴏ-ᴀᴘᴘʀᴏᴠᴀʟ ɪs ɴᴏᴡ ON ғᴏʀ ᴄʜᴀɴɴᴇʟ:</b>\n<code>{channel_id}</code></blockquote>", parse_mode=ParseMode.HTML)
    else:
        await message.reply_text(f"<blockquote><b>❌ Fᴀɪʟᴇᴅ ᴛᴏ sᴇᴛ ᴀᴜᴛᴏ-ᴀᴘᴘʀᴏᴠᴀʟ ON.</b></blockquote>", parse_mode=ParseMode.HTML)
        
# --- 1. LEAVE KARNE PAR ACCESS HATANE AUR FAREWELL KA LOGIC ---
@Bot.on_chat_member_updated()
async def handle_Chatmembers(client: Bot, update: ChatMemberUpdated):
    chat_id = update.chat.id
    
    # Agar chat member ka status update hota hai
    new_member = update.new_chat_member
    if not new_member:
        return
        
    # Agar user leave karta hai ya ban hota hai
    if new_member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
        user_id = new_member.user.id
        
        # 1. Database se uska access hamesha ke liye delete kar do
        await req_db.update_one(
            {"user_id": user_id},
            {"$pull": {"channels": chat_id}}
        )
        
        # 2. Farewell Message bhejte hain with Rejoin Button
        try:
            # Channel ID ko encode karke fresh deep link payload banaya
            base64_request = await encode(str(chat_id))
            me = await client.get_me()
            rejoin_link = f"https://t.me/{me.username}?start=req_{base64_request}"
            
            # Anime style Blockquote UI
            caption = (
                f"<blockquote expandable><b>😢 Fᴀʀᴇᴡᴇʟʟ {new_member.user.first_name}!</b>\n\n"
                f"Yᴏᴜ ᴊᴜsᴛ ʟᴇғᴛ <b>{update.chat.title}</b>.\n"
                f"Iғ ʏᴏᴜ ʟᴇғᴛ ʙʏ ᴍɪsᴛᴀᴋᴇ ᴏʀ ᴡᴀɴᴛ ᴛᴏ ʀᴇᴊᴏɪɴ ʟᴀᴛᴇʀ, ʏᴏᴜ ᴄᴀɴ ɢᴇɴᴇʀᴀᴛᴇ ᴀ ғʀᴇsʜ ᴀᴄᴄᴇss ʟɪɴᴋ ʙʏ ᴄʟɪᴄᴋɪɴɢ ᴛʜᴇ ʙᴜᴛᴛᴏɴ ʙᴇʟᴏᴡ.</blockquote>"
            )
            
            # Kurigram Colored Buttons
            buttons = [
                [Button("♻️ Gᴇɴᴇʀᴀᴛᴇ Lɪɴᴋ Aɢᴀɪɴ", url=rejoin_link, style=ButtonStyle.SUCCESS)],
                [Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
            ]
            
            await client.send_message(
                chat_id=user_id,
                text=caption,
                reply_markup=InlineKeyboardMarkup(buttons),
                parse_mode=ParseMode.HTML
            )
        except Exception:
            # Agar user ne bot block kar rakha hoga toh message drop ho jayega quietly
            pass
