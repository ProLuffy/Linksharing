# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ 
# aNDI BANDI SANDI JISNE BHI CREDIT HATAYA USKI BANDI RAndi 
import asyncio
import base64
from bot import Bot
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, Message
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import UserNotParticipant, FloodWait, ChatAdminRequired, RPCError
from pyrogram.errors import InviteHashExpired, InviteRequestSent, MessageNotModified
from pyrogram.types import InlineKeyboardButton as PyroButton

from database.database import save_channel, delete_channel, get_channels
from database.database import save_encoded_link, save_encoded_link2, encode
from config import *
from helper_func import is_owner_or_admin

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

PAGE_SIZE = 6

# Revoke invite link after 5-10 minutes
async def revoke_invite_after_5_minutes(client: Bot, channel_id: int, link: str, is_request: bool = False):
    await asyncio.sleep(300)  # 5 minutes
    try:
        if is_request:
            await client.revoke_chat_invite_link(channel_id, link)
            print(f"Jᴏɪɴ ʀᴇǫᴜᴇsᴛ ʟɪɴᴋ ʀᴇᴠᴏᴋᴇᴅ ғᴏʀ ᴄʜᴀɴɴᴇʟ {channel_id}")
        else:
            await client.revoke_chat_invite_link(channel_id, link)
            print(f"Iɴᴠɪᴛᴇ ʟɪɴᴋ ʀᴇᴠᴏᴋᴇᴅ ғᴏʀ ᴄʜᴀɴɴᴇʟ {channel_id}")
    except Exception as e:
        print(f"Fᴀɪʟᴇᴅ ᴛᴏ ʀᴇᴠᴏᴋᴇ ɪɴᴠɪᴛᴇ ғᴏʀ ᴄʜᴀɴɴᴇʟ {channel_id}: {e}")

# Channel add cmd
@Bot.on_message(filters.command('addch') & filters.private & is_owner_or_admin)
async def set_channel(client: Bot, message: Message):
    try:
        channel_id = int(message.command[1])
    except (IndexError, ValueError):
        return await message.reply("<blockquote expandable><b>❌ Iɴᴠᴀʟɪᴅ ᴄʜᴀɴɴᴇʟ ID.</b>\nExᴀᴍᴘʟᴇ: <code>/addch &lt;channel_id&gt;</code></blockquote>", parse_mode=ParseMode.HTML)
    
    try:
        chat = await client.get_chat(channel_id)

        if chat.permissions and not (chat.permissions.can_post_messages or chat.permissions.can_edit_messages):
            return await message.reply(f"<blockquote expandable><b>⚠️ Pᴇʀᴍɪssɪᴏɴ Eʀʀᴏʀ</b>\nI ᴀᴍ ɪɴ {chat.title}, ʙᴜᴛ I ʟᴀᴄᴋ ᴘᴏsᴛɪɴɢ ᴏʀ ᴇᴅɪᴛɪɴɢ ᴘᴇʀᴍɪssɪᴏɴs.</blockquote>", parse_mode=ParseMode.HTML)
        
        await save_channel(channel_id)
        
        base64_invite = await save_encoded_link(channel_id)
        normal_link = f"https://t.me/{client.username}?start={base64_invite}"
        
        base64_request = await encode(str(channel_id))
        await save_encoded_link2(channel_id, base64_request)
        request_link = f"https://t.me/{client.username}?start=req_{base64_request}"
        
        reply_text = (
            f"<blockquote expandable><b>✅ Cʜᴀɴɴᴇʟ Sᴀᴠᴇᴅ!</b>\n{chat.title} ({channel_id}) ʜᴀs ʙᴇᴇɴ ᴀᴅᴅᴇᴅ sᴜᴄᴄᴇssғᴜʟʟʏ.\n\n"
            f"<b>🔗 Nᴏʀᴍᴀʟ Lɪɴᴋ:</b>\n<code>{normal_link}</code>\n\n"
            f"<b>🔗 Rᴇǫᴜᴇsᴛ Lɪɴᴋ:</b>\n<code>{request_link}</code></blockquote>"
        )
        return await message.reply(reply_text, parse_mode=ParseMode.HTML)
    
    except UserNotParticipant:
        return await message.reply("<blockquote expandable><b>❌ Nᴏᴛ A Mᴇᴍʙᴇʀ</b>\nI ᴀᴍ ɴᴏᴛ ᴀ ᴍᴇᴍʙᴇʀ ᴏғ ᴛʜɪs ᴄʜᴀɴɴᴇʟ. Pʟᴇᴀsᴇ ᴀᴅᴅ ᴍᴇ ᴀs Aᴅᴍɪɴ ᴀɴᴅ ᴛʀʏ ᴀɢᴀɪɴ.</blockquote>", parse_mode=ParseMode.HTML)
    except FloodWait as e:
        await asyncio.sleep(e.value)
        return await set_channel(client, message)
    except RPCError as e:
        return await message.reply(f"<blockquote expandable><b>⚠️ RPC Error:</b> {str(e)}</blockquote>", parse_mode=ParseMode.HTML)
    except Exception as e:
        return await message.reply(f"<blockquote expandable><b>⚠️ Unexpected Error:</b> {str(e)}</blockquote>", parse_mode=ParseMode.HTML)

# Delete channel command
@Bot.on_message(filters.command('delch') & filters.private & is_owner_or_admin)
async def del_channel(client: Bot, message: Message):
    try:
        channel_id = int(message.command[1])
    except (IndexError, ValueError):
        return await message.reply("<blockquote expandable><b>❌ Iɴᴠᴀʟɪᴅ ᴄʜᴀɴɴᴇʟ ID.</b>\nExᴀᴍᴘʟᴇ: <code>/delch &lt;channel_id&gt;</code></blockquote>", parse_mode=ParseMode.HTML)
    
    await delete_channel(channel_id)
    return await message.reply(f"<blockquote expandable><b>🗑 Cʜᴀɴɴᴇʟ Rᴇᴍᴏᴠᴇᴅ</b>\nCʜᴀɴɴᴇʟ <code>{channel_id}</code> ʜᴀs ʙᴇᴇɴ ʀᴇᴍᴏᴠᴇᴅ sᴜᴄᴄᴇssғᴜʟʟʏ ғʀᴏᴍ ᴅᴀᴛᴀʙᴀsᴇ.</blockquote>", parse_mode=ParseMode.HTML)

# Channel post command
@Bot.on_message(filters.command('ch_links') & filters.private & is_owner_or_admin)
async def channel_post(client: Bot, message: Message):
    channels = await get_channels()
    if not channels:
        return await message.reply("<blockquote><b>⚠️ Nᴏ Cʜᴀɴɴᴇʟs Fᴏᴜɴᴅ</b>\nPʟᴇᴀsᴇ ᴜsᴇ /addch ᴛᴏ ᴀᴅᴅ ᴀ ᴄʜᴀɴɴᴇʟ.</blockquote>", parse_mode=ParseMode.HTML)

    await send_channel_page(client, message, channels, page=0)

async def send_channel_page(client, message, channels, page, edit=False):
    total_pages = (len(channels) + PAGE_SIZE - 1) // PAGE_SIZE
    start_idx = page * PAGE_SIZE
    end_idx = start_idx + PAGE_SIZE
    buttons = []

    row = []
    for channel_id in channels[start_idx:end_idx]:
        try:
            base64_invite = await save_encoded_link(channel_id)
            button_link = f"https://t.me/{client.username}?start={base64_invite}"
            chat = await client.get_chat(channel_id)
            
            row.append(Button(chat.title, url=button_link, style=ButtonStyle.PRIMARY))
            
            if len(row) == 2:
                buttons.append(row)
                row = [] 
        except Exception as e:
            print(f"Error for channel {channel_id}: {e}")

    if row: 
        buttons.append(row)

    nav_buttons = []
    if page > 0:
        nav_buttons.append(Button("• Pʀᴇᴠɪᴏᴜs •", callback_data=f"channelpage_{page-1}", style=ButtonStyle.DANGER))
    if page < total_pages - 1:
        nav_buttons.append(Button("• Nᴇxᴛ •", callback_data=f"channelpage_{page+1}", style=ButtonStyle.SUCCESS))

    if nav_buttons:
        buttons.append(nav_buttons)

    reply_markup = InlineKeyboardMarkup(buttons)
    text = "<blockquote><b>🔗 Sᴇʟᴇᴄᴛ ᴀ Cʜᴀɴɴᴇʟ (Nᴏʀᴍᴀʟ Lɪɴᴋs):</b></blockquote>"
    
    try:
        if edit:
            await message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        else:
            await message.reply(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    except MessageNotModified:
        pass

@Bot.on_callback_query(filters.regex(r"channelpage_(\d+)"))
async def paginate_channels(client, callback_query):
    page = int(callback_query.data.split("_")[1])
    channels = await get_channels()
    await send_channel_page(client, callback_query.message, channels, page, edit=True)

# Request post command
@Bot.on_message(filters.command('reqlink') & filters.private & is_owner_or_admin)
async def req_post(client: Bot, message: Message):
    channels = await get_channels()
    if not channels:
        return await message.reply("<blockquote><b>⚠️ Nᴏ Cʜᴀɴɴᴇʟs Fᴏᴜɴᴅ</b>\nPʟᴇᴀsᴇ ᴜsᴇ /addch ᴛᴏ ᴀᴅᴅ ᴀ ᴄʜᴀɴɴᴇʟ.</blockquote>", parse_mode=ParseMode.HTML)

    await send_request_page(client, message, channels, page=0)

async def send_request_page(client, message, channels, page, edit=False):
    total_pages = (len(channels) + PAGE_SIZE - 1) // PAGE_SIZE
    start_idx = page * PAGE_SIZE
    end_idx = start_idx + PAGE_SIZE
    buttons = []

    row = []
    for channel_id in channels[start_idx:end_idx]:
        try:
            base64_request = await encode(str(channel_id))
            await save_encoded_link2(channel_id, base64_request)
            button_link = f"https://t.me/{client.username}?start=req_{base64_request}"
            chat = await client.get_chat(channel_id)

            row.append(Button(chat.title, url=button_link, style=ButtonStyle.PRIMARY))

            if len(row) == 2:
                buttons.append(row)
                row = [] 
        except Exception as e:
            print(f"Error generating request link for channel {channel_id}: {e}")

    if row: 
        buttons.append(row)

    nav_buttons = []
    if page > 0:
        nav_buttons.append(Button("• Pʀᴇᴠɪᴏᴜs •", callback_data=f"reqpage_{page-1}", style=ButtonStyle.DANGER))
    if page < total_pages - 1:
        nav_buttons.append(Button("• Nᴇxᴛ •", callback_data=f"reqpage_{page+1}", style=ButtonStyle.SUCCESS))

    if nav_buttons:
        buttons.append(nav_buttons) 
        
    reply_markup = InlineKeyboardMarkup(buttons)
    text = "<blockquote><b>🔒 Sᴇʟᴇᴄᴛ ᴀ Cʜᴀɴɴᴇʟ (Rᴇǫᴜᴇsᴛ Lɪɴᴋs):</b></blockquote>"
    
    try:
        if edit:
            await message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        else:
            await message.reply(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    except MessageNotModified:
        pass

@Bot.on_callback_query(filters.regex(r"reqpage_(\d+)"))
async def paginate_requests(client, callback_query):
    page = int(callback_query.data.split("_")[1])
    channels = await get_channels()
    await send_request_page(client, callback_query.message, channels, page, edit=True)

# Links command - show all links as text
@Bot.on_message(filters.command('links') & filters.private & is_owner_or_admin)
async def show_links(client: Bot, message: Message):
    channels = await get_channels()
    if not channels:
        return await message.reply("<blockquote><b>⚠️ Nᴏ Cʜᴀɴɴᴇʟs Fᴏᴜɴᴅ</b>\nPʟᴇᴀsᴇ ᴜsᴇ /addch ᴛᴏ ᴀᴅᴅ ᴀ ᴄʜᴀɴɴᴇʟ.</blockquote>", parse_mode=ParseMode.HTML)

    await send_links_page(client, message, channels, page=0)

async def send_links_page(client, message, channels, page, edit=False):
    total_pages = (len(channels) + PAGE_SIZE - 1) // PAGE_SIZE
    start_idx = page * PAGE_SIZE
    end_idx = start_idx + PAGE_SIZE
    
    links_text = "<blockquote expandable><b>➤ Aʟʟ Cʜᴀɴɴᴇʟ Lɪɴᴋs:</b>\n\n"
    
    for i, channel_id in enumerate(channels[start_idx:end_idx], start=start_idx + 1):
        try:
            chat = await client.get_chat(channel_id)
            base64_invite = await save_encoded_link(channel_id)
            normal_link = f"https://t.me/{client.username}?start={base64_invite}"
            
            base64_request = await encode(str(channel_id))
            await save_encoded_link2(channel_id, base64_request)
            request_link = f"https://t.me/{client.username}?start=req_{base64_request}"
            
            links_text += f"<b>{i}. {chat.title}</b>\n"
            links_text += f"<b>➥ Nᴏʀᴍᴀʟ:</b> <code>{normal_link}</code>\n"
            links_text += f"<b>➤ Rᴇǫᴜᴇsᴛ:</b> <code>{request_link}</code>\n\n"
            
        except Exception as e:
            print(f"Error for channel {channel_id}: {e}")
            links_text += f"<b>{i}. Channel {channel_id}</b> (Error)\n\n"

    links_text += f"<b>📄 Pᴀɢᴇ {page + 1} ᴏғ {total_pages}</b></blockquote>"
    
    buttons = []
    nav_buttons = []
    if page > 0:
        nav_buttons.append(Button("• Pʀᴇᴠɪᴏᴜs •", callback_data=f"linkspage_{page-1}", style=ButtonStyle.DANGER))
    if page < total_pages - 1:
        nav_buttons.append(Button("• Nᴇxᴛ •", callback_data=f"linkspage_{page+1}", style=ButtonStyle.SUCCESS))

    if nav_buttons:
        buttons.append(nav_buttons)
    
    reply_markup = InlineKeyboardMarkup(buttons) if buttons else None
    
    try:
        if edit:
            await message.edit_text(links_text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        else:
            await message.reply(links_text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    except MessageNotModified:
        pass

@Bot.on_callback_query(filters.regex(r"linkspage_(\d+)"))
async def paginate_links(client, callback_query):
    page = int(callback_query.data.split("_")[1])
    channels = await get_channels()
    await send_links_page(client, callback_query.message, channels, page, edit=True)

# Bulk link generation command
@Bot.on_message(filters.command('bulklink') & filters.private & is_owner_or_admin)
async def bulk_link(client: Bot, message: Message):
    if len(message.command) < 2:
        return await message.reply("<blockquote><b>⚠️ ᴜsᴀɢᴇ:</b> <code>/bulklink &lt;id1&gt; &lt;id2&gt; ...</code></blockquote>", parse_mode=ParseMode.HTML)

    ids = message.command[1:]
    reply_text = "<blockquote expandable><b>➤ Bᴜʟᴋ Lɪɴᴋ Gᴇɴᴇʀᴀᴛɪᴏɴ:</b>\n\n"
    
    for idx, id_str in enumerate(ids, start=1):
        try:
            channel_id = int(id_str)
            chat = await client.get_chat(channel_id)
            
            base64_invite = await save_encoded_link(channel_id)
            normal_link = f"https://t.me/{client.username}?start={base64_invite}"
            
            base64_request = await encode(str(channel_id))
            await save_encoded_link2(channel_id, base64_request)
            request_link = f"https://t.me/{client.username}?start=req_{base64_request}"
            
            reply_text += f"<b>{idx}. {chat.title} ({channel_id})</b>\n"
            reply_text += f"<b>➥ Nᴏʀᴍᴀʟ:</b> <code>{normal_link}</code>\n"
            reply_text += f"<b>➤ Rᴇǫᴜᴇsᴛ:</b> <code>{request_link}</code>\n\n"
        except Exception as e:
            reply_text += f"<b>{idx}. Channel {id_str}</b> (Error: {e})\n\n"
            
    reply_text += "</blockquote>"
    await message.reply(reply_text, parse_mode=ParseMode.HTML)

@Bot.on_message(filters.command('genlink') & filters.private & is_owner_or_admin)
async def generate_link_command(client: Bot, message: Message):
    if len(message.command) < 2:
        return await message.reply("<blockquote><b>⚠️ ᴜsᴀɢᴇ:</b> <code>/genlink &lt;link&gt;</code></blockquote>", parse_mode=ParseMode.HTML)

    link = message.command[1]
    try:
        sent_msg = await client.send_message(DATABASE_CHANNEL, f"#LINK\n{link}")
        channel_id = sent_msg.id 
        
        base64_invite = await save_encoded_link(channel_id)
        
        base64_request = await encode(str(channel_id))
        await save_encoded_link2(channel_id, base64_request)
        
        from database.database import channels_collection
        await channels_collection.update_one(
            {"channel_id": channel_id},
            {"$set": {"original_link": link}},
            upsert=True
        )
        
        normal_link = f"https://t.me/{client.username}?start={base64_invite}"
        request_link = f"https://t.me/{client.username}?start=req_{base64_request}"
        
        reply_text = (
            f"<blockquote expandable><b>✅ Lɪɴᴋ Eɴᴄᴏᴅᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!</b>\n\n"
            f"<b>🔗 Nᴏʀᴍᴀʟ Lɪɴᴋ:</b>\n<code>{normal_link}</code>\n\n"
            f"<b>🔗 Rᴇǫᴜᴇsᴛ Lɪɴᴋ:</b>\n<code>{request_link}</code></blockquote>"
        )
        await message.reply(reply_text, parse_mode=ParseMode.HTML)
    except Exception as e:
        await message.reply(f"<blockquote><b>❌ Eʀʀᴏʀ sᴛᴏʀɪɴɢ ʟɪɴᴋ:</b>\n<code>{e}</code></blockquote>", parse_mode=ParseMode.HTML)

@Bot.on_message(filters.command('channels') & filters.private & is_owner_or_admin)
async def show_channel_ids(client: Bot, message: Message):
    channels = await get_channels()
    if not channels:
        return await message.reply("<blockquote><b>⚠️ Nᴏ Cʜᴀɴɴᴇʟs Fᴏᴜɴᴅ</b>\nPʟᴇᴀsᴇ ᴜsᴇ /addch ᴛᴏ ᴀᴅᴅ ᴀ ᴄʜᴀɴɴᴇʟ.</blockquote>", parse_mode=ParseMode.HTML)
        
    status_msg = await message.reply("<blockquote><i>🔄 Pʀᴏᴄᴇssɪɴɢ ʏᴏᴜʀ ʀᴇǫᴜᴇsᴛ...</i></blockquote>", parse_mode=ParseMode.HTML)
    await send_channel_ids_page(client, message, channels, page=0, status_msg=status_msg)

async def send_channel_ids_page(client, message, channels, page, status_msg=None, edit=False):
    PAGE_SIZE = 10
    total_pages = (len(channels) + PAGE_SIZE - 1) // PAGE_SIZE
    start_idx = page * PAGE_SIZE
    end_idx = start_idx + PAGE_SIZE
    
    text = "<blockquote expandable><b>➤ Cᴏɴɴᴇᴄᴛᴇᴅ Cʜᴀɴɴᴇʟs (ID & Name):</b>\n\n"
    
    for idx, channel_id in enumerate(channels[start_idx:end_idx], start=start_idx + 1):
        try:
            chat = await client.get_chat(channel_id)
            text += f"<b>{idx}. {chat.title}</b> <code>({channel_id})</code>\n"
        except Exception as e:
            text += f"<b>{idx}. Channel {channel_id}</b> (Error)\n"
            
    text += f"\n<b>📄 Pᴀɢᴇ {page + 1} ᴏғ {total_pages}</b></blockquote>"
    
    buttons = []
    nav_buttons = []
    
    if page > 0:
        nav_buttons.append(Button("• Pʀᴇᴠɪᴏᴜs •", callback_data=f"channelids_{page-1}", style=ButtonStyle.DANGER))
    if page < total_pages - 1:
        nav_buttons.append(Button("• Nᴇxᴛ •", callback_data=f"channelids_{page+1}", style=ButtonStyle.SUCCESS))
        
    if nav_buttons:
        buttons.append(nav_buttons)
        
    reply_markup = InlineKeyboardMarkup(buttons) if buttons else None
    
    try:
        if edit:
            await message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        else:
            await message.reply(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    except MessageNotModified:
        pass
        
    if status_msg:
        try:
            await status_msg.delete()
        except:
            pass

@Bot.on_callback_query(filters.regex(r"channelids_(\d+)"))
async def paginate_channel_ids(client, callback_query):
    page = int(callback_query.data.split("_")[1])
    channels = await get_channels()
    await send_channel_ids_page(client, callback_query.message, channels, page, edit=True)
            
