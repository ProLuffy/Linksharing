# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ 
import asyncio
from pyrogram import filters, Client
from pyrogram.types import Message, InlineKeyboardMarkup, CallbackQuery
from pyrogram.enums import ChatAction, ChatMemberStatus, ParseMode
from pyrogram.errors import UserNotParticipant, MessageNotModified
from bot import Bot
from helper_func import is_owner_or_admin, is_admin
from config import OWNER_ID
from database.database import add_fsub_channel, remove_fsub_channel, get_fsub_channels, database

# --- KURIGRAM COLORED BUTTONS LOGIC ---
from pyrogram.types import InlineKeyboardButton as PyroButton

class ButtonStyle:
    PRIMARY = "primary"
    SUCCESS = "success"
    DANGER = "danger"

class Button(PyroButton):
    def __init__(self, text, callback_data=None, url=None, web_app=None,
                 login_url=None, user_id=None, switch_inline_query=None,
                 switch_inline_query_current_chat=None, callback_game=None,
                 requires_password=None, pay=None, copy_text=None,
                 icon_custom_emoji_id=None, style=None):
        if style is None:
            lower_text = text.lower()
            if any(x in lower_text for x in ["close", "cancel", "delete", "ban", "❌", "✖️", "back", "⬅️", "del", "remove", "➖", "🗑", "off", "🔴"]):
                style = ButtonStyle.DANGER
            elif any(x in lower_text for x in ["done", "download", "✅", "📥", "success", "add", "➕", "start", "join", "watch", "on", "🟢"]):
                style = ButtonStyle.SUCCESS
            else:
                style = ButtonStyle.PRIMARY

        super().__init__(text, callback_data=callback_data, url=url, web_app=web_app,
                         login_url=login_url, user_id=user_id, switch_inline_query=switch_inline_query,
                         switch_inline_query_current_chat=switch_inline_query_current_chat,
                         callback_game=callback_game, requires_password=requires_password,
                         pay=pay, copy_text=copy_text, icon_custom_emoji_id=icon_custom_emoji_id)
        self.style = style

# --- DATABASES ---
fsub_settings_col = database['fsub_settings']
rqst_fsub_data = database['request_forcesub']
rqst_fsub_Channel_data = database['request_forcesub_channel']
store_reqLink_data = database['store_reqLink']
req_db = database['pending_requests']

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
    
    if user_id == OWNER_ID or await is_admin(user_id):
        return True

    fsub_channels = await get_fsub_channels()
    if not fsub_channels:
        return True 

    not_joined_channels = []
    is_req_mode = await get_request_forcesub()

    pending_doc = await req_db.find_one({"user_id": user_id})
    pending_channels = pending_doc.get("channels", []) if pending_doc else []

    for channel_id in fsub_channels:
        try:
            member = await client.get_chat_member(channel_id, user_id)
            if member.status in [ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]:
                if channel_id in pending_channels:
                    await req_db.update_one({"user_id": user_id}, {"$pull": {"channels": channel_id}})
                continue
            elif member.status in [ChatMemberStatus.BANNED, ChatMemberStatus.RESTRICTED, ChatMemberStatus.LEFT]:
                if channel_id in pending_channels:
                    await req_db.update_one({"user_id": user_id}, {"$pull": {"channels": channel_id}})
                not_joined_channels.append(channel_id)
        except UserNotParticipant:
            if channel_id in pending_channels:
                continue 
            else:
                not_joined_channels.append(channel_id) 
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
                        
                buttons.append([Button(f"• Jᴏɪɴ {chat.title} •", url=link, style=ButtonStyle.SUCCESS)])
            except:
                continue
        
        try:
            payload = message.command[1] if len(message.command) > 1 else ""
            try_again_link = f"https://t.me/{client.username}?start={payload}" if payload else f"https://t.me/{client.username}?start"
            buttons.append([Button("♻️ Tʀʏ Aɢᴀɪɴ ♻️", url=try_again_link, style=ButtonStyle.PRIMARY)])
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
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML
        )
        return False

    return True

# --- COMMANDS ---
@Bot.on_message(filters.command('add_fsub') & filters.private & is_owner_or_admin)
async def add_forcesub(client: Bot, message: Message):
    pro = await message.reply("<blockquote><b><i>🔄 Pʀᴏᴄᴇssɪɴɢ....</i></b></blockquote>", quote=True, parse_mode=ParseMode.HTML)
    check = 0
    channel_ids = await get_fsub_channels()
    fsubs = message.text.split()[1:]

    reply_markup = InlineKeyboardMarkup([[Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]])
    
    if not fsubs:
        try:
            await pro.edit("<blockquote><b>❌ Yᴏᴜ ɴᴇᴇᴅ ᴛᴏ ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ Iᴅs!</b>\n\n<b>Exᴀᴍᴘʟᴇ:</b>\n<code>/add_fsub [channel_ids]</code> : Yᴏᴜ ᴄᴀɴ ᴀᴅᴅ ᴏɴᴇ ᴏʀ ᴍᴜʟᴛɪᴘʟᴇ Cʜᴀɴɴᴇʟ Iᴅs ᴀᴛ ᴀ ᴛɪᴍᴇ.</blockquote>", reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        except MessageNotModified:
            pass
        return

    channel_list = ""
    for sub_id in fsubs:
        try:
            id_int = int(sub_id)
        except ValueError:
            channel_list += f"<blockquote>❌ <b>Iɴᴠᴀʟɪᴅ ID:</b> <code>{sub_id}</code></blockquote>\n"
            continue
            
        if id_int in channel_ids:
            channel_list += f"<blockquote>⚠️ <b>ID:</b> <code>{id_int}</code> ᴀʟʀᴇᴀᴅʏ ᴇxɪsᴛs.</blockquote>\n"
            continue
            
        if sub_id.startswith('-') and sub_id[1:].isdigit():
            try:
                data = await client.get_chat(id_int)
                link = data.invite_link
                cname = data.title

                if not link:
                    link = await client.export_chat_invite_link(id_int)
                    
                channel_list += f"<blockquote>✅ <b>Nᴀᴍᴇ:</b> <a href={link}>{cname}</a>\n<b>ID:</b> <code>{id_int}</code></blockquote>\n"
                
                await add_fsub_channel(id_int)
                check += 1
                
            except Exception as e:
                channel_list += f"<blockquote>❌ <b>ID:</b> <code>{id_int}</code>\n<i>Uɴᴀʙʟᴇ ᴛᴏ ᴀᴅᴅ Fᴏʀᴄᴇ-Sᴜʙ. Cʜᴇᴄᴋ Bᴏᴛ ᴘᴇʀᴍɪssɪᴏɴs.</i></blockquote>\n"
        else:
            channel_list += f"<blockquote>❌ <b>Iɴᴠᴀʟɪᴅ ID Fᴏʀᴍᴀᴛ:</b> <code>{sub_id}</code></blockquote>\n"
    
    try:
        if check > 0:
            await pro.edit(f'<blockquote><b>✅ {check} Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟ(s) Aᴅᴅᴇᴅ!</b></blockquote>\n\n{channel_list}', reply_markup=reply_markup, disable_web_page_preview=True, parse_mode=ParseMode.HTML)
        else:
            await pro.edit(f'<blockquote><b>❌ Eʀʀᴏʀ ᴏᴄᴄᴜʀᴇᴅ ᴡʜɪʟᴇ ᴀᴅᴅɪɴɢ.</b></blockquote>\n\n{channel_list}', reply_markup=reply_markup, disable_web_page_preview=True, parse_mode=ParseMode.HTML)
    except MessageNotModified:
        pass

@Bot.on_message(filters.command('del_fsub') & filters.private & is_owner_or_admin)
async def delete_all_forcesub(client: Bot, message: Message):
    pro = await message.reply("<blockquote><b><i>🔄 Pʀᴏᴄᴇssɪɴɢ....</i></b></blockquote>", quote=True, parse_mode=ParseMode.HTML)
    channels = await get_fsub_channels()
    fsubs = message.text.split()[1:]

    reply_markup = InlineKeyboardMarkup([[Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]])

    if not fsubs:
        try:
            return await pro.edit("<blockquote><b>⁉️ Pʟᴇᴀsᴇ Pʀᴏᴠɪᴅᴇ Vᴀʟɪᴅ IDs!</b>\n\n<b>Exᴀᴍᴘʟᴇs:</b>\n<code>/del_fsub [channel_ids]</code> : Tᴏ ᴅᴇʟᴇᴛᴇ sᴘᴇᴄɪғɪᴇᴅ IDs\n<code>/del_fsub all</code> : Tᴏ ᴅᴇʟᴇᴛᴇ ALL IDs</blockquote>", reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        except MessageNotModified:
            return

    if len(fsubs) == 1 and fsubs[0].lower() == "all":
        if channels:
            for ch_id in channels:
                await remove_fsub_channel(ch_id)
            ids = "\n".join(f"<blockquote><code>{channel}</code> ✅</blockquote>" for channel in channels)
            try:
                return await pro.edit(f"<blockquote><b>⛔️ Aʟʟ Cʜᴀɴɴᴇʟ IDs Dᴇʟᴇᴛᴇᴅ:</b></blockquote>\n{ids}", reply_markup=reply_markup, parse_mode=ParseMode.HTML)
            except MessageNotModified:
                return
        else:
            try:
                return await pro.edit("<blockquote><b>⁉️ Nᴏ Cʜᴀɴɴᴇʟs Aᴠᴀɪʟᴀʙʟᴇ ᴛᴏ Dᴇʟᴇᴛᴇ.</b></blockquote>", reply_markup=reply_markup, parse_mode=ParseMode.HTML)
            except MessageNotModified:
                return
            
    if channels:
        passed = ''
        for sub_id in fsubs:
            try:
                ch_id = int(sub_id)
            except ValueError:
                passed += f"<blockquote>❌ <b>Iɴᴠᴀʟɪᴅ ID:</b> <code>{sub_id}</code></blockquote>\n"
                continue
            if ch_id in channels:
                await remove_fsub_channel(ch_id)
                passed += f"<blockquote>✅ <code>{ch_id}</code> Rᴇᴍᴏᴠᴇᴅ</blockquote>\n"
            else:
                passed += f"<blockquote>⚠️ <code>{ch_id}</code> ɴᴏᴛ ɪɴ Fᴏʀᴄᴇ-Sᴜʙ</blockquote>\n"
        try:
            await pro.edit(f"<blockquote><b>⛔️ Rᴇᴍᴏᴠᴀʟ Sᴛᴀᴛᴜs:</b></blockquote>\n\n{passed}", reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        except MessageNotModified:
            pass
    else:
        try:
            await pro.edit("<blockquote><b>⁉️ Nᴏ Cʜᴀɴɴᴇʟs Aᴠᴀɪʟᴀʙʟᴇ ᴛᴏ Dᴇʟᴇᴛᴇ.</b></blockquote>", reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        except MessageNotModified:
            pass

@Bot.on_message(filters.command('fsub_chnl') & filters.private & is_owner_or_admin)
async def get_forcesub(client: Bot, message: Message):
    pro = await message.reply("<blockquote><b><i>🔄 Pʀᴏᴄᴇssɪɴɢ....</i></b></blockquote>", quote=True, parse_mode=ParseMode.HTML)
    channels = await get_fsub_channels()
    
    reply_markup = InlineKeyboardMarkup([[Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]])

    if not channels:
        try:
            return await pro.edit("<blockquote><b>❌ Nᴏ Fᴏʀᴄᴇ-Sᴜʙ Cʜᴀɴɴᴇʟs Fᴏᴜɴᴅ!</b></blockquote>", reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        except MessageNotModified:
            return

    channel_list = "<blockquote><b>⚡ 𝗙𝗢𝗥𝗖𝗘-𝗦𝗨𝗕 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 𝗟𝗜𝗦𝗧:</b></blockquote>\n\n"
    for ch_id in channels:
        await message.reply_chat_action(ChatAction.TYPING)
        try:
            data = await client.get_chat(ch_id)
            link = data.invite_link
            cname = data.title

            if not link:
                link = await client.export_chat_invite_link(ch_id)
                
            channel_list += f"<blockquote><b>Nᴀᴍᴇ:</b> <a href={link}>{cname}</a>\n<b>ID:</b> <code>{ch_id}</code></blockquote>\n"
        except Exception as e:
            channel_list += f"<blockquote><b>ID:</b> <code>{ch_id}</code>\n<i>Uɴᴀʙʟᴇ ᴛᴏ ʟᴏᴀᴅ ᴅᴇᴛᴀɪʟs.</i></blockquote>\n"
        
        await asyncio.sleep(0.3)
            
    await message.reply_chat_action(ChatAction.CANCEL)
    try:
        await pro.edit(channel_list, reply_markup=reply_markup, disable_web_page_preview=True, parse_mode=ParseMode.HTML)
    except MessageNotModified:
        pass

@Bot.on_message(filters.command('req_fsub') & filters.private & is_owner_or_admin)
async def handle_reqFsub(client: Bot, message: Message):
    await message.reply_chat_action(ChatAction.TYPING)
    try:
        is_on = await get_request_forcesub()
        on_txt = "<blockquote><b>Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ-Sᴜʙ ɪs ᴄᴜʀʀᴇɴᴛʟʏ <u>ENABLED</u>.</b>\nUsᴇʀs ᴡɪʟʟ ɢᴇᴛ Jᴏɪɴ Rᴇǫᴜᴇsᴛ ʟɪɴᴋs.</blockquote>"
        off_txt = "<blockquote><b>Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ-Sᴜʙ ɪs ᴄᴜʀʀᴇɴᴛʟʏ <u>DISABLED</u>.</b>\nUsᴇʀs ᴡɪʟʟ ɢᴇᴛ Dɪʀᴇᴄᴛ Jᴏɪɴ ʟɪɴᴋs.</blockquote>"
        
        texting = on_txt if is_on else off_txt

        button = [
            [Button(f"{'🟢 ' if is_on else ''}ON", callback_data="chng_req_on", style=ButtonStyle.SUCCESS), 
             Button(f"{'🔴 ' if not is_on else ''}OFF", callback_data="chng_req_off", style=ButtonStyle.DANGER)],
            [Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
        ]
        
        await message.reply(
            text=f"<b>🔧 Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ-Sᴜʙ Mᴏᴅᴇ</b>\n\n{texting}", 
            reply_markup=InlineKeyboardMarkup(button),
            parse_mode=ParseMode.HTML
        )
        
    except Exception as e:
        reply_markup = InlineKeyboardMarkup([[Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]])
        await message.reply(f"<blockquote><b>! Eʀʀᴏʀ Oᴄᴄᴜʀᴇᴅ:</b>\n{e}</blockquote>", reply_markup=reply_markup, parse_mode=ParseMode.HTML)

@Bot.on_callback_query(filters.regex(r"chng_req_(on|off)"))
async def toggle_req_fsub(client: Bot, query: CallbackQuery):
    action = query.data.split("_")[-1]
    target_state = (action == "on")
    current_state = await get_request_forcesub()
    
    # SAFETY: Prevent MessageNotModified Error
    if target_state == current_state:
        return await query.answer(f"Already {'ON' if target_state else 'OFF'}!", show_alert=True)
        
    await set_request_forcesub(target_state)
    
    is_on = target_state
    on_txt = "<blockquote><b>Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ-Sᴜʙ ɪs ᴄᴜʀʀᴇɴᴛʟʏ <u>ENABLED</u>.</b>\nUsᴇʀs ᴡɪʟʟ ɢᴇᴛ Jᴏɪɴ Rᴇǫᴜᴇsᴛ ʟɪɴᴋs.</blockquote>"
    off_txt = "<blockquote><b>Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ-Sᴜʙ ɪs ᴄᴜʀʀᴇɴᴛʟʏ <u>DISABLED</u>.</b>\nUsᴇʀs ᴡɪʟʟ ɢᴇᴛ Dɪʀᴇᴄᴛ Jᴏɪɴ ʟɪɴᴋs.</blockquote>"
    
    button = [
        [Button(f"{'🟢 ' if is_on else ''}ON", callback_data="chng_req_on", style=ButtonStyle.SUCCESS), 
         Button(f"{'🔴 ' if not is_on else ''}OFF", callback_data="chng_req_off", style=ButtonStyle.DANGER)],
        [Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)]
    ]
    
    try:
        await query.message.edit_text(
            text=f"<b>🔧 Rᴇǫᴜᴇsᴛ Fᴏʀᴄᴇ-Sᴜʙ Mᴏᴅᴇ</b>\n\n{on_txt if is_on else off_txt}", 
            reply_markup=InlineKeyboardMarkup(button),
            parse_mode=ParseMode.HTML
        )
    except MessageNotModified:
        pass
        
    await query.answer(f"Request Force Sub set to {action.upper()}", show_alert=True)
    
