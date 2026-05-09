# +++ Logic By [telegram username: @JeffrySama] +++
# Modified for direct MongoDB & Pyrogram connection

import motor.motor_asyncio
from pyrogram import filters
from pyrogram.types import ChatMemberUpdated, ChatJoinRequest
from bot import Bot
from config import DB_URI, DB_NAME
from database.database import get_fsub_channels

# --- DIRECT MONGODB CONNECTION ---
dbclient = motor.motor_asyncio.AsyncIOMotorClient(DB_URI)
database = dbclient[DB_NAME]
req_db = database['pending_requests']

@Bot.on_chat_member_updated()
async def handle_Chatmembers(client: Bot, update: ChatMemberUpdated):    
    chat_id = update.chat.id
    
    # User safely extract karo (Naya ya purana update jo bhi available ho)
    user = update.new_chat_member.user if update.new_chat_member else (update.old_chat_member.user if update.old_chat_member else None)
    
    if not user:
        return
        
    user_id = user.id

    # Check if channel is in our FSub list
    fsub_channels = await get_fsub_channels()
    if chat_id in fsub_channels:
        # THE MAGIC FIX:
        # Agar user approve ho gaya, ya usne LEAVE kar diya, ya BAN ho gaya..
        # Iska matlab wo ab "Hold Request" state me nahi hai.
        # Uski Bypass DB se entry turant uda do!
        await req_db.update_one(
            {"user_id": user_id},
            {"$pull": {"channels": chat_id}}
        )

@Bot.on_chat_join_request(filters.group | filters.channel)
async def handle_join_request(client: Bot, request: ChatJoinRequest):
    chat_id = request.chat.id  
    user_id = request.from_user.id 
    
    fsub_channels = await get_fsub_channels()
    if chat_id in fsub_channels:
        # User ne Request daali, usko temporary bypass do (Jab tak update na aaye)
        await req_db.update_one(
            {"user_id": user_id},
            {"$addToSet": {"channels": chat_id}},
            upsert=True
        )
        
