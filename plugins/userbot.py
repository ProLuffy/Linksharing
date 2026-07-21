# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ 
import asyncio
from pyrogram import Client, filters, StopPropagation
from pyrogram.types import Message, InlineKeyboardMarkup, ChatMemberUpdated, CallbackQuery, ChatPrivileges
from pyrogram.enums import ChatMemberStatus, ParseMode, ButtonStyle
from pyrogram.handlers import ChatMemberUpdatedHandler
from pyrogram.types import InlineKeyboardButton as PyroButton
from pyrogram.errors import MessageNotModified, RPCError, FloodWait

# Imports
from database.database import database, get_fsub_channels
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
waiting_for_session = {}  
waiting_for_promote = {}  

async def get_session():
    doc = await userbot_db.find_one({"_id": "session"})
    return doc["string"] if doc else None

async def save_session(string):
    await userbot_db.update_one({"_id": "session"}, {"$set": {"string": string}}, upsert=True)

async def delete_session():
    await userbot_db.delete_one({"_id": "session"})

# --- USERBOT LEAVE TRACKER ---
async def on_user_leave(client: Client, update: ChatMemberUpdated):
    if not MAIN_BOT:
        return
        
    chat_id = update.chat.id
    new_member = update.new_chat_member
    
    if not new_member:
        return
        
    if new_member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
        user_id = new_member.user.id
        print(f"🚨 [TRACKER] User {new_member.user.first_name} ({user_id}) LEFT the channel {chat_id}!")
        
        await req_db.update_one({"user_id": user_id}, {"$pull": {"channels": chat_id}})
        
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
            print(f"✅ [TRACKER] Farewell message delivered to {user_id} successfully!")
        except Exception as e:
            print(f"❌ [TRACKER] Failed to send message to {user_id}. Reason: {e}")

# --- STARTUP ENGINE ---
async def start_ub():
    global USERBOT
    session = await get_session()
    if session:
        try:
            USERBOT = Client("Userbot", session_string=session, in_memory=True)
            await USERBOT.start()
            USERBOT.add_handler(ChatMemberUpdatedHandler(on_user_leave, filters.channel | filters.group))
            print("✅ Userbot Active & Listening for Leaves!")
        except Exception as e:
            print(f"❌ Userbot Failed to start: {e}")

# 🔥 FIXED: Ab message AND callback dono pe Userbot turant trigger hoga
@Bot.on_message(filters.all, group=-100)
async def capture_bot_msg(client: Bot, message: Message):
    global MAIN_BOT
    if not MAIN_BOT:
        MAIN_BOT = client
        asyncio.create_task(start_ub())

@Bot.on_callback_query(filters.all, group=-100)
async def capture_bot_cb(client: Bot, query: CallbackQuery):
    global MAIN_BOT
    if not MAIN_BOT:
        MAIN_BOT = client
        asyncio.create_task(start_ub())

def get_panel_markup():
    return InlineKeyboardMarkup([
        [Button("➕ Aᴅᴅ Usᴇʀʙᴏᴛ", callback_data="ub_add", style=ButtonStyle.SUCCESS),
         Button("🗑 Rᴇᴍᴏᴠᴇ", callback_data="ub_rem", style=ButtonStyle.DANGER)],
        [Button("🎯 Aᴅᴅ Tʀᴀᴄᴋᴇʀ (Cʜᴀɴɴᴇʟ)", callback_data="ub_prom", style=ButtonStyle.PRIMARY),
         Button("📊 Cʜᴇᴄᴋ Sᴛᴀᴛᴜs", callback_data="ub_chk", style=ButtonStyle.PRIMARY)],
        [Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
    ])

# --- USERBOT MANAGER PANEL ---
@Bot.on_message(filters.command("userbot") & filters.private)
async def userbot_panel(client: Bot, message: Message):
    user_id = message.from_user.id
    if user_id != OWNER_ID and not await is_admin(user_id):
        return
        
    global MAIN_BOT
    if not MAIN_BOT: MAIN_BOT = client
        
    text = "<blockquote expandable><b>🤖 Usᴇʀʙᴏᴛ Mᴀɴᴀɢᴇᴍᴇɴᴛ Pᴀɴᴇʟ</b>\n\n<i>Mᴀɴᴀɢᴇ ʏᴏᴜʀ sᴇssɪᴏɴ sᴛʀɪɴɢ ʜᴇʀᴇ ᴛᴏ ᴛʀᴀᴄᴋ ᴄʜᴀɴɴᴇʟ ʟᴇᴀᴠᴇ ᴇᴠᴇɴᴛs.</i></blockquote>"
    await message.reply(text, reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)


# 🔥 INLINE CALLBACKS
@Bot.on_callback_query(filters.regex(r"^ub_"), group=-1)
async def ub_callbacks(client: Bot, query: CallbackQuery):
    global USERBOT, MAIN_BOT
    if not MAIN_BOT:
        MAIN_BOT = client
        asyncio.create_task(start_ub())
        await asyncio.sleep(1) # Chota sa delay taki userbot process start ho jaye
        
    user_id = query.from_user.id
    if user_id != OWNER_ID and not await is_admin(user_id):
        await query.answer("You are not authorized!", show_alert=True)
        raise StopPropagation
        
    data = query.data
    
    if data == "ub_add":
        await query.message.delete()
        waiting_for_session[user_id] = True
        await client.send_message(
            chat_id=user_id,
            text="<blockquote><b>🔑 Sᴇɴᴅ ʏᴏᴜʀ Pʏʀᴏɢʀᴀᴍ V2 Sᴇssɪᴏɴ Sᴛʀɪɴɢ:</b>\n(Sᴇɴᴅ 'cancel' ᴛᴏ ᴀʙᴏʀᴛ)</blockquote>",
            parse_mode=ParseMode.HTML
        )
        try: await query.answer()
        except: pass
            
    elif data == "ub_rem":
        if USERBOT:
            try: await USERBOT.stop()
            except: pass
            USERBOT = None
        await delete_session()
        try:
            await query.message.edit_text("<blockquote><b>🗑 Usᴇʀʙᴏᴛ Sᴇssɪᴏɴ Rᴇᴍᴏᴠᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!</b></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            await query.answer("Session Removed!", show_alert=True)
        except MessageNotModified:
            pass
        except Exception:
            pass
        
    elif data == "ub_chk":
        try: await query.answer()
        except: pass
        
        if USERBOT and USERBOT.is_connected:
            try:
                me = await USERBOT.get_me()
                info_text = (
                    f"<blockquote><b>✅ Usᴇʀʙᴏᴛ ɪs Aᴄᴛɪᴠᴇ!</b>\n\n"
                    f"<b>👤 Nᴀᴍᴇ:</b> {me.first_name}\n"
                    f"<b>🆔 ID:</b> <code>{me.id}</code>\n"
                    f"<b>🔗 Usᴇʀɴᴀᴍᴇ:</b> @{me.username if me.username else 'None'}</blockquote>"
                )
                try: await query.message.edit_text(info_text, reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
                except MessageNotModified: pass
            except FloodWait as e:
                try: await query.message.edit_text(f"<blockquote><b>⏳ Tᴇʟᴇɢʀᴀᴍ Rᴀᴛᴇ Lɪᴍɪᴛ:</b>\nPʟᴇᴀsᴇ ᴡᴀɪᴛ {e.value} sᴇᴄᴏɴᴅs ʙᴇғᴏʀᴇ ᴄʜᴇᴄᴋɪɴɢ ᴀɢᴀɪɴ.</blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
                except MessageNotModified: pass
            except Exception as e:
                try: await query.message.edit_text(f"<blockquote><b>❌ Eʀʀᴏʀ:</b> Cᴏᴜʟᴅ ɴᴏᴛ ғᴇᴛᴄʜ Usᴇʀʙᴏᴛ ᴅᴀᴛᴀ. ɪᴛ ᴍɪɢʜᴛ ʙᴇ ᴏғғʟɪɴᴇ.\n<code>{e}</code></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
                except MessageNotModified: pass
        else:
            try: await query.message.edit_text("<blockquote><b>❌ Usᴇʀʙᴏᴛ ɪs Oғғʟɪɴᴇ ᴏʀ Nᴏᴛ Aᴅᴅᴇᴅ!</b></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            except MessageNotModified: pass
            
    elif data == "ub_prom":
        if not USERBOT:
            await query.answer("❌ Add Userbot First!", show_alert=True)
            raise StopPropagation
            
        await query.message.delete()
        waiting_for_promote[user_id] = True
        await client.send_message(
            chat_id=user_id,
            text="<blockquote><b>🎯 Sᴇɴᴅ ᴛʜᴇ Cʜᴀɴɴᴇʟ ID ᴛᴏ Aᴄᴛɪᴠᴀᴛᴇ Tʀᴀᴄᴋᴇʀ:</b>\n<i>Exᴀᴍᴘʟᴇ: <code>-1002589439268</code></i>\n(Sᴇɴᴅ 'cancel' ᴛᴏ ᴀʙᴏʀᴛ)</blockquote>",
            parse_mode=ParseMode.HTML
        )
        try: await query.answer()
        except: pass
        
    raise StopPropagation # 🔥 SAFEGUARD: Start.py ko button chori karne se rokne ke liye


# 🛠️ SESSION RECEIVER & MANUAL TRACKER ADDER
@Bot.on_message(filters.private & filters.text, group=-2)
async def native_input_receiver(client: Bot, message: Message):
    user_id = message.from_user.id
    
    # 1. HANDLING SESSION INPUT
    if waiting_for_session.get(user_id):
        session_str = message.text
        del waiting_for_session[user_id]
        
        if session_str.lower() == "cancel":
            await message.reply("<blockquote><b>❌ Pʀᴏᴄᴇss Cᴀɴᴄᴇʟʟᴇᴅ.</b></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            raise StopPropagation
            
        temp_msg = await message.reply("<blockquote><i>🔄 Cʜᴇᴄᴋɪɴɢ sᴇssɪᴏɴ & Fɪxɪɴɢ Pᴇᴇʀ IDs...</i></blockquote>", parse_mode=ParseMode.HTML)
        try:
            temp_ub = Client("TempUB", session_string=session_str, in_memory=True)
            await temp_ub.start()
            me = await temp_ub.get_me()
            
            bot_me = await MAIN_BOT.get_me()
            try: await temp_ub.send_message(bot_me.username, "ping")
            except: pass 
                
            await temp_ub.stop()
            await save_session(session_str)
            
            global USERBOT
            if USERBOT:
                try: await USERBOT.stop()
                except: pass
            await start_ub()
            
            success_text = (
                f"<blockquote><b>✅ Usᴇʀʙᴏᴛ Aᴅᴅᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!</b>\n\n"
                f"<b>👤 Nᴀᴍᴇ:</b> {me.first_name}\n"
                f"<b>🆔 ID:</b> <code>{me.id}</code>\n"
                f"<b>🔗 Usᴇʀɴᴀᴍᴇ:</b> @{me.username if me.username else 'None'}</blockquote>"
            )
            await temp_msg.edit(success_text, reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
        except Exception as e:
            await temp_msg.edit(f"<blockquote><b>❌ Iɴᴠᴀʟɪᴅ Sᴇssɪᴏɴ!</b>\nEʀʀᴏʀ: <code>{e}</code></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            
        raise StopPropagation

    # 2. HANDLING ADD TRACKER INPUT
    elif waiting_for_promote.get(user_id):
        chat_id_str = message.text
        del waiting_for_promote[user_id]
        
        if chat_id_str.lower() == "cancel":
            await message.reply("<blockquote><b>❌ Pʀᴏᴄᴇss Cᴀɴᴄᴇʟʟᴇᴅ.</b></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            raise StopPropagation
            
        temp_msg = await message.reply("<blockquote><i>🔄 Sᴇᴛᴛɪɴɢ ᴜᴘ Lᴇᴀᴠᴇ Tʀᴀᴄᴋᴇʀ...</i></blockquote>", parse_mode=ParseMode.HTML)
        try:
            ch_id = int(chat_id_str)
            me = await USERBOT.get_me()
            
            bot_me = await MAIN_BOT.get_me()
            try: await USERBOT.send_message(bot_me.username, "ping")
            except: pass

            await MAIN_BOT.promote_chat_member(
                chat_id=ch_id,
                user_id=me.id,
                privileges=ChatPrivileges(
                    can_manage_chat=True,
                    can_delete_messages=True,
                    can_invite_users=True,
                    can_restrict_members=True,
                    can_post_messages=True
                )
            )
            await temp_msg.edit(f"<blockquote><b>🎯 Tʀᴀᴄᴋᴇʀ Aᴄᴛɪᴠᴀᴛᴇᴅ!</b>\nUsᴇʀʙᴏᴛ ɪs ɴᴏᴡ Aᴅᴍɪɴ ɪɴ:\n<code>{ch_id}</code>\n\n<i>Fᴀʀᴇᴡᴇʟʟ ᴍᴇssᴀɢᴇs ᴡɪʟʟ ɴᴏᴡ ᴡᴏʀᴋ ᴘᴇʀғᴇᴄᴛʟʏ ʜᴇʀᴇ!</i></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
        except RPCError as e:
            await temp_msg.edit(f"<blockquote><b>❌ Fᴀɪʟᴇᴅ ᴛᴏ Aᴄᴛɪᴠᴀᴛᴇ Tʀᴀᴄᴋᴇʀ!</b>\n<code>{e}</code>\n\n<i>Mᴀᴋᴇ sᴜʀᴇ ᴛʜᴇ Mᴀɪɴ Bᴏᴛ ɪs ᴀɴ Aᴅᴍɪɴ ɪɴ {chat_id_str} ᴡɪᴛʜ 'Aᴅᴅ Nᴇᴡ Aᴅᴍɪɴs' Rɪɢʜᴛ.</i></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
        except ValueError:
            await temp_msg.edit("<blockquote><b>❌ Iɴᴠᴀʟɪᴅ Cʜᴀɴɴᴇʟ ID!</b>\nIᴛ ᴍᴜsᴛ ʙᴇ ᴀ ɴᴜᴍʙᴇʀ ʟɪᴋᴇ <code>-1002589439268</code></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            
        raise StopPropagation
