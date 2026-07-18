# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ 
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, ChatMemberUpdated, CallbackQuery, ChatPrivileges
from pyrogram.enums import ChatMemberStatus, ParseMode, ButtonStyle
from pyrogram.handlers import ChatMemberUpdatedHandler
from pyrogram.types import InlineKeyboardButton as PyroButton
from pyrogram.errors import MessageNotModified, RPCError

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
        try:
            me = await client.get_chat_member(chat_id, "me")
            privs = me.privileges
            if not (privs and privs.can_post_messages and privs.can_invite_users and privs.can_delete_messages):
                return 
        except Exception:
            return
            
        user_id = new_member.user.id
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
            USERBOT.add_handler(ChatMemberUpdatedHandler(on_user_leave, filters.channel | filters.group))
            print("✅ Userbot Active & Listening for Leaves!")
        except Exception as e:
            print(f"❌ Userbot Failed to start: {e}")

@Bot.on_message(filters.all, group=-100)
async def capture_bot(client: Bot, message: Message):
    global MAIN_BOT
    if not MAIN_BOT:
        MAIN_BOT = client
        asyncio.create_task(start_ub())

def get_panel_markup():
    return InlineKeyboardMarkup([
        [Button("➕ Aᴅᴅ Usᴇʀʙᴏᴛ", callback_data="ub_add", style=ButtonStyle.SUCCESS),
         Button("🗑 Rᴇᴍᴏᴠᴇ", callback_data="ub_rem", style=ButtonStyle.DANGER)],
        [Button("👑 Aᴜᴛᴏ-Pʀᴏᴍᴏᴛᴇ", callback_data="ub_prom", style=ButtonStyle.PRIMARY),
         Button("📊 Cʜᴇᴄᴋ", callback_data="ub_chk", style=ButtonStyle.PRIMARY)],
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
        await query.message.edit_text("<blockquote><b>🗑 Usᴇʀʙᴏᴛ Sᴇssɪᴏɴ Rᴇᴍᴏᴠᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!</b></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
        await query.answer()
        
    elif data == "ub_chk":
        await query.answer()
        if USERBOT:
            try:
                me = await USERBOT.get_me()
                info_text = (
                    f"<blockquote><b>✅ Usᴇʀʙᴏᴛ ɪs Aᴄᴛɪᴠᴇ!</b>\n\n"
                    f"<b>👤 Nᴀᴍᴇ:</b> {me.first_name}\n"
                    f"<b>🆔 ID:</b> <code>{me.id}</code>\n"
                    f"<b>🔗 Usᴇʀɴᴀᴍᴇ:</b> @{me.username if me.username else 'None'}</blockquote>"
                )
                await query.message.edit_text(info_text, reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            except Exception as e:
                await query.message.edit_text(f"<blockquote><b>❌ Eʀʀᴏʀ:</b> Cᴏᴜʟᴅ ɴᴏᴛ ғᴇᴛᴄʜ Usᴇʀʙᴏᴛ ᴅᴀᴛᴀ. ɪᴛ ᴍɪɢʜᴛ ʙᴇ ᴏғғʟɪɴᴇ.\n<code>{e}</code></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
        else:
            await query.message.edit_text("<blockquote><b>❌ Usᴇʀʙᴏᴛ ɪs Oғғʟɪɴᴇ ᴏʀ Nᴏᴛ Aᴅᴅᴇᴅ!</b></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            
    elif data == "ub_prom":
        if not USERBOT:
            return await query.answer("❌ Add Userbot First!", show_alert=True)
        await query.message.delete()
        waiting_for_promote[user_id] = True
        await client.send_message(
            chat_id=user_id,
            text="<blockquote><b>👑 Sᴇɴᴅ ᴛʜᴇ Cʜᴀɴɴᴇʟ ID ᴛᴏ Pʀᴏᴍᴏᴛᴇ ᴛʜᴇ Usᴇʀʙᴏᴛ ɪɴ:</b>\n(Sᴇɴᴅ 'cancel' ᴛᴏ ᴀʙᴏʀᴛ)</blockquote>",
            parse_mode=ParseMode.HTML
        )
        await query.answer()


# 🛠️ SESSION RECEIVER & AUTO-PROMOTER
@Bot.on_message(filters.private & filters.text, group=-2)
async def native_input_receiver(client: Bot, message: Message):
    user_id = message.from_user.id
    
    # 1. HANDLING SESSION INPUT
    if waiting_for_session.get(user_id):
        session_str = message.text
        del waiting_for_session[user_id]
        
        if session_str.lower() == "cancel":
            return await message.reply("<blockquote><b>❌ Pʀᴏᴄᴇss Cᴀɴᴄᴇʟʟᴇᴅ.</b></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            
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
            
            # --- AUTO PROMOTE IN FSUB CHANNELS ---
            await temp_msg.edit("<blockquote><i>🔄 Aᴜᴛᴏ-Pʀᴏᴍᴏᴛɪɴɢ Usᴇʀʙᴏᴛ ɪɴ Fsᴜʙ ᴄʜᴀɴɴᴇʟs...</i></blockquote>", parse_mode=ParseMode.HTML)
            promoted_count = 0
            fsub_channels = await get_fsub_channels()
            
            if fsub_channels:
                for ch_id in fsub_channels:
                    try:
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
                        promoted_count += 1
                    except Exception:
                        pass
                        
            success_text = (
                f"<blockquote><b>✅ Usᴇʀʙᴏᴛ Aᴅᴅᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!</b>\n\n"
                f"<b>👤 Nᴀᴍᴇ:</b> {me.first_name}\n"
                f"<b>🆔 ID:</b> <code>{me.id}</code>\n"
                f"<b>🔗 Usᴇʀɴᴀᴍᴇ:</b> @{me.username if me.username else 'None'}\n\n"
                f"<i>👑 Aᴜᴛᴏ-Pʀᴏᴍᴏᴛᴇᴅ ɪɴ {promoted_count} Fsᴜʙ Cʜᴀɴɴᴇʟs.</i>\n"
                f"<i>Lᴇᴀᴠᴇ ᴛʀᴀᴄᴋᴇʀ ɪs ɴᴏᴡ ᴀᴄᴛɪᴠᴇ.</i></blockquote>"
            )
            await temp_msg.edit(success_text, reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
        except Exception as e:
            await temp_msg.edit(f"<blockquote><b>❌ Iɴᴠᴀʟɪᴅ Sᴇssɪᴏɴ!</b>\nEʀʀᴏʀ: <code>{e}</code></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            
        message.stop_propagation()

    # 2. HANDLING MANUAL PROMOTE INPUT
    elif waiting_for_promote.get(user_id):
        chat_id_str = message.text
        del waiting_for_promote[user_id]
        
        if chat_id_str.lower() == "cancel":
            return await message.reply("<blockquote><b>❌ Pʀᴏᴄᴇss Cᴀɴᴄᴇʟʟᴇᴅ.</b></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            
        temp_msg = await message.reply("<blockquote><i>🔄 Pʀᴏᴍᴏᴛɪɴɢ Usᴇʀʙᴏᴛ...</i></blockquote>", parse_mode=ParseMode.HTML)
        try:
            ch_id = int(chat_id_str)
            me = await USERBOT.get_me()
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
            await temp_msg.edit(f"<blockquote><b>👑 Usᴇʀʙᴏᴛ Sᴜᴄᴄᴇssғᴜʟʟʏ Pʀᴏᴍᴏᴛᴇᴅ ɪɴ:</b>\n<code>{ch_id}</code></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
        except Exception as e:
            await temp_msg.edit(f"<blockquote><b>❌ Fᴀɪʟᴇᴅ ᴛᴏ Pʀᴏᴍᴏᴛᴇ!</b>\nMᴀᴋᴇ sᴜʀᴇ ᴛʜᴇ Bᴏᴛ ɪs ᴀɴ Aᴅᴍɪɴ ɪɴ ᴛʜᴀᴛ Cʜᴀɴɴᴇʟ.\nEʀʀᴏʀ: <code>{e}</code></blockquote>", reply_markup=get_panel_markup(), parse_mode=ParseMode.HTML)
            
        message.stop_propagation()
