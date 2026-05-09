# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ # aNDI BANDI SANDI JISNE BHI CREDIT HATAYA USKI BANDI RAndi 
import asyncio
from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.enums import ChatAction, ChatMemberStatus
from pyrogram.errors import UserNotParticipant
from bot import Bot
from helper_func import is_owner_or_admin, is_admin
from config import OWNER_ID
from database.database import add_fsub_channel, remove_fsub_channel, get_fsub_channels, database

# --- FOR REQ_FSUB TOGGLE DB ---
fsub_settings_col = database['fsub_settings']
self.rqst_fsub_data = self.database['request_forcesub']
self.rqst_fsub_Channel_data = self.database['request_forcesub_channel']
self.store_reqLink_data = self.database['store_reqLink']
    
    # Get all available channel IDs in store_reqLink_data
async def get_reqLink_channels(self):
        # Retrieve all documents from store_reqLink_data
        channel_docs = await self.store_reqLink_data.find().to_list(length=None)
        # Extract the channel IDs from the documents
        channel_ids = [doc['_id'] for doc in channel_docs]
        return channel_ids

    # Get the stored link for a specific channel
async def get_stored_reqLink(self, channel_id: int):
        # Retrieve the stored link for a specific channel_id from store_reqLink_data
        data = await self.store_reqLink_data.find_one({'_id': channel_id})
        if data:
            return data.get('link')
        return None

    # Set (or update) the stored link for a specific channel
async def store_reqLink(self, channel_id: int, link: str):
        # Insert or update the link for the channel_id in store_reqLink_data
        await self.store_reqLink_data.update_one(
            {'_id': channel_id}, 
            {'$set': {'link': link}}, 
            upsert=True
        )

    # Delete the stored link and the channel from store_reqLink_data
async def del_stored_reqLink(self, channel_id: int):
        # Delete the document with the channel_id in store_reqLink_data
        await self.store_reqLink_data.delete_one({'_id': channel_id})
        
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

    for channel_id in fsub_channels:
        try:
            member = await client.get_chat_member(channel_id, user_id)
            if member.status in [ChatMemberStatus.BANNED, ChatMemberStatus.RESTRICTED, ChatMemberStatus.LEFT]:
                not_joined_channels.append(channel_id)
        except UserNotParticipant:
            not_joined_channels.append(channel_id)
        except Exception as e:
            print(f"FSub Check Error for channel {channel_id}: {e}")
            continue

    if not_joined_channels:
        buttons = []
        for ch_id in not_joined_channels:
            try:
                chat = await client.get_chat(ch_id)
                
                # Check for Request Fsub Mode vs Normal Invite Link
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
            photo="https://telegra.ph/file/f3d3aff9ec422158feb05-d2180e3665e0ac4d32.jpg", # Config wala image 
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

#Request force sub mode commad,,,,,,
@Bot.on_message(filters.command('req_fsub') & filters.private & ~banUser)
async def handle_reqFsub(client: Client, message: Message):
    await message.reply_chat_action(ChatAction.TYPING)
    try:
        on = off = ""
        if await kingdb.get_request_forcesub():
            on = "🟢"
            texting = on_txt
        else:
            off = "🔴"
            texting = off_txt

        button = [
            [InlineKeyboardButton(f"{on} ON", "chng_req"), InlineKeyboardButton(f"{off} OFF", "chng_req")],
            [InlineKeyboardButton("⚙️ Mᴏʀᴇ Sᴇᴛᴛɪɴɢs ⚙️", "more_settings")]
        ]
        await message.reply(text=RFSUB_CMD_TXT.format(req_mode=texting), reply_markup=InlineKeyboardMarkup(button), message_effect_id=5046509860389126442)
        
    except Exception as e:
        reply_markup = InlineKeyboardMarkup([[InlineKeyboardButton("Cʟᴏsᴇ ✖️", callback_data = "close")]])
        await message.reply(f"<b>! Eʀʀᴏʀ Oᴄᴄᴜʀᴇᴅ..\n<blockquote>Rᴇᴀsᴏɴ:</b> {e}</blockquote><b><i>Cᴏɴᴛᴀɴᴄᴛ ᴅᴇᴠᴇʟᴏᴘᴇʀ: @Shidoteshika1</i></b>", reply_markup=reply_markup)
        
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
  
#
# This handler captures membership updates (like when a user leaves, banned)
@Bot.on_chat_member_updated()
async def handle_Chatmembers(client, chat_member_updated: ChatMemberUpdated):    
    chat_id = chat_member_updated.chat.id

    if await kingdb.reqChannel_exist(chat_id):
        old_member = chat_member_updated.old_chat_member

        if not old_member:
            return
    
        if old_member.status == ChatMemberStatus.MEMBER:
            user_id = old_member.user.id

            if await kingdb.reqSent_user_exist(chat_id, user_id):
                await kingdb.del_reqSent_user(chat_id, user_id)
            
      
# This handler will capture any join request to the channel/group where the bot is an admin
@Bot.on_chat_join_request()
async def handle_join_request(client, chat_join_request):
    chat_id = chat_join_request.chat.id  
    
    if await kingdb.reqChannel_exist(chat_id):
        user_id = chat_join_request.from_user.id 

        if not await kingdb.reqSent_user_exist(chat_id, user_id):
            await kingdb.reqSent_user(chat_id, user_id)

        

  
