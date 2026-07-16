# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ 

import asyncio
import time
from datetime import datetime, timedelta
from pyrogram import Client, filters
from pyrogram.enums import ParseMode, ChatMemberStatus, ChatAction, ButtonStyle
from pyrogram.types import Message, InlineKeyboardMarkup, CallbackQuery, InputMediaPhoto
from pyrogram.types import InlineKeyboardButton as PyroButton
from pyrogram.errors import UserNotParticipant, FloodWait, MessageNotModified, RPCError, UserIsBlocked, InputUserDeactivated

from bot import Bot
from config import *
# START_MSG config se aa raha hai par link preview hooks ke liye custom handling text templates me jodi gayi hai.
from database.database import *
from helper_func import *

from plugins.fsub import check_fsub
from plugins.delete import get_del_settings 

# --- 🚀 TELEGRAPH IMAGES LINKS CONFIGURATION 🚀 ---
START_IMAGE = "https://graph.org/file/28288c796d406736560ea-060db89598c15374d7.jpg"
EXPIRE_IMAGE = "https://graph.org/file/1cf7a617fe6ee622247ae-5a7f52a1ea5d45a165.jpg"
FSUB_IMAGE = "https://graph.org/file/28288c796d406736560ea-060db89598c15374d7.jpg"

# --- 🔥 KURIGRAM COLORED BUTTONS (Works natively with Kurigram's Pyrogram hook) 🔥 ---
class Button(PyroButton):
    def __init__(self, text, callback_data=None, url=None, web_app=None,
                 login_url=None, user_id=None, switch_inline_query=None,
                 switch_inline_query_current_chat=None, callback_game=None,
                 requires_password=None, pay=None, copy_text=None,
                 icon_custom_emoji_id=None, style=None):
        if style is None:
            # Semantic coloring
            lower_text = text.lower()
            if any(x in lower_text for x in ["close", "cancel", "delete", "ban", "❌", "✖️", "back", "⬅️", "del", "remove", "➖", "🗑", "expire", "reload", "previous"]):
                style = ButtonStyle.DANGER
            elif any(x in lower_text for x in ["done", "download", "✅", "📥", "success", "add", "➕", "start", "join", "watch", "proceed", "next", "ᴛʀʏ ᴀɢᴀɪɴ"]):
                style = ButtonStyle.SUCCESS
            else:
                style = ButtonStyle.PRIMARY

        super().__init__(text, callback_data=callback_data, url=url, web_app=web_app,
                         login_url=login_url, user_id=user_id, switch_inline_query=switch_inline_query,
                         switch_inline_query_current_chat=switch_inline_query_current_chat,
                         callback_game=callback_game, requires_password=requires_password,
                         pay=pay, copy_text=copy_text, icon_custom_emoji_id=icon_custom_emoji_id,
                         style=style)


user_banned_until = {}
active_timers = {}
cancel_lock = asyncio.Lock()
is_canceled = False

async def revoke_invite_dynamic(client, channel_id, link, is_request, delay):
    await asyncio.sleep(delay)
    try:
        await client.revoke_chat_invite_link(channel_id, link)
    except:
        pass

async def expire_link_msg(client: Client, chat_id: int, msg_id: int, delay: int, payload: str):
    await asyncio.sleep(delay)
    try:
        # === 🔄 CHANGED: Expired text par EXPIRE_IMAGE link lagaya aur large preview top set kiya ===
        expired_text = (
            f"[🗑️]({EXPIRE_IMAGE})"
            "<blockquote><b>⚠️ Lɪɴᴋ Exᴘɪʀᴇᴅ 🗑</b>\n\n"
            "Tʜᴇ ᴘʀᴇᴠɪᴏᴜs ʟɪɴᴋ ʜᴀs ᴛɪᴍᴇᴅ ᴏᴜᴛ. Cʟɪᴄᴋ [♻️ Rᴇʟᴏᴀᴅ Lɪɴᴋ] ᴛᴏ ɢᴇɴᴇʀᴀᴛᴇ ᴀ ғʀᴇsʜ ᴀᴄᴄᴇss ʟɪɴᴋ.</blockquote>"
        )
        expired_buttons = InlineKeyboardMarkup([
            [
                Button("♻️ Rᴇʟᴏᴀᴅ Lɪɴᴋ", callback_data=f"refresh_{payload}", style=ButtonStyle.SUCCESS),
                Button("Cʟᴏsᴇ ✖️", callback_data="close", style=ButtonStyle.DANGER)
            ]
        ])
        
        await client.edit_message_text(
            chat_id=chat_id,
            message_id=msg_id,
            text=expired_text,
            reply_markup=expired_buttons,
            parse_mode=ParseMode.HTML,
            link_preview_options={
                "is_disabled": False,
                "prefer_large_media": True,
                "show_above_text": True
            }
        )
    except Exception as e:
        print(f"Error in expire_link_msg: {e}")

async def process_link_generation(client, channel_id, payload, is_request):
    try:
        chat = await client.get_chat(channel_id)
        cname = chat.title
        subs = chat.members_count
    except:
        cname = "Unknown Channel"
        subs = "---"

    settings = await get_del_settings()
    exp_mode = settings['expiry_mode']
    exp_time = settings['expiry_time']

    old_link_info = await get_current_invite_link(channel_id)
    
    if not exp_mode and old_link_info:
         return cname, subs, old_link_info["invite_link"], exp_mode, exp_time

    if old_link_info:
        try:
            await client.revoke_chat_invite_link(channel_id, old_link_info["invite_link"])
        except Exception:
            pass

    invite = await client.create_chat_invite_link(
        chat_id=channel_id,
        expire_date=datetime.now() + timedelta(minutes=exp_time) if exp_mode else None,
        creates_join_request=is_request
    )

    await save_invite_link(channel_id, invite.invite_link, is_request)
    return cname, subs, invite.invite_link, exp_mode, exp_time

@Bot.on_message(filters.command('start') & filters.private)
async def start_command(client: Bot, message: Message):
    if not await check_fsub(client, message):
        return
        
    user_id = message.from_user.id
    if user_id in user_banned_until:
        if datetime.now() < user_banned_until[user_id]:
            return await message.reply_text("<blockquote><b>❌ Sᴘᴀᴍ Pʀᴏᴛᴇᴄᴛɪᴏɴ Aᴄᴛɪᴠᴇ</b>\nYᴏᴜ ᴀʀᴇ ᴛᴇᴍᴘᴏʀᴀʀɪʟʏ ʙᴀɴɴᴇᴅ. Tʀʏ ᴀɢᴀɪɴ ʟᴀᴛᴇʀ.</blockquote>", parse_mode=ParseMode.HTML)
            
    await add_user(user_id)
    text = message.text

    if len(text) > 7:
        try:
            payload = text.split(" ", 1)[1]
            is_request = payload.startswith("req_")
            
            base64_string = payload[4:] if is_request else payload
            channel_id = await get_channel_by_encoded_link2(base64_string) if is_request else await get_channel_by_encoded_link(base64_string)
            
            if not channel_id:
                return await message.reply_text("<blockquote><b>❌ Iɴᴠᴀʟɪᴅ Rᴇǫᴜᴇsᴛ</b>\nTʜᴇ ʟɪɴᴋ ʏᴏᴜ ᴄʟɪᴄᴋᴇᴅ ɪs ɪɴᴠᴀʟɪᴅ ᴏʀ ᴇxᴘɪʀᴇᴅ.</blockquote>", parse_mode=ParseMode.HTML)

            from database.database import get_original_link
            original_link = await get_original_link(channel_id)
            if original_link:
                return await message.reply_text(
                    "<blockquote><b>✅ Sᴜᴄᴄᴇssғᴜ Luk!</b>\nHᴇʀᴇ ɪs ʏᴏᴜʀ ᴀᴄᴄᴇss ʟɪɴᴋ.</blockquote>", 
                    reply_markup=InlineKeyboardMarkup([[Button("• Pʀᴏᴄᴇᴇᴅ ᴛᴏ Lɪɴᴋ •", url=original_link, style=ButtonStyle.SUCCESS)]]), 
                    parse_mode=ParseMode.HTML
                )

            wait_msg = await message.reply_text("<b><blockquote>🔄 Pʀᴏᴄᴇssɪɴɢ ʏᴏᴜʀ ʀᴇǫᴜᴇsᴛ...</blockquote></b>", parse_mode=ParseMode.HTML)
            
            cname, subs, invite_link, exp_mode, exp_time = await process_link_generation(client, channel_id, payload, is_request)
            
            exp_text = f"\n<blockquote>⏳ <b>Nᴏᴛᴇ:</b> Tʜɪs ʟɪɴᴋ ᴇxᴘɪʀᴇs ɪɴ {exp_time} ᴍɪɴ. Cʟɪᴄᴋ 'Rᴇʟᴏᴀᴅ' ɪғ ɪᴛ ᴛɪᴍᴇs ᴏᴜᴛ.</blockquote>" if exp_mode else ""
            
            # === 🍿 CHANGED: Generated link page par reply_text convert karke START_IMAGE preview lagaya ===
            caption = f"[🍿]({START_IMAGE})<b>◍ Hᴇʀᴇ ɪs ʏᴏᴜʀ ʟɪɴᴋ ғᴏʀ:</b> <code>{cname}</code>\n<b>◍ Cᴜʀʀᴇɴᴛ Sᴜʙs:</b> {subs}\n{exp_text}"
            
            button_text = "• Rᴇǫᴜᴇsᴛ Jᴏɪɴ •" if is_request else "• Jᴏɪɴ Cʜᴀɴɴᴇʟ •"
            
            btn_row = [Button(button_text, url=invite_link, style=ButtonStyle.SUCCESS)]
            if exp_mode:
                btn_row.append(Button("♻️ Rᴇʟᴏᴀᴅ", callback_data=f"refresh_{payload}", style=ButtonStyle.PRIMARY))

            buttons = InlineKeyboardMarkup([btn_row])

            await asyncio.sleep(0.5)
            await wait_msg.delete()
            
            main_msg = await message.reply_text(
                text=caption,
                reply_markup=buttons,
                parse_mode=ParseMode.HTML,
                link_preview_options={
                    "is_disabled": False,
                    "prefer_large_media": True,
                    "show_above_text": True
                }
            )

            if exp_mode:
                task = asyncio.create_task(expire_link_msg(client, message.chat.id, main_msg.id, exp_time * 60, payload))
                active_timers[main_msg.id] = task
                asyncio.create_task(revoke_invite_dynamic(client, channel_id, invite_link, is_request, exp_time * 60))

        except Exception as e:
            is_user_admin = False
            try:
                is_user_admin = message.from_user.id == OWNER_ID or await is_admin(message.from_user.id)
            except: pass
            if is_user_admin:
                await message.reply_text(f"<blockquote><b>⚠️ ADMIN DEBUG ERROR:</b>\n<code>{e}</code></blockquote>", parse_mode=ParseMode.HTML)
            else:
                await message.reply_text("<blockquote><b>❌ Eʀʀᴏʀ</b>\nIɴᴠᴀʟɪᴅ ᴏʀ ᴇxᴘɪʀᴇᴅ ɪɴᴠɪᴛᴇ ʟɪɴᴋ.</blockquote>", parse_mode=ParseMode.HTML)
    else:
        inline_buttons = InlineKeyboardMarkup([
            [Button("• Aʙᴏᴜᴛ •", callback_data="about", style=ButtonStyle.PRIMARY), 
             Button("• Cʜᴀɴɴᴇʟs •", callback_data="channels", style=ButtonStyle.PRIMARY)], 
            [Button("• Cʟᴏsᴇ •", callback_data="close", style=ButtonStyle.DANGER)]
        ])
        
        # === ⚡ CHANGED: Normal Start Command par reply_text me START_IMAGE inject kiya banner ke saath ===
        start_payload_text = f"[⚡]({START_IMAGE}){START_MSG}"
        await message.reply_text(
            text=start_payload_text,
            reply_markup=inline_buttons,
            parse_mode=ParseMode.HTML,
            link_preview_options={
                "is_disabled": False,
                "prefer_large_media": True,
                "show_above_text": True
            }
        )

@Bot.on_callback_query(filters.regex(r"^refresh_"))
async def refresh_link_callback(client: Bot, query: CallbackQuery):
    payload = query.data.split("refresh_")[1]
    is_request = payload.startswith("req_")
    base64_string = payload[4:] if is_request else payload
    
    channel_id = await get_channel_by_encoded_link2(base64_string) if is_request else await get_channel_by_encoded_link(base64_string)
    
    if not channel_id:
        return await query.answer("Invalid or missing Link Data!", show_alert=True)
        
    cname, subs, invite_link, exp_mode, exp_time = await process_link_generation(client, channel_id, payload, is_request)

    exp_text = f"\n<blockquote>⏳ <b>Nᴏᴛᴇ:</b> Tʜɪs ʟɪɴᴋ ᴇxᴘɪʀᴇs ɪɴ {exp_time} ᴍɪɴ. Cʟɪᴄᴋ 'Rᴇʟᴏᴀᴅ' ɪғ ɪᴛ ᴛɪᴍᴇs ᴏᴜᴛ.</blockquote>" if exp_mode else ""
    
    # === 🔄 CHANGED: Reload text template par START_IMAGE fresh layout bind kiya ===
    caption = f"[🍿]({START_IMAGE})<b>◍ Hᴇʀᴇ ɪs ʏᴏᴜʀ ʟɪɴᴋ ғᴏʀ:</b> <code>{cname}</code>\n<b>◍ Cᴜʀʀᴇɴᴛ Sᴜʙs:</b> {subs}\n{exp_text}"
    
    button_text = "• Rᴇǫᴜᴇsᴛ Jᴏɪɴ •" if is_request else "• Jᴏɪɴ Cʜᴀɴɴᴇʟ •"
    btn_row = [Button(button_text, url=invite_link, style=ButtonStyle.SUCCESS)]
    if exp_mode:
        btn_row.append(Button("♻️ Rᴇʟᴏᴀᴅ", callback_data=f"refresh_{payload}", style=ButtonStyle.PRIMARY))
        
    buttons = InlineKeyboardMarkup([btn_row])

    if query.message.id in active_timers:
        active_timers[query.message.id].cancel()
        
    try:
        await query.message.edit_text(
            text=caption,
            reply_markup=buttons,
            parse_mode=ParseMode.HTML,
            link_preview_options={
                "is_disabled": False,
                "prefer_large_media": True,
                "show_above_text": True
            }
        )
    except MessageNotModified:
        pass
        
    await query.answer("✅ Lɪɴᴋ Rᴇʟᴏᴀᴅᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!", show_alert=True)

    if exp_mode:
        task = asyncio.create_task(expire_link_msg(client, query.message.chat.id, query.message.id, exp_time * 60, payload))
        active_timers[query.message.id] = task
        asyncio.create_task(revoke_invite_dynamic(client, channel_id, invite_link, is_request, exp_time * 60))

@Bot.on_message(filters.command('status') & filters.private & is_owner_or_admin)
async def info(client: Bot, message: Message):   
    reply_markup = InlineKeyboardMarkup([[Button("• Cʟᴏsᴇ •", callback_data="close", style=ButtonStyle.DANGER)]])
    start_time = time.time()
    temp_msg = await message.reply("<blockquote><b><i>🔄 Pʀᴏᴄᴇssɪɴɢ Sᴛᴀᴛᴜs...</i></b></blockquote>", quote=True, parse_mode=ParseMode.HTML)
    end_time = time.time()
    ping_time = (end_time - start_time) * 1000
    users = await full_userbase()
    now = datetime.now()
    delta = now - client.uptime
    bottime = get_readable_time(delta.seconds)
    
    status_cap = f"<blockquote><b>🤖 Bᴏᴛ Sᴛᴀᴛᴜs ʀᴇᴘᴏʀᴛ</b>\n\n👥 <b>Tᴏᴛᴀʟ Usᴇʀs:</b> {len(users)}\n⏱ <b>Uᴘᴛɪᴍᴇ:</b> {bottime}\n⚡ <b>Pɪɴɢ:</b> {ping_time:.2f} ms</blockquote>"
    await temp_msg.edit(status_cap, reply_markup=reply_markup, parse_mode=ParseMode.HTML)

@Bot.on_message(filters.command('broadcast') & filters.private & is_owner_or_admin)
async def send_text(client: Bot, message: Message):
    global is_canceled
    async with cancel_lock: is_canceled = False
    mode = False
    broad_mode = ''
    store = message.text.split()[1:]
    
    if store and len(store) == 1 and store[0] == 'silent':
        mode = True
        broad_mode = 'Silent '

    if message.reply_to_message:
        query = await full_userbase()
        broadcast_msg = message.reply_to_message
        total = len(query)
        successful = blocked = deleted = unsuccessful = 0

        pls_wait = await message.reply("<blockquote><i>🔄 Bʀᴏᴀᴅᴄᴀsᴛɪɴɢ ᴍᴇssᴀɢᴇ... Pʟᴇᴀsᴇ ᴡᴀɪᴛ.</i></blockquote>", parse_mode=ParseMode.HTML)
        bar_length = 20
        final_progress_bar = "●" * bar_length
        complete_msg = f"🤖 {broad_mode}Bʀᴏᴀᴅᴄᴀsᴛ Cᴏᴍᴘʟᴇᴛᴇᴅ ✅"
        progress_bar = ''
        last_update_percentage = percent_complete = 0
        update_interval = 0.05

        for i, chat_id in enumerate(query, start=1):
            async with cancel_lock:
                if is_canceled:
                    final_progress_bar = progress_bar
                    complete_msg = f"🤖 {broad_mode}Bʀᴏᴀᴅᴄᴀsᴛ Cᴀɴᴄᴇʟᴇᴅ ❌"
                    break
            try:
                await broadcast_msg.copy(chat_id, disable_notification=mode)
                successful += 1
            except FloodWait as e:
                await asyncio.sleep(e.value)
                await broadcast_msg.copy(chat_id, disable_notification=mode)
                successful += 1
            except UserIsBlocked:
                await del_user(chat_id); blocked += 1
            except InputUserDeactivated:
                await del_user(chat_id); deleted += 1
            except:
                unsuccessful += 1

            percent_complete = i / total
            if percent_complete - last_update_percentage >= update_interval or last_update_percentage == 0:
                num_blocks = int(percent_complete * bar_length)
                progress_bar = "●" * num_blocks + "○" * (bar_length - num_blocks)
                status_update = f"""<blockquote><b>🤖 {broad_mode}Bʀᴏᴀᴅᴄᴀsᴛ ɪɴ Pʀᴏɢʀᴇss...</b>\n\n<b>Pʀᴏɢʀᴇss:</b> [{progress_bar}] {percent_complete:.0%}\n\n<b>Tᴏᴛᴀʟ Usᴇʀs:</b> {total}\n✅ <b>Sᴜᴄᴄᴇssғᴜʟ:</b> {successful}\n🚫 <b>Bʟᴏᴄᴋᴇᴅ Usᴇʀs:</b> {blocked}\n🗑 <b>Dᴇʟᴇᴛᴇᴅ Aᴄᴄᴏᴜɴᴛs:</b> {deleted}\n❌ <b>Uɴsᴜᴄᴄᴇssғᴜʟ:</b> {unsuccessful}</blockquote>\n\n<i>Tᴏ sᴛᴏᴘ ᴛʜᴇ ʙʀᴏᴀᴅᴄᴀsᴛ, ᴜsᴇ: /cancel</i>"""
                try:
                    await pls_wait.edit(status_update, parse_mode=ParseMode.HTML)
                except MessageNotModified:
                    pass
                last_update_percentage = percent_complete

        final_status = f"""<blockquote><b>{complete_msg}</b>\n\n<b>Pʀᴏɢʀᴇss:</b> [{final_progress_bar}] {percent_complete:.0%}\n\n<b>Tᴏᴛᴀʟ Usᴇʀs:</b> {total}\n✅ <b>Sᴜᴄᴄᴇssғᴜʟ:</b> {successful}\n🚫 <b>Bʟᴏᴄᴋᴇᴅ Usᴇʀs:</b> {blocked}\n🗑 <b>Dᴇʟᴇᴛᴇᴅ Aᴄᴄᴏᴜɴᴛs:</b> {deleted}\n❌ <b>Uɴsᴜᴄᴄᴇssғᴜʟ:</b> {unsuccessful}</blockquote>"""
        try:
            return await pls_wait.edit(final_status, parse_mode=ParseMode.HTML)
        except MessageNotModified:
            pass
    else:
        msg = await message.reply(f"<blockquote><code>Use this command as a reply to any Telegram message without any spaces.</code></blockquote>", parse_mode=ParseMode.HTML)
        await asyncio.sleep(8)
        await msg.delete()

# --- FIXED CALLBACK HANDLER ---
@Bot.on_callback_query()
async def cb_handler(client: Bot, query: CallbackQuery):
    data = query.data  
    chat_id = query.message.chat.id
    
    if data == "close":
        await query.message.delete()
        try: await query.message.reply_to_message.delete()
        except: pass
        
    elif data == "check_sub":
        user_id = query.from_user.id
        fsub_channels = await get_fsub_channels()
        if not fsub_channels: 
            return await query.message.edit_text("<blockquote>No FSub channels configured!</blockquote>", parse_mode=ParseMode.HTML)
        
        is_subscribed, subscription_message, subscription_buttons = await check_subscription_status(client, user_id, fsub_channels)
        if is_subscribed:
            try:
                await query.message.edit_text("<blockquote><b>✅ Yᴏᴜ ᴀʀᴇ ᴠᴇʀɪғɪᴇᴅ.</b>\nUsᴇ /start ᴛᴏ ᴘʀᴏᴄᴇᴇᴅ.</blockquote>", parse_mode=ParseMode.HTML)
            except MessageNotModified:
                pass
        else:
            try:
                # === 🛡️ CHANGED: FSub error subscription message text logic par FSUB_IMAGE inject kiya banner flow ke liye ===
                fsub_payload_text = f"[🛡️]({FSUB_IMAGE}){subscription_message}"
                await query.message.edit_text(
                    text=fsub_payload_text,
                    reply_markup=subscription_buttons,
                    parse_mode=ParseMode.HTML,
                    link_preview_options={
                        "is_disabled": False,
                        "prefer_large_media": True,
                        "show_above_text": True
                    }
                )
            except MessageNotModified:
                pass
                
    elif data == "about":
        try:
            await query.edit_message_media(
                InputMediaPhoto("https://envs.sh/Wdj.jpg", ABOUT_TXT), 
                reply_markup=InlineKeyboardMarkup([
                    [Button('• Bᴀᴄᴋ •', callback_data='start', style=ButtonStyle.PRIMARY), 
                     Button('• Cʟᴏsᴇ •', callback_data='close', style=ButtonStyle.DANGER)]
                ])
            )
        except MessageNotModified:
            pass
            
    elif data == "channels":
        try:
            await query.edit_message_media(
                InputMediaPhoto("https://envs.sh/Wdj.jpg", CHANNELS_TXT), 
                reply_markup=InlineKeyboardMarkup([
                    [Button('• Bᴀᴄᴋ •', callback_data='start', style=ButtonStyle.PRIMARY), 
                     Button('• Hᴏᴍᴇ •', callback_data='start', style=ButtonStyle.PRIMARY)]
                ])
            )
        except MessageNotModified:
            pass
            
    elif data in ["start", "home"]:
        inline_buttons = InlineKeyboardMarkup([
            [Button("• Aʙᴏᴜᴛ •", callback_data="about", style=ButtonStyle.PRIMARY), 
             Button("• Cʜᴀɴɴᴇʟs •", callback_data="channels", style=ButtonStyle.PRIMARY)], 
            [Button("• Cʟᴏsᴇ •", callback_data="close", style=ButtonStyle.DANGER)]
        ])
        try: 
            # Fallback edit structure setup
            await query.edit_message_media(InputMediaPhoto(START_IMAGE, START_MSG), reply_markup=inline_buttons)
        except MessageNotModified:
            pass
        except Exception as e: 
            try:
                # === ⚡ CHANGED: Home path text query rendering me START_IMAGE bind kiya link settings ke sath ===
                home_payload_text = f"[⚡]({START_IMAGE}){START_MSG}"
                await query.edit_message_text(
                    text=home_payload_text, 
                    reply_markup=inline_buttons, 
                    parse_mode=ParseMode.HTML,
                    link_preview_options={
                        "is_disabled": False,
                        "prefer_large_media": True,
                        "show_above_text": True
                    }
                )
            except MessageNotModified:
                pass
                
    try:
        await query.answer()
    except:
        pass
