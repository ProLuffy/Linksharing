# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ 
import asyncio
from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.enums import ChatAction, ChatMemberStatus
from pyrogram.errors import UserNotParticipant
from bot import Bot
from helper_func import is_owner_or_admin, is_admin
from config import OWNER_ID
from database.database import add_fsub_channel, remove_fsub_channel, get_fsub_channels, database

# --- DATABASES ---
fsub_settings_col = database['fsub_settings']
rqst_fsub_data = database['request_forcesub']
rqst_fsub_Channel_data = database['request_forcesub_channel']
store_reqLink_data = database['store_reqLink']
req_db = database['pending_requests']  # <-- Try Again bypass DB

async def get_reqLink_channels():
    channel_docs = await store_reqLink_data.find().to_list(length=None)
    channel_ids = [doc['_id'] for doc in channel_docs]
    return channel_ids

async def get_stored_reqLink(channel_id: int):
    data = await store_reqLink_data.find_one({'_id': channel_id})
    if data:
        return data.get('link')
    return None

async def store_reqLink(channel_id: int, link: str):
    await store_reqLink_data.update_one(
        {'_id': channel_id}, 
        {'$set': {'link': link}}, 
        upsert=True
    )

async def del_stored_reqLink(channel_id: int):
    await store_reqLink_data.delete_one({'_id': channel_id})
        
async def get_request_forcesub():
    doc = await fsub_settings_col.find_one({"_id": "req_fsub_mode"})
    return doc["enabled"] if doc else False

async def set_request_forcesub(enabled: bool):
    await fsub_settings_col.update_one({"_id": "req_fsub_mode"}, {"$set": {"enabled": enabled}}, upsert=True)

# --- FSUB CHECKER LOGIC ---
async def check_fsub(client: Bot, message: Message):
    user_id = message.from_user.id
    
    # Bypass Force Sub for Admins and Owner
    if user_id == OWNER_ID or await is_admin(user_id):
        return True

    fsub_channels = await get_fsub_channels()
    if not fsub_channels:
        return True # Koi FSub channels set nahi hai toh pass

    not_joined_channels = []
    is_req_mode = await get_request_forcesub()

    # DB fetch karo pending requests walon ke liye
    pending_doc = await req_db.find_one({"user_id": user_id})
    pending_channels = pending_doc.get("channels", []) if pending_doc else []

    for channel_id in fsub_channels:
        try:
            member = await client.get_chat_member(channel_id, user_id)
            if member.status in [ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                # SAFETY FIX: Agar user actually member hai, toh ensure karo DB se uski Request ud chuki ho
                if channel_id in pending_channels:
                    await req_db.update_one({"user_id": user_id}, {"$pull": {"channels": channel_id}})
                continue
            elif member.status in [ChatMemberStatus.BANNED, ChatMemberStatus.RESTRICTED, ChatMemberStatus.LEFT]:
                # Chalaaki se leave kiya toh DB saaf karo
                if channel_id in pending_channels:
                    await req_db.update_one({"user_id": user_id}, {"$pull": {"channels": channel_id}})
                not_joined_channels.append(channel_id)
        except UserNotParticipant:
            # TRY AGAIN BYPASS YAHAN HAI 👇
            if channel_id in pending_channels:
                continue # Request hold pe hai, toh aage badhne do!
            else:
                not_joined_channels.append(channel_id) # Leave karne walo ko yahan block milega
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
            # Maintain payload for try again button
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

# --- COMMANDS ---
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
        return await pro.edit("<b>⁉️ Pʟᴇᴀsᴇ, Pʀᴏᴠɪᴅᴇ ᴠᴀʟɪᴅ ɪᴅs ᴏʀ ᴀʀɢᴜᴍᴇɴᴛs\n<blockquote><u>EXAMPLES</u> :\n/del_fsub [channel_ids] :</b> ᴛᴏ ᴅᴇʟᴇᴛᴇ ᴏɴᴇ ᴏʀ ᴍᴜʟᴛɪᴘʟᴇ sᴘᴇᴄɪғɪᴇᴅ ɪᴅs\n<code>/del_fsub all</code> : ᴛᴏ ᴅᴇʟᴇᴛᴇ ᴀʟʟ ᴀᴠᴀɪʟᴀʙʟᴇ ғᴏʀᴄᴇ-sᴜʙ ɪᴅs</blockquote>", reply_markup=reply_markup)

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
    
