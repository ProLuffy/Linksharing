# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ 
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, ChatMemberUpdated, CallbackQuery
from pyrogram.enums import ChatMemberStatus, ParseMode, ButtonStyle
from pyrogram.handlers import ChatMemberUpdatedHandler
from pyrogram.types import InlineKeyboardButton as PyroButton
from pyrogram.errors import MessageNotModified

# Imports ekdum sahi jagah se
from database.database import database
from helper_func import is_admin, encode
from config import OWNER_ID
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

# --- DATABASES ---
userbot_db = database['userbot_session']
req_db = database['pending_requests']

USERBOT = None
MAIN_BOT = None
waiting_for_session = {}  # 🛠️ NAYA: Memory State for Session String

async def get_session():
    doc = await userbot_db.find_one({"_id": "session"})
    return doc["string"] if doc else None

async def save_session(string):
    await userbot_db.update_one({"_id": "session"}, {"$set": {"string": string}}, upsert=True)

async def delete_session():
    await userbot_db.delete_one({"_id": "session"})

# --- USERBOT LEAVE TRACKER (Hardcoded Rights Check) ---
async def on_user_leave(client: Client, update: ChatMemberUpdated):
    if not MAIN_BOT:
        return
        
    chat_id = update.chat.id
    new_member = update.new_chat_member
    
    if not new_member:
        return
        
    if new_member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
        try:
            # CHECKING IF USERBOT HAS FULL RIGHTS IN THIS CHANNEL
            me = await client.get_chat_member(chat_id, "me")
            privs = me.privileges
            if not (privs and privs.can_post_messages and privs.can_invite_users and privs.can_delete_messages):
                return 
        except Exception:
            return
            
        user_id = new_member.user.id
        
        # 1. Remove from database
        await req_db.update_one({"user_id": user_id}, {"$pull": {"channels": chat_id}})
        
        # 2. Send farewell and rejoin link via MAIN BOT
        try:
            base64_request = await encode(str(chat_id))
            bot_me = await MAIN_BOT.get_me()
            rejoin_link = f"https://t.me/{bot_me.username}?start=req_{base64_request}"
            
            caption = (
                f"<blockquote expandable><b>😢 Fᴀʀᴇᴡᴇʟʟ {new_member.user.first_name}!</b>\n\n"
                f"Yᴏᴜ ᴊᴜsᴛ ʟᴇғᴛ <b>{update.chat.title}</b>.\n"
                f"Iғ ʏᴏᴜ ʟᴇғᴛ ʙʏ ᴍɪsᴛᴀᴋᴇ ᴏʀ ᴡᴀɴᴛ ᴛᴏ ʀᴇᴊᴏɪɴ ʟᴀᴛᴇʀ, ʏᴏᴜ ᴄᴀɴ ɢᴇɴᴇʀᴀᴛᴇ ᴀ ғʀᴇsʜ ᴀᴄᴄᴇss ʟɪɴᴋ ʙʏ ᴄʟɪᴄᴋɪɴɢ ᴛʜᴇ ʙᴜᴛᴛᴏɴ ʙᴇʟᴏᴡ.</blockquote>"
            )
            
            buttons = [
                [Button("♻️ Gᴇɴᴇʀᴀᴛᴇ Lɪɴᴋ Aɢᴀɪɴ", url=rejoin_link, style=ButtonStyle.SUCCESS)],
                [Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
            ]
            
            await MAIN_BOT.send_message(
                chat_id=user_id,
                text=caption,
                reply_markup=InlineKeyboardMarkup(buttons),
                parse_mode=ParseMode.HTML
            )
        except Exception:
            pass

# --- STARTUP ENGINE ---
async def start_ub():
    global USERBOT
    session = await get_session()
    if session:
        try:
            USERBOT = Client("Userbot", session_string=session, in_memory=True)
            await USERBOT.start()
            # Background listener attach kar diya
            USERBOT.add_handler(ChatMemberUpdatedHandler(on_user_leave, filters.channel | filters.group))
            print("✅ Userbot Active & Listening for Leaves!")
        except Exception as e:
            print(f"❌ Userbot Failed to start: {e}")

# (Hidden Trigger) Jab bhi bot start hoga, ye Main Bot ko capture karke Userbot on kar dega
@Bot.on_message(filters.all, group=-100)
async def capture_bot(client: Bot, message: Message):
    global MAIN_BOT
    if not MAIN_BOT:
        MAIN_BOT = client
        asyncio.create_task(start_ub())

# --- USERBOT MANAGER PANEL ---
@Bot.on_message(filters.command("userbot") & filters.private)
async def userbot_panel(client: Bot, message: Message):
    user_id = message.from_user.id
    if user_id != OWNER_ID and not await is_admin(user_id):
        return
        
    global MAIN_BOT
    if not MAIN_BOT: MAIN_BOT = client
        
    text = "<blockquote expandable><b>🤖 Usᴇʀʙᴏᴛ Mᴀɴᴀɢᴇᴍᴇɴᴛ Pᴀɴᴇʟ</b>\n\n<i>Mᴀɴᴀɢᴇ ʏᴏᴜʀ sᴇssɪᴏɴ sᴛʀɪɴɢ ʜᴇʀᴇ ᴛᴏ ᴛʀᴀᴄᴋ ᴄʜᴀɴɴᴇʟ ʟᴇᴀᴠᴇ ᴇᴠᴇɴᴛs.</i></blockquote>"
    buttons = [
        [Button("➕ Aᴅᴅ Usᴇʀʙᴏᴛ", callback_data="ub_add", style=ButtonStyle.SUCCESS),
         Button("🗑 Rᴇᴍᴏᴠᴇ", callback_data="ub_rem", style=ButtonStyle.DANGER)],
        [Button("📊 Cʜᴇᴄᴋ Sᴛᴀᴛᴜs", callback_data="ub_chk", style=ButtonStyle.PRIMARY)],
        [Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
    ]
    await message.reply(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)


# 🔥 INLINE CALLBACKS
@Bot.on_callback_query(filters.regex(r"^ub_"), group=-1)
async def ub_callbacks(client: Bot, query: CallbackQuery):
    # Security Check
    user_id = query.from_user.id
    if user_id != OWNER_ID and not await is_admin(user_id):
        return await query.answer("You are not authorized!", show_alert=True)
        
    global USERBOT
    data = query.data
    
    if data == "ub_add":
        await query.message.delete()
        waiting_for_session[user_id] = True
        await client.send_message(
            chat_id=user_id,
            text="<blockquote><b>🔑 Sᴇɴᴅ ʏᴏᴜʀ Pʏʀᴏɢʀᴀᴍ V2 Sᴇssɪᴏɴ Sᴛʀɪɴɢ:</b>\n(Sᴇɴᴅ 'cancel' ᴛᴏ ᴀʙᴏʀᴛ)</blockquote>",
            parse_mode=ParseMode.HTML
        )
        await query.answer()
            
    elif data == "ub_rem":
        if USERBOT:
            try: await USERBOT.stop()
            except: pass
            USERBOT = None
        await delete_session()
        await query.answer("🗑 Userbot Session Removed Successfully!", show_alert=True)
        
    elif data == "ub_chk":
        if USERBOT and USERBOT.is_connected:
            me = await USERBOT.get_me()
            await query.answer(f"✅ Userbot is Active & Listening!\nUser: {me.first_name}", show_alert=True)
        else:
            await query.answer("❌ Userbot is Offline or Not Added!", show_alert=True)


# 🛠️ NAYA: SESSION LISTENER HANDLER
@Bot.on_message(filters.private & filters.text, group=-2)
async def session_receiver(client: Bot, message: Message):
    user_id = message.from_user.id
    if waiting_for_session.get(user_id):
        session_str = message.text
        del waiting_for_session[user_id]
        
        if session_str.lower() == "cancel":
            return await message.reply("<blockquote><b>❌ Pʀᴏᴄᴇss Cᴀɴᴄᴇʟʟᴇᴅ.</b></blockquote>", parse_mode=ParseMode.HTML)
            
        temp_msg = await message.reply("<blockquote><i>🔄 Cʜᴇᴄᴋɪɴɢ sᴇssɪᴏɴ...</i></blockquote>", parse_mode=ParseMode.HTML)
        try:
            temp_ub = Client("TempUB", session_string=session_str, in_memory=True)
            await temp_ub.start()
            me = await temp_ub.get_me()
            await temp_ub.stop()
            
            await save_session(session_str)
            
            global USERBOT
            if USERBOT:
                try: await USERBOT.stop()
                except: pass
            await start_ub()
            
            await temp_msg.edit(f"<blockquote><b>✅ Usᴇʀʙᴏᴛ Aᴅᴅᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!</b>\nLᴏɢɢᴇᴅ ɪɴ ᴀs: <b>{me.first_name}</b>\n\n<i>Lᴇᴀᴠᴇ ᴛʀᴀᴄᴋᴇʀ ɪs ɴᴏᴡ ᴀᴄᴛɪᴠᴇ.</i></blockquote>", parse_mode=ParseMode.HTML)
        except Exception as e:
            await temp_msg.edit(f"<blockquote><b>❌ Iɴᴠᴀʟɪᴅ Sᴇssɪᴏɴ!</b>\nEʀʀᴏʀ: <code>{e}</code></blockquote>", parse_mode=ParseMode.HTML)
            
        message.stop_propagation()
