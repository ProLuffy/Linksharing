# +++ Modified By Yato [telegram username: @i_killed_my_clan & @ProYato] +++ 

import asyncio
import time
import random
from datetime import datetime, timedelta
from pyrogram import Client, filters
from pyrogram.enums import ParseMode, ChatMemberStatus, ChatAction, ButtonStyle
from pyrogram.types import Message, InlineKeyboardMarkup, CallbackQuery, InputMediaPhoto
from pyrogram.types import InlineKeyboardButton as PyroButton
from pyrogram.types import LinkPreviewOptions
from pyrogram.errors import UserNotParticipant, FloodWait, MessageNotModified, RPCError, UserIsBlocked, InputUserDeactivated

from bot import Bot
from config import *
from database.database import *
from helper_func import *

from plugins.fsub import check_fsub
from plugins.delete import get_del_settings 

# --- 🔥 PICS LIST FIXED GLOBALLY 🔥 ---
PICS = [
    "https://graph.org/file/54e619f0a8b30b811b40a-d24015d420a73d58b7.jpg",
    "https://graph.org/file/28288c796d406736560ea-060db89598c15374d7.jpg",
    "https://graph.org/file/1cf7a617fe6ee622247ae-5a7f52a1ea5d45a165.jpg",
    "https://graph.org/file/eaa1808d8439470720831-2a8b30ccafd53be7b7.jpg",
    "https://graph.org/file/4c757a8123bd082fb9471-753363892892a757fc.jpg",
    "https://graph.org/file/4998a91025db3cb1aa886-ee59385d3ee0f7b81d.jpg",
    "https://graph.org/file/64207cddbbc7f852eacf4-ca49a22b76fc14509b.jpg",
    "https://graph.org/file/d44808fd4690a9cb719a9-79ea0096d4eab73c6f.jpg",
    "https://graph.org/file/3e66b1c270d7464fe589d-d11691b5f19d464173.jpg",
    "https://graph.org/file/700561d25a6cea6db5610-85028eec834fb0397a.jpg",
    "https://graph.org/file/136dcbc76d45bb6e4ac53-653df85ee41431ab1b.jpg",
    "https://graph.org/file/8663149d295dd7ef3e668-7f15b191088665105e.jpg",
    "https://graph.org/file/352e1f5c19de8369fbd97-711bdaf146fbd4cb01.jpg",
    "https://graph.org/file/3901cb0babfd3cb3fdd32-7f2d672a8dd5a7c5ee.jpg",
    "https://graph.org/file/79c50eb44d1a76eb47704-1cce2ed60b6a0152df.jpg"
]

# --- 🔥 KURIGRAM COLORED BUTTONS 🔥 ---
class Button(PyroButton):
    def __init__(self, text, callback_data=None, url=None, web_app=None,
                 login_url=None, user_id=None, switch_inline_query=None,
                 switch_inline_query_current_chat=None, callback_game=None,
                 requires_password=None, pay=None, copy_text=None,
                 icon_custom_emoji_id=None, style=None):
        if style is None:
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
        # === 🔄 FIXED: Random choice array link implementation on expire triggers ===
        expired_text = (
            f"<a href='{random.choice(PICS)}'>&#8203;</a>"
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
            link_preview_options=LinkPreviewOptions(
                is_disabled=False,
                prefer_large_media=True,
                show_above_text=True
            )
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
    # ADDED: Anti-Crash Block handler for check_fsub
    try:
        if not await check_fsub(client, message):
            return
    except UserIsBlocked:
        return
        
    user_id = message.from_user.id
    if user_id in user_banned_until:
        if datetime.now() < user_banned_until[user_id]:
            try:
                return await message.reply_text("<blockquote><b>❌ Sᴘᴀᴍ Pʀᴏᴛᴇᴄᴛɪᴏɴ Aᴄᴛɪᴠᴇ</b>\nYᴏᴜ ᴀʀᴇ ᴛᴇᴍᴘᴏʀᴀʀɪʟʏ ʙᴀɴɴᴇᴅ. Tʀʏ ᴀɢᴀɪɴ ʟᴀᴛᴇʀ.</blockquote>", parse_mode=ParseMode.HTML)
            except UserIsBlocked:
                return
            
    await add_user(user_id)
    text = message.text

    if len(text) > 7:
        try:
            payload = text.split(" ", 1)[1]
            is_request = payload.startswith("req_")
            
            base64_string = payload[4:] if is_request else payload
            channel_id = await get_channel_by_encoded_link2(base64_string) if is_request else await get_channel_by_encoded_link(base64_string)
            
            if not channel_id:
                return await message.reply_text("<blockquote><b>❌ Iɴᴠᴀʟɪᴅ Rᴇǫᴜᴇsᴛ</b>\nTʜᴇ ʟɪɴᴋ ʏᴏᴜ ᴄʟɪᴄᴋᴇᴅ ɪs ɪɴᴠɪʟɪᴅ ᴏʀ ᴇxᴘɪʀᴇᴅ.</blockquote>", parse_mode=ParseMode.HTML)

            from database.database import get_original_link
            original_link = await get_original_link(channel_id)
            if original_link:
                return await message.reply_text(
                    "<blockquote><b>✅ Sᴜᴄᴄᴇssғᴜʟ!</b>\nHᴇʀᴇ ɪs ʏᴏᴜʀ ᴀᴄᴄᴇss ʟɪɴᴋ.</blockquote>", 
                    reply_markup=InlineKeyboardMarkup([[Button("• Pʀᴏᴄᴇᴇᴅ ᴛᴏ Lɪɴᴋ •", url=original_link, style=ButtonStyle.SUCCESS)]]), 
                    parse_mode=ParseMode.HTML
                )

            wait_msg = await message.reply_text("<b><blockquote>🔄 Pʀᴏᴄᴇssɪɴɢ ʏᴏᴜʀ ʀᴇǫᴜᴇsᴛ...</blockquote></b>", parse_mode=ParseMode.HTML)
            
            cname, subs, invite_link, exp_mode, exp_time = await process_link_generation(client, channel_id, payload, is_request)
            exp_text = f"\n<blockquote>⏳ <b>Nᴏᴛᴇ:</b> Tʜɪs ʟɪɴᴋ ᴇxᴘɪʀᴇs ɪɴ {exp_time} ᴍɪɴ. Cʟɪᴄᴋ 'Rᴇʟᴏᴀᴅ' ɪғ ɪᴛ ᴛɪᴍᴇs ᴏᴜᴛ.</blockquote>" if exp_mode else ""
            
            # === 🍿 FIXED: Target choice parameter maps to dynamic image setup ===
            caption = f"<a href='{random.choice(PICS)}'>&#8203;</a><b>◍ Hᴇʀᴇ ɪs ʏᴏᴜʀ ʟɪɴᴋ ғᴏʀ:</b> <code>{cname}</code>\n<b>◍ Cᴜʀʀᴇɴᴛ Sᴜʙs:</b> {subs}\n{exp_text}"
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
                link_preview_options=LinkPreviewOptions(
                    is_disabled=False,
                    prefer_large_media=True,
                    show_above_text=True
                )
            )

            if exp_mode:
                task = asyncio.create_task(expire_link_msg(client, message.chat.id, main_msg.id, exp_time * 60, payload))
                active_timers[main_msg.id] = task
                asyncio.create_task(revoke_invite_dynamic(client, channel_id, invite_link, is_request, exp_time * 60))

        except UserIsBlocked:
            return
        except Exception as e:
            is_user_admin = False
            try: is_user_admin = message.from_user.id == OWNER_ID or await is_admin(message.from_user.id)
            except: pass
            
            try:
                if is_user_admin:
                    await message.reply_text(f"<blockquote><b>⚠️ ADMIN DEBUG ERROR:</b>\n<code>{e}</code></blockquote>", parse_mode=ParseMode.HTML)
                else:
                    await message.reply_text("<blockquote><b>❌ Eʀʀᴏʀ</b>\nIɴᴠᴀʟɪᴅ ᴏʀ ᴇxᴘɪʀᴇᴅ ɪɴᴠɪᴛᴇ ʟɪɴᴋ.</blockquote>", parse_mode=ParseMode.HTML)
            except UserIsBlocked:
                pass
    else:
        inline_buttons = InlineKeyboardMarkup([
            [Button("• Aʙᴏᴜᴛ •", callback_data="about", style=ButtonStyle.PRIMARY), 
             Button("• Cʜᴀɴɴᴇʟs •", callback_data="channels", style=ButtonStyle.PRIMARY)], 
            [Button("• Cʟᴏsᴇ •", callback_data="close", style=ButtonStyle.DANGER)]
        ])
        
        # === ⚡ FIXED: Base entry command text routing with automated banner layout ===
        start_payload_text = f"<a href='{random.choice(PICS)}'>&#8203;</a>{START_MSG}"
        try:
            await message.reply_text(
                text=start_payload_text,
                reply_markup=inline_buttons,
                parse_mode=ParseMode.HTML,
                link_preview_options=LinkPreviewOptions(
                    is_disabled=False,
                    prefer_large_media=True,
                    show_above_text=True
                )
            )
        except UserIsBlocked:
            pass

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
    caption = f"<a href='{random.choice(PICS)}'>&#8203;</a><b>◍ Hᴇʀᴇ ɪs ʏᴏᴜʀ ʟɪɴᴋ ғᴏʀ:</b> <code>{cname}</code>\n<b>◍ Cᴜʀʀᴇɴᴛ Sᴜʙs:</b> {subs}\n{exp_text}"
    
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
            link_preview_options=LinkPreviewOptions(
                is_disabled=False,
                prefer_large_media=True,
                show_above_text=True
            )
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
    temp_msg = await message.reply("<blockquote><b><i>🔄 Pʀᴏᴄᴇssɪɴɢ Sᴛᴀᴛᴜs...</i></b></blockquote>", parse_mode=ParseMode.HTML)
    end_time = time.time()
    ping_time = (end_time - start_time) * 1000
    users = await full_userbase()
    delta = datetime.now() - client.uptime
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
        pls_wait = await message.reply("<blockquote><i>🔄 Bʀᴏᴀᴅᴄᴀsᴛɪɴɢ... Pʟᴇᴀsᴇ ᴡᴀɪᴛ.</i></blockquote>", parse_mode=ParseMode.HTML)
        bar_length = 20
        final_progress_bar = "●" * bar_length
        complete_msg = f"🤖 {broad_mode}Bʀᴏᴀᴅᴄᴀsᴛ Cᴏᴍᴘʟᴇᴛᴇᴅ ✅"
        progress_bar = ''
        last_update_percentage = percent_complete = 0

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
            except UserIsBlocked: await del_user(chat_id); blocked += 1
            except InputUserDeactivated: await del_user(chat_id); deleted += 1
            except: unsuccessful += 1

            percent_complete = i / total
            if percent_complete - last_update_percentage >= 0.05 or last_update_percentage == 0:
                num_blocks = int(percent_complete * bar_length)
                progress_bar = "●" * num_blocks + "○" * (bar_length - num_blocks)
                status_update = f"<blockquote><b>🤖 {broad_mode}Bʀᴏᴀᴅᴄᴀsᴛ...</b>\n\n<b>Pʀᴏɢʀᴇss:</b> [{progress_bar}] {percent_complete:.0%}\n\n✅ <b>Sᴜᴄᴄᴇss:</b> {successful}\n❌ <b>Fᴀɪʟ:</b> {unsuccessful}</blockquote>"
                try: await pls_wait.edit(status_update, parse_mode=ParseMode.HTML)
                except MessageNotModified: pass
                last_update_percentage = percent_complete

        final_status = f"<blockquote><b>{complete_msg}</b>\n\n<b>Pʀᴏɢʀᴇss:</b> [{final_progress_bar}] {percent_complete:.0%}\n\n✅ <b>Sᴜᴄᴄᴇss:</b> {successful}</blockquote>"
        try: await pls_wait.edit(final_status, parse_mode=ParseMode.HTML)
        except MessageNotModified: pass
    else:
        msg = await message.reply("<blockquote>Reply to a message to broadcast.</blockquote>", parse_mode=ParseMode.HTML)
        await asyncio.sleep(5)
        await msg.delete()

# --- 🔥 FIXED CALLBACK RENDERING PROCESS 🔥 ---
@Bot.on_callback_query()
async def cb_handler(client: Bot, query: CallbackQuery):
    data = query.data  
    if data == "close":
        await query.message.delete()
        try: await query.message.reply_to_message.delete()
        except: pass
        
    elif data == "check_sub":
        user_id = query.from_user.id
        fsub_channels = await get_fsub_channels()
        if not fsub_channels: return
        is_subscribed, subscription_message, subscription_buttons = await check_subscription_status(client, user_id, fsub_channels)
        if is_subscribed:
            try: await query.message.edit_text("<blockquote><b>✅ Yᴏᴜ ᴀʀᴇ ᴠᴇʀɪғɪᴇᴅ.</b>\nUsᴇ /start ᴛᴏ ᴘʀᴏᴄᴇᴇᴅ.</blockquote>", parse_mode=ParseMode.HTML)
            except MessageNotModified: pass
        else:
            try:
                # === 🛡️ FIXED: FSub check failure displays random banner layout ===
                fsub_payload_text = f"<a href='{random.choice(PICS)}'>&#8203;</a>{subscription_message}"
                await query.message.edit_text(
                    text=fsub_payload_text, reply_markup=subscription_buttons, parse_mode=ParseMode.HTML,
                    link_preview_options=LinkPreviewOptions(is_disabled=False, prefer_large_media=True, show_above_text=True)
                )
            except MessageNotModified: pass
                
    elif data == "about":
        # === ℹ️ FIXED: edit_message_media completely replaced to preserve text layout engine ===
        try:
            about_payload_text = f"<a href='{random.choice(PICS)}'>&#8203;</a>{ABOUT_TXT}"
            await query.message.edit_text(
                text=about_payload_text,
                reply_markup=InlineKeyboardMarkup([[Button('• Bᴀᴄᴋ •', callback_data='start'), Button('• Cʟᴏsᴇ •', callback_data='close')]]),
                parse_mode=ParseMode.HTML,
                link_preview_options=LinkPreviewOptions(is_disabled=False, prefer_large_media=True, show_above_text=True)
            )
        except MessageNotModified: pass
            
    elif data == "channels":
        # === 📢 FIXED: Custom structural array maps cleanly for channels view too ===
        try:
            channels_payload_text = f"<a href='{random.choice(PICS)}'>&#8203;</a>{CHANNELS_TXT}"
            await query.message.edit_text(
                text=channels_payload_text,
                reply_markup=InlineKeyboardMarkup([[Button('• Bᴀᴄᴋ •', callback_data='start'), Button('• Hᴏᴍᴇ •', callback_data='start')]]),
                parse_mode=ParseMode.HTML,
                link_preview_options=LinkPreviewOptions(is_disabled=False, prefer_large_media=True, show_above_text=True)
            )
        except MessageNotModified: pass
            
    elif data in ["start", "home"]:
        inline_buttons = InlineKeyboardMarkup([[Button("• Aʙᴏᴜᴛ •", callback_data="about"), Button("• Cʜᴀɴɴᴇʟs •", callback_data="channels")], [Button("• Cʟᴏsᴇ •", callback_data="close")]])
        try:
            # Re-routed home transition natively through clean text block engine
            home_payload_text = f"<a href='{random.choice(PICS)}'>&#8203;</a>{START_MSG}"
            await query.message.edit_text(
                text=home_payload_text, reply_markup=inline_buttons, parse_mode=ParseMode.HTML,
                link_preview_options=LinkPreviewOptions(is_disabled=False, prefer_large_media=True, show_above_text=True)
            )
        except MessageNotModified: pass
        except Exception: pass
        
    try: await query.answer()
    except: pass
