# +++ Modified By [telegram username: @Codeflix_Bots
import os
import asyncio
from config import *
from pyrogram import Client, filters
from pyrogram.types import Message, User, ChatJoinRequest, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import FloodWait, ChatAdminRequired, RPCError
from database.database import set_approval_off, is_approval_off, add_admin, remove_admin, list_admins, get_all_users, get_active_subscribers
import datetime


@Client.on_message(filters.command("addadmin") & filters.user(OWNER_ID))
async def add_admin_command(client, message: Message):
    if len(message.command) != 2 or not message.command[1].isdigit():
        return await message.reply_text("Usage: <code>/addadmin {user_id}</code>")
    user_id = int(message.command[1])
    success = await add_admin(user_id)
    if success:
        await message.reply_text(f"✅ User <code>{user_id}</code> added as admin.")
    else:
        await message.reply_text(f"❌ Failed to add admin <code>{user_id}</code>.")

@Client.on_message(filters.command("deladmin") & filters.user(OWNER_ID))
async def del_admin_command(client, message: Message):
    if len(message.command) != 2 or not message.command[1].isdigit():
        return await message.reply_text("Usage: <code>/deladmin {user_id}</code>")
    user_id = int(message.command[1])
    success = await remove_admin(user_id)
    if success:
        await message.reply_text(f"✅ User <code>{user_id}</code> removed from admins.")
    else:
        await message.reply_text(f"❌ Failed to remove admin <code>{user_id}</code>.")

@Client.on_message(filters.command("admins") & filters.user(OWNER_ID))
async def list_admins_command(client, message: Message):
    admins = await list_admins()
    if not admins:
        return await message.reply_text("No admins found.")
    text = "<b>Admin User IDs:</b>\n" + "\n".join([f"<code>{uid}</code>" for uid in admins])
    await message.reply_text(text)


# ==========================================
#             BROADCAST COMMAND
# ==========================================
@Bot.on_message(filters.command("broadcast") & filters.user(ADMINS))
async def broadcast_command(client: Bot, message):
    if not message.reply_to_message:
        return await message.reply("⚠️ <b>Please reply to a message to broadcast it.</b>")
    
    users = await get_all_users()
    msg = await message.reply(f"⏳ <b>Broadcasting to {len(users)} users...</b>")
    
    sent = 0
    failed = 0
    
    for user in users:
        try:
            await message.reply_to_message.copy(user['user_id'])
            sent += 1
            await asyncio.sleep(0.1) # FloodWait se bachne ke liye delay
        except Exception:
            failed += 1
            
    await msg.edit(f"✅ <b>Broadcast Complete!</b>\n\n📨 Sent: {sent}\n❌ Failed/Blocked: {failed}")

# ==========================================
#     RECOVER COMMAND (FOR BANNED CHANNELS)
# ==========================================
@Bot.on_message(filters.command("recover") & filters.user(ADMINS))
async def recover_command(client: Bot, message):
    if len(message.command) < 2:
        return await message.reply("⚠️ <b>Usage:</b> `/recover btn1` or `/recover btn2`")
        
    btn_id = message.command[1]
    
    # Check konsa plan recover karna hai
    if btn_id == "btn1": chats_array = BTN_1_DATA
    elif btn_id == "btn2": chats_array = BTN_2_DATA
    elif btn_id == "btn3": chats_array = BTN_3_DATA
    elif btn_id == "btn4": chats_array = BTN_4_DATA
    else: return await message.reply("❌ Invalid Button ID! Use btn1, btn2, btn3, or btn4.")
        
    working_chat_id = None
    
    # Find new working channel
    for chat_item in chats_array:
        chat_id = chat_item["chat_id"] if isinstance(chat_item, dict) else chat_item
        try:
            await client.get_chat(chat_id)
            working_chat_id = chat_id
            break
        except Exception:
            continue
            
    if not working_chat_id:
        return await message.reply("❌ <b>All channels in config are dead!</b> Please add a working channel ID to config first.")

    # Get active subscribers for this specific plan
    active_users = await get_active_subscribers(btn_id)
    
    if not active_users:
        return await message.reply(f"ℹ️ No active subscribers found for <b>{btn_id}</b>.")
        
    msg = await message.reply(f"⏳ <b>Sending new VIP links to {len(active_users)} active users...</b>")
    sent = 0
    
    for user in active_users:
        try:
            user_id = user['user_id']
            # Har user ke liye ek naya unique link
            invite = await client.create_chat_invite_link(chat_id=working_chat_id, member_limit=1)
            
            await client.send_message(
                chat_id=user_id,
                text=(
                    f"🔄 <b>𝐂𝐡𝐚𝐧𝐧𝐞𝐥 𝐔𝐩𝐝𝐚𝐭𝐞!</b>\n\n"
                    f"Our old channel was banned/changed. Because you have an active subscription, here is your new access link:\n\n"
                    f"👉 {invite.invite_link}\n\n"
                    f"<i>⚠️ This link works ONLY FOR YOU (1 time use). Do not forward it!</i>"
                ),
                parse_mode="HTML",
                protect_content=True # Anti-forward on backup links too!
            )
            sent += 1
            await asyncio.sleep(0.5)
        except Exception as e:
            print(f"Backup link fail for {user['user_id']}: {e}")
            
    await msg.edit(f"✅ <b>Recovery Complete!</b>\nNew access links safely delivered to {sent} active members.")
    
