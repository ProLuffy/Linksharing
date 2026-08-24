import math
import asyncio
from pyrogram import Client, filters
from pyrogram.types import (
    ChatMemberUpdated, Message, InlineKeyboardMarkup, 
    InlineKeyboardButton, CallbackQuery
)
from pyrogram.enums import ChatMemberStatus, ParseMode, ButtonStyle
from pyrogram.errors import FloodWait, ChatAdminRequired

from database.database import save_channel, delete_channel, get_channels
from helper_func import is_owner_or_admin
from config import DATABASE_CHANNEL

# --- SMART CHANNEL CACHE ---
# Server requests bachane ke liye titles memory me save rahenge
CHANNEL_CACHE = {}

# ==========================================
# 1️⃣ CHANNEL MANAGEMENT SYSTEM & LOGGING
# ==========================================

@Client.on_chat_member_updated(filters.channel)
async def channel_tracker(client: Client, update: ChatMemberUpdated):
    bot = await client.get_me()
    
    new_member = update.new_chat_member
    if new_member and new_member.user.id == bot.id:
        chat_id = update.chat.id
        chat_title = update.chat.title
        
        # Add to cache instantly
        CHANNEL_CACHE[chat_id] = chat_title
        
        adder = update.from_user
        adder_mention = adder.mention if adder else "Unknown User"
        adder_id = adder.id if adder else "Unknown ID"
        
        if new_member.status == ChatMemberStatus.ADMINISTRATOR:
            success = await save_channel(chat_id)
            if success:
                print(f"✅ [CHANNEL ADDED] Bot added to {chat_title} ({chat_id})")
                try:
                    if update.chat.username:
                        chat_link = f"https://t.me/{update.chat.username}"
                    else:
                        chat_link = await client.export_chat_invite_link(chat_id)
                        
                    log_text = (
                        "<blockquote><b>✅ Bᴏᴛ Aᴅᴅᴇᴅ As Aᴅᴍɪɴ ɪɴ Nᴇᴡ Cʜᴀɴɴᴇʟ!</b>\n\n"
                        f"<b>📣 Cʜᴀɴɴᴇʟ:</b> {chat_title}\n"
                        f"<b>🆔 ID:</b> <code>{chat_id}</code>\n"
                        f"<b>🔗 Lɪɴᴋ:</b> {chat_link}\n\n"
                        f"<b>👤 Aᴅᴅᴇᴅ Bʏ:</b> {adder_mention} (<code>{adder_id}</code>)</blockquote>"
                    )
                    await client.send_message(
                        chat_id=DATABASE_CHANNEL,
                        text=log_text,
                        parse_mode=ParseMode.HTML,
                        disable_web_page_preview=True
                    )
                except Exception as e:
                    print(f"❌ Log Message Send Error: {e}")
                
        elif new_member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
            await delete_channel(chat_id)
            if chat_id in CHANNEL_CACHE:
                del CHANNEL_CACHE[chat_id]
                
            print(f"❌ [CHANNEL REMOVED] Bot removed from {chat_title} ({chat_id})")
            try:
                remove_log = (
                    "<blockquote><b>❌ Bᴏᴛ Rᴇᴍᴏᴠᴇᴅ Fʀᴏᴍ Cʜᴀɴɴᴇʟ!</b>\n\n"
                    f"<b>📣 Cʜᴀɴɴᴇʟ:</b> {chat_title}\n"
                    f"<b>🆔 ID:</b> <code>{chat_id}</code>\n"
                    f"<b>👤 Rᴇᴍᴏᴠᴇᴅ Bʏ:</b> {adder_mention} (<code>{adder_id}</code>)</blockquote>"
                )
                await client.send_message(DATABASE_CHANNEL, remove_log, parse_mode=ParseMode.HTML)
            except Exception:
                pass

@Client.on_message(filters.command("channels") & filters.private & is_owner_or_admin)
async def list_channels(client: Client, message: Message):
    channels = await get_channels()
    
    if not channels:
        return await message.reply("<blockquote><b>❌ No channels added yet!</b>\nAdd me to a channel as Admin to get started.</blockquote>", parse_mode=ParseMode.HTML)
    
    # Sort Alphabetically for /channels list too
    channel_data = []
    for ch_id in channels:
        if ch_id in CHANNEL_CACHE:
            title = CHANNEL_CACHE[ch_id]
        else:
            try:
                chat = await client.get_chat(ch_id)
                title = chat.title
                CHANNEL_CACHE[ch_id] = title
            except Exception:
                title = f"Unknown (ID: {ch_id})"
        channel_data.append({"id": ch_id, "title": title})
        
    channel_data.sort(key=lambda x: x["title"].lower())
    
    text = f"<blockquote><b>📊 Connected Channels ({len(channels)}):</b>\n\n"
    for ch in channel_data:
        text += f"• {ch['title']} (<code>{ch['id']}</code>)\n"
    text += "</blockquote>"
            
    await message.reply(text, parse_mode=ParseMode.HTML)


# ==========================================
# 2️⃣ POST CREATOR FSM & PREVIEW
# ==========================================

POST_STATE = {}

async def get_channel_list_markup(client: Client, page: int, mode: str, selected: list):
    channels = await get_channels()
    
    # Fetch titles and sort alphabetically
    channel_data = []
    for ch_id in channels:
        if ch_id in CHANNEL_CACHE:
            title = CHANNEL_CACHE[ch_id]
        else:
            try:
                chat = await client.get_chat(ch_id)
                title = chat.title
                CHANNEL_CACHE[ch_id] = title
            except Exception:
                title = f"ID: {str(ch_id)[-6:]}"
        channel_data.append({"id": ch_id, "title": title})
        
    # Alphabetical Sorting (A to Z)
    channel_data.sort(key=lambda x: x["title"].lower())
    
    total_pages = math.ceil(len(channel_data) / 10) if channel_data else 1
    
    markup = []
    start_idx = page * 10
    end_idx = start_idx + 10
    current_channels = channel_data[start_idx:end_idx]
    
    row = []
    for ch in current_channels:
        ch_id = ch["id"]
        title = ch["title"]
        
        # Trim title length to keep UI buttons clean
        if len(title) > 15:
            display_title = title[:14] + ".."
        else:
            display_title = title
            
        prefix = "✅ " if ch_id in selected and mode == "multi" else ""
        btn_text = f"{prefix}{display_title}"
        
        callback = f"select_ch_{ch_id}_{page}" if mode == "multi" else f"send_to_{ch_id}"
        row.append(InlineKeyboardButton(btn_text, callback_data=callback))
        
        if len(row) == 2:
            markup.append(row)
            row = []
    if row: markup.append(row)
    
    nav_row = []
    if page > 0:
        nav_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"ch_page_{page-1}_{mode}"))
    if page < total_pages - 1:
        nav_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"ch_page_{page+1}_{mode}"))
    
    if nav_row: markup.append(nav_row)
    
    if mode == "multi":
        markup.append([InlineKeyboardButton("🚀 Send to Selected (Done)", callback_data="execute_multi_post")])
        markup.append([InlineKeyboardButton("☑️ Select All", callback_data=f"select_all_{page}")])
        
    markup.append([InlineKeyboardButton("⬅️ Back to Preview", callback_data="show_preview"), InlineKeyboardButton("🏠 Menu", callback_data="start_menu")])
    return InlineKeyboardMarkup(markup)

def preview_markup():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➡️ Next (Single Channel)", callback_data="ch_list_single")],
        [InlineKeyboardButton("📚 Next (Multi-Post)", callback_data="ch_list_multi")],
        [InlineKeyboardButton("🕒 Schedule Post", callback_data="schedule_post"), 
         InlineKeyboardButton("📌 Pin Post", callback_data="pin_post")],
        [InlineKeyboardButton("⚙️ Change Button", callback_data="edit_button")],
        [InlineKeyboardButton("📝 Change Caption", callback_data="edit_caption"), InlineKeyboardButton("🖼 Change Media", callback_data="edit_media")],
        [InlineKeyboardButton("⬅️ Back", callback_data="start_menu"), InlineKeyboardButton("🏠 Menu", callback_data="start_menu")]
    ])

@Client.on_callback_query(filters.regex("^(create_post|multi_post)$"))
async def wait_for_post(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    mode = "single" if query.data == "create_post" else "multi"
    
    POST_STATE[user_id] = {"state": "WAITING_FOR_MESSAGE", "mode": mode, "selected_channels": []}
    await query.message.edit_caption("<blockquote><b>Send the post message or media</b>\n💡 To attach a media under the post, send it here.</blockquote>", parse_mode=ParseMode.HTML)

@Client.on_message(filters.private & is_owner_or_admin, group=-1)
async def catch_post_content(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in POST_STATE: return
        
    state = POST_STATE[user_id].get("state")
    
    if state.startswith("WAITING_FOR_TIME_"):
        return 
        
    if state in ["WAITING_FOR_MESSAGE", "EDIT_MEDIA", "EDIT_CAPTION"]:
        POST_STATE[user_id]["message_obj"] = message
        
        if state == "WAITING_FOR_MESSAGE":
            POST_STATE[user_id]["state"] = "WAITING_FOR_BUTTONS"
            
            button_text = """
<blockquote expandable><b>⚙️ Sᴇᴛ ᴛʜᴇ Iɴʟɪɴᴇ Bᴜᴛᴛᴏɴs</b>

Send a message structured as follows:

• <b>Sᴛᴀɴᴅᴀʀᴅ Bᴜᴛᴛᴏɴs:</b>
<code>Button text - t.me/LinkExample</code>

• <b>Mᴜʟᴛɪᴘʟᴇ ɪɴ Sᴀᴍᴇ Rᴏᴡ:</b>
<code>Btn 1 - t.me/Link && Btn 2 - t.me/Link</code>

• <b>🎨 Cᴏʟᴏʀᴇᴅ Bᴜᴛᴛᴏɴs (Kurigram):</b>
Add color tags before the name!
<code>#g Green Button - t.me/Link</code>
<code>#r Red Button - t.me/Link</code>
<code>#b Blue Button - t.me/Link</code>

<i>(Send 'skip' if you don't want any buttons)</i></blockquote>
"""
            await message.reply(button_text, parse_mode=ParseMode.HTML)
        else:
            POST_STATE[user_id]["state"] = "PREVIEW"
            await show_preview(client, user_id, message.chat.id)
            
        message.stop_propagation()

    elif state in ["WAITING_FOR_BUTTONS", "EDIT_BUTTON"]:
        user_input = message.text
        if user_input.lower() == "skip":
            POST_STATE[user_id]["buttons"] = None
        else:
            buttons = []
            try:
                for row in user_input.split('\n'):
                    row_buttons = []
                    for btn in row.split('&&'):
                        name, link = btn.split('-', 1)
                        name = name.strip()
                        link = link.strip()
                        
                        btn_style = None
                        lower_name = name.lower()
                        
                        if lower_name.startswith("#g "):
                            btn_style = ButtonStyle.SUCCESS
                            name = name[3:].strip()
                        elif lower_name.startswith("#r "):
                            btn_style = ButtonStyle.DANGER
                            name = name[3:].strip()
                        elif lower_name.startswith("#b "):
                            btn_style = ButtonStyle.PRIMARY
                            name = name[3:].strip()
                        
                        if btn_style:
                            row_buttons.append(InlineKeyboardButton(name, url=link, style=btn_style))
                        else:
                            row_buttons.append(InlineKeyboardButton(name, url=link))
                            
                    buttons.append(row_buttons)
                POST_STATE[user_id]["buttons"] = InlineKeyboardMarkup(buttons)
            except Exception:
                await message.reply("<blockquote><b>❌ Invalid Button Format!</b>\nPlease try again following the exact format, or type 'skip'.</blockquote>", parse_mode=ParseMode.HTML)
                return
                
        POST_STATE[user_id]["state"] = "PREVIEW"
        await show_preview(client, user_id, message.chat.id)
        message.stop_propagation()

async def show_preview(client, user_id, chat_id):
    post_data = POST_STATE[user_id]
    msg = post_data["message_obj"]
    markup = post_data.get("buttons")
    
    await msg.copy(chat_id, reply_markup=markup)
    await client.send_message(
        chat_id, 
        "<blockquote><b>👀 Post Preview Ready!</b>\nWhat do you want to do next?</blockquote>", 
        reply_markup=preview_markup(), 
        parse_mode=ParseMode.HTML
    )

@Client.on_callback_query(filters.regex("^(edit_button|edit_caption|edit_media|show_preview)$"))
async def edit_post_callbacks(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if user_id not in POST_STATE: return await query.answer("❌ Session expired!", show_alert=True)
    
    data = query.data
    
    if data == "show_preview":
        await query.message.delete()
        await show_preview(client, user_id, query.message.chat.id)
        
    elif data == "edit_button":
        POST_STATE[user_id]["state"] = "EDIT_BUTTON"
        await query.message.edit_text("<blockquote>Send the new button format (or 'skip'):</blockquote>", parse_mode=ParseMode.HTML)
        
    elif data == "edit_caption":
        POST_STATE[user_id]["state"] = "EDIT_CAPTION"
        await query.message.edit_text("<blockquote>Forward/Send the message with the new caption:</blockquote>", parse_mode=ParseMode.HTML)
        
    elif data == "edit_media":
        POST_STATE[user_id]["state"] = "EDIT_MEDIA"
        await query.message.edit_text("<blockquote>Send the new media (Pic/Video/File/Music):</blockquote>", parse_mode=ParseMode.HTML)


# ==========================================
# 3️⃣ CHANNEL PAGINATION & SENDING (SPEED OPTIMIZED)
# ==========================================

async def get_channel_list_markup(client: Client, page: int, mode: str, selected: list):
    channels = await get_channels()
    total_pages = math.ceil(len(channels) / 10) if channels else 1
    
    # ⚡ SPEED FIX: Pehle sirf un 10 channels ko nikalenge jo page par dikhne hain
    start_idx = page * 10
    end_idx = start_idx + 10
    current_channels_ids = channels[start_idx:end_idx]
    
    markup = []
    row = []
    
    for ch_id in current_channels_ids:
        # Sirf current page wale 10 channels ka naam nikalenge (Zero Lag!)
        if ch_id in CHANNEL_CACHE:
            title = CHANNEL_CACHE[ch_id]
        else:
            try:
                chat = await client.get_chat(ch_id)
                title = chat.title
                CHANNEL_CACHE[ch_id] = title
            except Exception:
                title = f"ID: {str(ch_id)[-6:]}"
                
        # Naam lamba ho toh cut kar do taaki button clean dikhe
        if len(title) > 15:
            display_title = title[:14] + ".."
        else:
            display_title = title
            
        prefix = "✅ " if ch_id in selected and mode == "multi" else ""
        btn_text = f"{prefix}{display_title}"
        
        callback = f"select_ch_{ch_id}_{page}" if mode == "multi" else f"send_to_{ch_id}"
        row.append(InlineKeyboardButton(btn_text, callback_data=callback))
        
        if len(row) == 2:
            markup.append(row)
            row = []
    if row: markup.append(row)
    
    nav_row = []
    if page > 0:
        nav_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"ch_page_{page-1}_{mode}"))
    if page < total_pages - 1:
        nav_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"ch_page_{page+1}_{mode}"))
    
    if nav_row: markup.append(nav_row)
    
    if mode == "multi":
        markup.append([InlineKeyboardButton("🚀 Send to Selected (Done)", callback_data="execute_multi_post")])
        markup.append([InlineKeyboardButton("☑️ Select All", callback_data=f"select_all_{page}")])
        
    markup.append([InlineKeyboardButton("⬅️ Back to Preview", callback_data="show_preview"), InlineKeyboardButton("🏠 Menu", callback_data="start_menu")])
    return InlineKeyboardMarkup(markup)


@Client.on_callback_query(filters.regex("^(ch_list_single|ch_list_multi|ch_page|select_ch|select_all)"))
async def channel_pagination_handler(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if user_id not in POST_STATE: return await query.answer("❌ Session expired! Restart process.", show_alert=True)
    
    data = query.data.split("_")
    mode = "multi" if "multi" in query.data or (len(data) > 1 and data[-1] == "multi") else "single"
    page = 0
    
    if data[0] == "ch" and data[1] == "page":
        page = int(data[2])
        mode = data[3]
        
    elif data[0] == "select" and data[1] == "ch":
        ch_id = int(data[2])
        page = int(data[3])
        if ch_id in POST_STATE[user_id]["selected_channels"]:
            POST_STATE[user_id]["selected_channels"].remove(ch_id)
        else:
            POST_STATE[user_id]["selected_channels"].append(ch_id)
            
    elif data[0] == "select" and data[1] == "all":
        page = int(data[2])
        all_channels = await get_channels()
        POST_STATE[user_id]["selected_channels"] = all_channels

    markup = await get_channel_list_markup(client, page, mode, POST_STATE[user_id]["selected_channels"])
    
    text = "<blockquote><b>📣 Select Channel(s)</b>\n<i>Choose where to send the post.</i>"
    if mode == "multi": text += f"\n\n<b>Selected:</b> {len(POST_STATE[user_id]['selected_channels'])}"
    text += "</blockquote>"
    
    try: await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception: pass


# 🛑 BUG FIX: Regex se strict `$` symbol hata diya! Ab Single Channel properly click hoga
@Client.on_callback_query(filters.regex("^(send_to_|execute_multi_post)"))
async def execute_final_post(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if user_id not in POST_STATE: return await query.answer("❌ Session expired!", show_alert=True)
    
    post_data = POST_STATE[user_id]
    msg_to_send = post_data["message_obj"]
    buttons = post_data.get("buttons")
    
    target_channels = []
    if query.data.startswith("send_to_"):
        target_channels = [int(query.data.split("_")[2])] 
    else:
        target_channels = post_data["selected_channels"]
        if not target_channels: return await query.answer("❌ Select at least 1 channel!", show_alert=True)

    await query.message.edit_text("<blockquote><i>🔄 Broadcasting post... Please wait.</i></blockquote>", parse_mode=ParseMode.HTML)
    
    success, failed = 0, 0
    for ch_id in target_channels:
        try:
            await msg_to_send.copy(chat_id=ch_id, reply_markup=buttons)
            success += 1
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)
        except ChatAdminRequired:
            failed += 1
            await delete_channel(ch_id)
        except Exception as e:
            print(f"Failed to send in {ch_id}: {e}")
            failed += 1
            
        await asyncio.sleep(0.5) 
            
    del POST_STATE[user_id]
    await query.message.edit_text(f"<blockquote><b>✅ Pᴏsᴛ Dᴇʟɪᴠᴇʀᴇᴅ!</b>\n\n• <b>Sᴜᴄᴄᴇss:</b> {success}\n• <b>Fᴀɪʟᴇᴅ:</b> {failed}</blockquote>", parse_mode=ParseMode.HTML)
    
