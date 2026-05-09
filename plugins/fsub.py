import asyncio
import motor.motor_asyncio
from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, ChatJoinRequest, ChatMemberUpdated
from pyrogram.enums import ChatAction, ChatMemberStatus
from pyrogram.errors import UserNotParticipant
from bot import Bot
from helper_func import is_owner_or_admin, is_admin
from config import OWNER_ID, DB_URI, DB_NAME
from database.database import add_fsub_channel, remove_fsub_channel, get_fsub_channels

# --- DIRECT MONGODB CONNECTION ---
dbclient = motor.motor_asyncio.AsyncIOMotorClient(DB_URI)
database = dbclient[DB_NAME]

fsub_settings_col = database['fsub_settings']
req_db = database['pending_requests']

async def get_request_forcesub():
    doc = await fsub_settings_col.find_one({"_id": "req_fsub_mode"})
    return doc["enabled"] if doc else False

async def set_request_forcesub(enabled: bool):
    await fsub_settings_col.update_one({"_id": "req_fsub_mode"}, {"$set": {"enabled": enabled}}, upsert=True)


# ==========================================
# 🔥 REQUEST HOLD & LEAVE BYPASS LOGIC 🔥
# ==========================================

# 1. Jaise hi request aayegi, Bypass DB me save kar lo
@Bot.on_chat_join_request(filters.group | filters.channel)
async def save_request_access(client: Bot, chat_join_request: ChatJoinRequest):
    chat_id = chat_join_request.chat.id
    user_id = chat_join_request.from_user.id
    
    await req_db.update_one(
        {"user_id": user_id},
        {"$addToSet": {"channels": chat_id}},
        upsert=True
    )

# 2. Jab bhi user ka status change ho (Join/Leave/Approve/Ban), DB clear karo
@Bot.on_chat_member_updated()
async def clear_pending_on_update(client: Bot, update: ChatMemberUpdated):
    # Sahi user ID nikalna zaroori hai
    user = None
    if update.new_chat_member:
        user = update.new_chat_member.user
    elif update.old_chat_member:
        user = update.old_chat_member.user
        
    if not user:
        return
        
    user_id = user.id
    chat_id = update.chat.id
    
    # Agar usne properly Join kiya, ya Leave kiya, toh wo pending state se bahar hai
    # Toh usko Bypass DB se hamesha ke liye uda do
    await req_db.update_one(
        {"user_id": user_id}, 
        {"$pull": {"channels": chat_id}}
    )


# ==========================================
# 🔥 MAIN FSUB CHECKER (BULLETPROOF) 🔥
# ==========================================
async def check_fsub(client: Bot, message: Message):
    user_id = message.from_user.id
    
    if user_id == OWNER_ID or await is_admin(user_id):
        return True

    fsub_channels = await get_fsub_channels()
    if not fsub_channels:
        return True

    not_joined_channels = []
    is_req_mode = await get_request_forcesub()

    # DB fetch karo bypass walon ke liye
    pending_doc = await req_db.find_one({"user_id": user_id})
    pending_channels = pending_doc.get("channels", []) if pending_doc else []

    for channel_id in fsub_channels:
        try:
            # 1. Live API Check
            member = await client.get_chat_member(channel_id, user_id)
            
            # Agar chalaaki se Leave kiya ya Ban ho gaya hai
            if member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED, ChatMemberStatus.RESTRICTED]:
                if channel_id in pending_channels:
                    # Chori pakdi gayi, uski DB record clean kar do!
                    await req_db.update_one({"user_id": user_id}, {"$pull": {"channels": channel_id}})
                not_joined_channels.append(channel_id)
            else:
                # Proper channel member hai. Agar DB me atka hua hai toh saaf kar do
                if channel_id in pending_channels:
                    await req_db.update_one({"user_id": user_id}, {"$pull": {"channels": channel_id}})
                continue
                
        except UserNotParticipant:
            # 2. Agar API ne kaha Not Participant
            if channel_id in pending_channels:
                continue # Request Hold me hai -> Pass! (Yehi tu chahta tha)
            else:
                not_joined_channels.append(channel_id) # Join hi nahi kiya -> Block!
                
        except Exception as e:
            if channel_id not in pending_channels:
                not_joined_channels.append(channel_id)

    if not_joined_channels:
        buttons = []
        for ch_id in not_joined_channels:
            try:
                chat = await client.get_chat(ch_id)
                if is_req_mode:
                    invite = await client.create_chat_invite_link(chat_id=ch_id, creates_join_request=True)
                    link = invite.invite_link
                else:
                    link = chat.invite_link
                    if not link:
                        link = await client.export_chat_invite_link(ch_id)
                        
                buttons.append([InlineKeyboardButton(f"• Jᴏɪɴ {chat.title} •", url=link)])
            except:
                continue
        
        try:
            payload = message.command[1] if len(message.command) > 1 else ""
            try_again_link = f"https://t.me/{client.username}?start={payload}" if payload else f"https://t.me/{client.username}?start"
            buttons.append([InlineKeyboardButton("♻️ Tʀʏ Aɢᴀɪɴ ♻️", url=try_again_link)])
        except:
            pass

        reply_markup = InlineKeyboardMarkup(buttons)
        await message.reply_photo(
            photo="https://telegra.ph/file/f3d3aff9ec422158feb05-d2180e3665e0ac4d32.jpg", 
            caption=(
                f"<b>⚠️ Hᴇʟʟᴏ {message.from_user.mention},</b>\n\n"
                f"<b><blockquote>ʏᴏᴜ ᴍᴜsᴛ ᴊᴏɪɴ ᴏᴜʀ ᴜᴘᴅᴀᴛᴇs ᴄʜᴀɴɴᴇʟ(s) ᴛᴏ ᴜsᴇ ᴛʜɪs ʙᴏᴛ! "
                f"ᴘʟᴇᴀsᴇ ᴊᴏɪɴ ғʀᴏᴍ ᴛʜᴇ ʟɪɴᴋ ʙᴇʟᴏᴡ ᴀɴᴅ ᴛʜᴇɴ ᴄʟɪᴄᴋ ᴏɴ ᴛʀʏ ᴀɢᴀɪɴ.</blockquote></b>"
            ),
            reply_markup=reply_markup
        )
        return False

    return True

# ==========================================
# 🔥 FSUB COMMANDS 🔥
# ==========================================
@Bot.on_message(filters.command('add_fsub') & filters.private & is_owner_or_admin)
async def add_forcesub(client: Bot, message: Message):
    pro = await message.reply("<b><i>Pʀᴏᴄᴇssɪɴɢ....</i></b>", quote=True)
    check = 0
    channel_ids = await get_fsub_channels()
    fsubs = message.text.split()[1:]

    reply_markup = InlineKeyboardMarkup([[InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]])
    
    if not fsubs:
        await pro.edit("<b>Yᴏᴜ ɴᴇᴇᴅ ᴛᴏ Aᴅᴅ ᴄʜᴀɴɴᴇʟ ɪᴅs\n<blockquote><u>EXAMPLE</u> :\n/add_fsub [channel_ids] :</b> ʏᴏᴜ ᴄᴀɴ ᴀᴅᴅ ᴏɴᴇ ᴏʀ ᴍᴜʟᴛɪᴘʟᴇ ᴄʜᴀɴɴᴇʟ ɪᴅ ᴀᴛ ᴀ ᴛɪᴍᴇ.</blockquote>", reply_markup=reply_markup)
        return

    channel_list = ""
    for sub_id in fsubs:
        try:
            id_int = int(sub_id)
        except ValueError:
            channel_list += f"<b><blockquote>ɪɴᴠᴀʟɪᴅ ɪᴅ: <code>{sub_id}</code></blockquote></b>\n\n"
            continue
            
        if id_int in channel_ids:
            channel_list += f"<blockquote><b>ɪᴅ: <code>{id_int}</code>, ᴀʟʀᴇᴀᴅʏ ᴇxɪsᴛ..</b></blockquote>\n\n"
            continue
            
        if sub_id.startswith('-') and sub_id[1:].isdigit():
            try:
                data = await client.get_chat(id_int)
                link = data.invite_link
                cname = data.title

                if not link:
                    link = await client.export_chat_invite_link(id_int)
                    
                channel_list += f"<b><blockquote>NAME: <a href={link}>{cname}</a> (ID: <code>{id_int}</code>)</blockquote></b>\n\n"
                
                await add_fsub_channel(id_int)
                check += 1
                
            except Exception as e:
                channel_list += f"<b><blockquote>ɪᴅ: <code>{id_int}</code>\n<i>ᴜɴᴀʙʟᴇ ᴛᴏ ᴀᴅᴅ ғᴏʀᴄᴇ-sᴜʙ. Cʜᴇᴄᴋ ᴛʜᴇ ᴄʜᴀɴɴᴇʟ ɪᴅ ᴏʀ ʙᴏᴛ ᴘᴇʀᴍɪssɪᴏɴs</i></blockquote></b>\n\n"
        else:
            channel_list += f"<b><blockquote>ɪɴᴠᴀʟɪᴅ ɪᴅ ғᴏʀᴍᴀᴛ: <code>{sub_id}</code></blockquote></b>\n\n"
    
    if check > 0:
        await pro.edit(f'<b>{check} Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟ(s) Aᴅᴅᴇᴅ ✅</b>\n\n{channel_list}', reply_markup=reply_markup, disable_web_page_preview=True)
    else:
        await pro.edit(f'<b>❌ Eʀʀᴏʀ ᴏᴄᴄᴜʀᴇᴅ ᴡʜɪʟᴇ Aᴅᴅɪɴɢ Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟs</b>\n\n{channel_list.strip()}\n\n<b><i>Pʟᴇᴀsᴇ ᴛʀʏ ᴀɢᴀɪɴ...</i></b>', reply_markup=reply_markup, disable_web_page_preview=True)

@Bot.on_message(filters.command('del_fsub') & filters.private & is_owner_or_admin)
async def delete_all_forcesub(client: Bot, message: Message):
    pro = await message.reply("<b><i>Pʀᴏᴄᴇssɪɴɢ....</i></b>", quote=True)
    channels = await get_fsub_channels()
    fsubs = message.text.split()[1:]

    reply_markup = InlineKeyboardMarkup([[InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]])

    if not fsubs:
        return await pro.edit("<b>⁉️ Pʟᴇᴀsᴇ, Pʀᴏᴠɪᴅᴇ ᴠᴀʟɪᴅ ɪᴅs ᴏʀ ᴀʀɢᴜᴍᴇɴᴛs\n<blockquote><u>EXAMPLES</u> :\n/del_fsub [channel_ids] :</b> ᴛᴏ ᴅᴇʟᴇᴛᴇ ᴏɴᴇ ᴏʀ ᴍᴜʟᴛɪᴘʟᴇ sᴘᴇᴄɪғɪᴇᴅ ɪᴅs\n<code>/del_fsub all</code> : ᴛᴏ ᴅᴇʟᴇᴛᴇ ᴀʟʟ ᴀᴠᴀɪʟᴀʙʟᴇ ғᴏʀ force-sᴜʙ ɪᴅs</blockquote>", reply_markup=reply_markup)

    if len(fsubs) == 1 and fsubs[0].lower() == "all":
        if channels:
            for ch_id in channels:
                await remove_fsub_channel(ch_id)
                    
            ids = "\n".join(f"<blockquote><code>{channel}</code> ✅</blockquote>" for channel in channels)
            return await pro.edit(f"<b>⛔️ Aʟʟ ᴀᴠᴀɪʟᴀʙʟᴇ Cʜᴀɴɴᴇʟ ɪᴅ ᴀʀᴇ Dᴇʟᴇᴛᴇᴅ :\n{ids}</b>", reply_markup=reply_markup)
        else:
            return await pro.edit("<b><blockquote>⁉️ Nᴏ Cʜᴀɴɴᴇʟ ɪᴅ ᴀᴠᴀɪʟᴀʙʟᴇ ᴛᴏ Dᴇʟᴇᴛᴇ</blockquote></b>", reply_markup=reply_markup)
            
    if channels:
        passed = ''
        for sub_id in fsubs:
            try:
                ch_id = int(sub_id)
            except ValueError:
                passed += f"<b><blockquote><i>ɪɴᴠᴀʟɪᴅ ɪᴅ: <code>{sub_id}</code></i></blockquote></b>\n"
                continue
            if ch_id in channels:
                await remove_fsub_channel(ch_id)
                passed += f"<blockquote><code>{ch_id}</code> ✅</blockquote>\n"
            else:
                passed += f"<b><blockquote><code>{ch_id}</code> ɴᴏᴛ ɪɴ ғᴏʀᴄᴇ-sᴜʙ ᴄʜᴀɴɴᴇʟs</blockquote></b>\n"
                
        await pro.edit(f"<b>⛔️ Pʀᴏᴠɪᴅᴇᴅ Cʜᴀɴɴᴇʟ ɪᴅ ᴀʀᴇ Dᴇʟᴇᴛᴇᴅ :\n\n{passed}</b>", reply_markup=reply_markup)
    else:
        await pro.edit("<b><blockquote>⁉️ Nᴏ Cʜᴀɴɴᴇʟ ɪᴅ ᴀᴠᴀɪʟᴀʙʟᴇ ᴛᴏ Dᴇʟᴇᴛᴇ</blockquote></b>", reply_markup=reply_markup)

@Bot.on_message(filters.command('fsub_chnl') & filters.private & is_owner_or_admin)
async def get_forcesub(client: Bot, message: Message):
    pro = await message.reply("<b><i>Pʀᴏᴄᴇssɪɴɢ....</i></b>", quote=True)
    channels = await get_fsub_channels()
    
    reply_markup = InlineKeyboardMarkup([[InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]])

    if not channels:
        return await pro.edit("<b><blockquote>❌ Nᴏ Fᴏʀᴄᴇ Sᴜʙ Cʜᴀɴɴᴇʟ Fᴏᴜɴᴅ !</b></blockquote>", reply_markup=reply_markup)

    channel_list = ""
    for ch_id in channels:
        await message.reply_chat_action(ChatAction.TYPING)
        try:
            data = await client.get_chat(ch_id)
            link = data.invite_link
            cname = data.title

            if not link:
                link = await client.export_chat_invite_link(ch_id)
                
            channel_list += f"<b><blockquote>NAME: <a href={link}>{cname}</a>\n(ID: <code>{ch_id}</code>)</blockquote></b>\n\n"
            
        except Exception as e:
            channel_list += f"<b><blockquote>ɪᴅ: <code>{ch_id}</code>\n<i>ᴜɴᴀʙʟᴇ ᴛᴏ ʟᴏᴀᴅ ᴏᴛʜᴇʀ ᴅᴇᴛᴀɪʟs..</i></blockquote></b>\n\n"
        
        await asyncio.sleep(0.3)
            
    await message.reply_chat_action(ChatAction.CANCEL)
    await pro.edit(f"<b>⚡ 𝗙𝗢𝗥𝗖𝗘-𝗦𝗨𝗕 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 𝗟𝗜𝗦𝗧 :</b>\n\n{channel_list}", reply_markup=reply_markup, disable_web_page_preview=True)

@Bot.on_message(filters.command('req_fsub') & filters.private & is_owner_or_admin)
async def handle_reqFsub(client: Bot, message: Message):
    await message.reply_chat_action(ChatAction.TYPING)
    try:
        is_on = await get_request_forcesub()
        on_txt = "<b>Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ Sᴜʙ is currently <u>ENABLED</u>.\nUsers will get Join Request links.</b>"
        off_txt = "<b>Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ Sᴜʙ is currently <u>DISABLED</u>.\nUsers will get direct Join links.</b>"
        
        texting = on_txt if is_on else off_txt

        button = [
            [InlineKeyboardButton(f"{'🟢 ' if is_on else ''}ON", callback_data="chng_req_on"), 
             InlineKeyboardButton(f"{'🔴 ' if not is_on else ''}OFF", callback_data="chng_req_off")],
            [InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]
        ]
        
        await message.reply(text=f"<b>🔧 Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ Sᴜʙ Mᴏᴅᴇ</b>\n\n{texting}", reply_markup=InlineKeyboardMarkup(button))
        
    except Exception as e:
        reply_markup = InlineKeyboardMarkup([[InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]])
        await message.reply(f"<b>! Eʀʀᴏʀ Oᴄᴄᴜʀᴇᴅ..\n<blockquote>Rᴇᴀsᴏɴ:</b> {e}</blockquote>", reply_markup=reply_markup)

@Bot.on_callback_query(filters.regex(r"chng_req_(on|off)"))
async def toggle_req_fsub(client: Bot, query):
    action = query.data.split("_")[-1]
    await set_request_forcesub(action == "on")
    
    is_on = action == "on"
    on_txt = "<b>Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ Sᴜʙ is currently <u>ENABLED</u>.\nUsers will get Join Request links.</b>"
    off_txt = "<b>Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ Sᴜʙ is currently <u>DISABLED</u>.\nUsers will get direct Join links.</b>"
    
    button = [
        [InlineKeyboardButton(f"{'🟢 ' if is_on else ''}ON", callback_data="chng_req_on"), 
         InlineKeyboardButton(f"{'🔴 ' if not is_on else ''}OFF", callback_data="chng_req_off")],
        [InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data="close")]
    ]
    
    await query.message.edit_text(f"<b>🔧 Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ Sᴜʙ Mᴏᴅᴇ</b>\n\n{on_txt if is_on else off_txt}", reply_markup=InlineKeyboardMarkup(button))
    await query.answer(f"Request Force Sub set to {action.upper()}", show_alert=True)
    
