# +++ Logic By [telegram username: ] +++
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

# 1. Update Monitor (Handles Approvals, Leaves, and Bans)
@Bot.on_chat_member_updated()
async def handle_Chatmembers(client: Bot, update: ChatMemberUpdated):    
    chat_id = update.chat.id
    
    # Get user safely
    user = update.new_chat_member.user if update.new_chat_member else (update.old_chat_member.user if update.old_chat_member else None)
    if not user:
        return
        
    fsub_channels = await get_fsub_channels()
    if chat_id in fsub_channels:
        new_status = update.new_chat_member.status if update.new_chat_member else None
        
        # FIX: Agar user MEMBER ban gaya (Request Approve ho gayi) 
        # YA FIR user LEAVE/BAN ho gaya
        # Dono hi condition me user ki "Pending Request (Bypass)" wali entry uda do!
        if new_status in [ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
            await req_db.update_one(
                {"user_id": user.id},
                {"$pull": {"channels": chat_id}}
            )

# 2. Join Request Monitor (Gives Hold Access)
@Bot.on_chat_join_request(filters.group | filters.channel)
async def handle_join_request(client: Bot, request: ChatJoinRequest):
    chat_id = request.chat.id  
    user_id = request.from_user.id 
    
    fsub_channels = await get_fsub_channels()
    if chat_id in fsub_channels:
        # Jaise hi Request bhejega, Hold Access DB me dal do (Bypass milega jab tak approve na ho)
        await req_db.update_one(
            {"user_id": user_id},
            {"$addToSet": {"channels": chat_id}},
            upsert=True
        )
        
