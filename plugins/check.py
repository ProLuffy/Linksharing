# +++ Logic By [telegram username: @JeffrySama] +++
# Modified for direct MongoDB & Pyrogram connection

import motor.motor_asyncio
from pyrogram import filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.types import ChatMemberUpdated, ChatJoinRequest
from bot import Bot
from config import DB_URI, DB_NAME
from database.database import get_fsub_channels

# --- DIRECT MONGODB CONNECTION ---
dbclient = motor.motor_asyncio.AsyncIOMotorClient(DB_URI)
database = dbclient[DB_NAME]
req_db = database['pending_requests']

# This handler captures membership updates (like when a user leaves, banned)
@Bot.on_chat_member_updated()
async def handle_Chatmembers(client: Bot, chat_member_updated: ChatMemberUpdated):    
    chat_id = chat_member_updated.chat.id
    old_member = chat_member_updated.old_chat_member

    if not old_member:
        return
    
    # Check if channel is in our FSub list
    fsub_channels = await get_fsub_channels()
    if chat_id in fsub_channels:
        # Agar user ka purana status MEMBER tha, yani ab usne leave kar diya
        if old_member.status == ChatMemberStatus.MEMBER:
            user_id = old_member.user.id
            
            # DB se pending request (bypass) delete kar do
            await req_db.update_one(
                {"user_id": user_id},
                {"$pull": {"channels": chat_id}}
            )


# This handler will capture any join request to the channel/group where the bot is an admin
@Bot.on_chat_join_request(filters.group | filters.channel)
async def handle_join_request(client: Bot, chat_join_request: ChatJoinRequest):
    chat_id = chat_join_request.chat.id  
    
    # Check if channel is in our FSub list
    fsub_channels = await get_fsub_channels()
    if chat_id in fsub_channels:
        user_id = chat_join_request.from_user.id 

        # DB me user ko add kar do, taki try again kaam kare bina approve hue
        await req_db.update_one(
            {"user_id": user_id},
            {"$addToSet": {"channels": chat_id}},
            upsert=True
        )
      
