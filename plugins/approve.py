# +++ Modified By Yato +++
import os
import asyncio
import config
from pyrogram import Client, filters
from pyrogram.types import Message, User, ChatJoinRequest, ChatMemberUpdated, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.enums import ChatMemberStatus
from database.database import set_approval_off, is_approval_off, database
from helper_func import is_owner_or_admin
from bot import Bot

APPROVAL_WAIT_TIME = 2
AUTO_APPROVE_ENABLED = True

# Naya Collection: Pending aur joined users ka access record karne ke liye
req_db = database['pending_requests']

# --- 1. LEAVE KARNE PAR ACCESS HATANE KA LOGIC (Jo tune bheja) ---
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
            [InlineKeyboardButton('• ᴊᴏɪɴ ᴍʏ ᴜᴘᴅᴀᴛᴇs •', url='https://t.me/Codeflix_Bots')],
            [InlineKeyboardButton(f'• ᴊᴏɪɴ {chat.title} •', url=invite_link)]
        ]
        markup = InlineKeyboardMarkup(buttons)
        caption = f"<b>ʜᴇʏ {user.mention()},\n\n<blockquote> ʏᴏᴜʀ ʀᴇǫᴜᴇsᴛ ᴛᴏ ᴊᴏɪɴ {chat.title} ʜᴀs ʙᴇᴇɴ ᴀᴘᴘʀᴏᴠᴇᴅ.</blockquote> </b>"
        
        try:
            await client.send_photo(
                chat_id=user.id,
                photo=getattr(config, "START_PIC", 'https://telegra.ph/file/f3d3aff9ec422158feb05-d2180e3665e0ac4d32.jpg'),
                caption=caption,
                reply_markup=markup
            )
        except Exception:
            pass


@Bot.on_message(filters.command("reqtime") & filters.private & is_owner_or_admin)
async def set_reqtime(client: Bot, message: Message):
    global APPROVAL_WAIT_TIME
    if len(message.command) != 2 or not message.command[1].isdigit():
        return await message.reply_text("Usage: <code>/reqtime {seconds}</code>")
    APPROVAL_WAIT_TIME = int(message.command[1])
    await message.reply_text(f"✅ Request approval time set to <b>{APPROVAL_WAIT_TIME}</b> seconds.")

@Bot.on_message(filters.command("reqmode") & filters.private & is_owner_or_admin)
async def toggle_reqmode(client: Bot, message: Message):
    global AUTO_APPROVE_ENABLED
    if len(message.command) != 2 or message.command[1].lower() not in ["on", "off"]:
        return await message.reply_text("Usage: <code>/reqmode on</code> or <code>/reqmode off</code>")
    mode = message.command[1].lower()
    AUTO_APPROVE_ENABLED = (mode == "on")
    status = "enabled ✅" if AUTO_APPROVE_ENABLED else "disabled ❌"
    await message.reply_text(f"Auto-approval has been {status}.")

@Bot.on_message(filters.command("approveoff") & filters.private & is_owner_or_admin)
async def approve_off_command(client: Bot, message: Message):
    if len(message.command) != 2 or not message.command[1].lstrip("-").isdigit():
        return await message.reply_text("Usage: <code>/approveoff {channel_id}</code>")
    channel_id = int(message.command[1])
    success = await set_approval_off(channel_id, True)
    if success:
        await message.reply_text(f"✅ Auto-approval is now <b>OFF</b> for channel <code>{channel_id}</code>.")
    else:
        await message.reply_text(f"❌ Failed to set auto-approval OFF.")

@Bot.on_message(filters.command("approveon") & filters.private & is_owner_or_admin)
async def approve_on_command(client: Bot, message: Message):
    if len(message.command) != 2 or not message.command[1].lstrip("-").isdigit():
        return await message.reply_text("Usage: <code>/approveon {channel_id}</code>")
    channel_id = int(message.command[1])
    success = await set_approval_off(channel_id, False)
    if success:
        await message.reply_text(f"✅ Auto-approval is now <b>ON</b> for channel <code>{channel_id}</code>.")
    else:
        await message.reply_text(f"❌ Failed to set auto-approval ON.")
        
