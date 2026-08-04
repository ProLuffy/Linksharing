from pyrogram import Client, filters
from pyrogram.types import ChatMemberUpdated
from pyrogram.enums import ChatMemberStatus, ParseMode
from database.database import get_channels

# Dummy Memory for Welcome/Leave Toggle (Iske liye tujhe DB schema banana padega client ke liye)
# Format: { chat_id: {"welcome_on": True, "welcome_msg": "Hello {}", "leave_msg": "Bye {}"} }
CHANNEL_SETTINGS = {} 

@Client.on_chat_member_updated(filters.channel)
async def welcome_leave_handler(client: Client, update: ChatMemberUpdated):
    chat_id = update.chat.id
    
    # 1. Pehle check karo ki ye channel hamare DB mein active hai ya nahi
    active_channels = await get_channels()
    if chat_id not in active_channels:
        return
        
    # 2. Check if the update is for a normal user (Not a bot)
    new_member = update.new_chat_member
    old_member = update.old_chat_member
    
    # Getting User Details
    user = (new_member.user if new_member else old_member.user) if (new_member or old_member) else None
    if not user or user.is_bot:
        return
        
    user_mention = user.mention
    chat_title = update.chat.title
    
    # Future DB Fetch: Get custom messages from DB if set by Admin
    # settings = await get_channel_settings(chat_id)
    default_welcome = f"<b>👋 ᴡᴇʟᴄᴏᴍᴇ {user_mention} ᴛᴏ {chat_title}!</b>"
    default_leave = f"<b>😢 {user_mention} ʟᴇғᴛ {chat_title}. ᴡᴇ ᴡɪʟʟ ᴍɪss ʏᴏᴜ!</b>"

    try:
        # --- NEW USER JOINED ---
        if new_member and new_member.status == ChatMemberStatus.MEMBER and (not old_member or old_member.status == ChatMemberStatus.LEFT):
            # Note: Channels mein bot direct group ki tarah message nahi daal pata (wo as channel name post hota hai).
            # Client ke requirement ke hisaab se, either post directly in channel or send a PM to user.
            # Yahan hum channel mein send kar rahe hain:
            msg = await client.send_message(
                chat_id=chat_id,
                text=default_welcome,
                parse_mode=ParseMode.HTML
            )
            # Optional: Auto delete welcome message after 5 mins to keep channel clean
            import asyncio
            asyncio.create_task(auto_delete(msg, 300))
            
        # --- USER LEFT ---
        elif new_member and new_member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
            msg = await client.send_message(
                chat_id=chat_id,
                text=default_leave,
                parse_mode=ParseMode.HTML
            )
            asyncio.create_task(auto_delete(msg, 300))
            
    except Exception as e:
        print(f"Welcome/Leave Error in {chat_id}: {e}")

async def auto_delete(message, delay):
    import asyncio
    await asyncio.sleep(delay)
    try:
        await message.delete()
    except Exception:
        pass
      
