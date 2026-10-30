import math
import asyncio
import uuid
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

# --- MEMORY STORES ---
CHANNEL_CACHE = {}
POST_STATE = {}
SAVED_POSTS = {}
DUMP_DATA = {} 
USER_FAV_BUTTONS = {}
USER_REACTIONS = {}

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
        CHANNEL_CACHE[chat_id] = chat_title
        
        adder = update.from_user
        adder_mention = adder.mention if adder else "Unknown User"
        adder_id = adder.id if adder else "Unknown ID"
        
        if new_member.status == ChatMemberStatus.ADMINISTRATOR:
            success = await save_channel(chat_id)
            if success:
                try:
                    chat_link = f"https://t.me/{update.chat.username}" if update.chat.username else await client.export_chat_invite_link(chat_id)
                    log_text = (
                        "<blockquote><b>✅ Bᴏᴛ Aᴅᴅᴇᴅ As Aᴅᴍɪɴ!</b>\n\n"
                        f"<b>📣 Cʜᴀɴɴᴇʟ:</b> {chat_title}\n"
                        f"<b>🆔 ID:</b> <code>{chat_id}</code>\n"
                        f"<b>🔗 Lɪɴᴋ:</b> {chat_link}\n\n"
                        f"<b>👤 Aᴅᴅᴇᴅ Bʏ:</b> {adder_mention} (<code>{adder_id}</code>)</blockquote>"
                    )
                    await client.send_message(DATABASE_CHANNEL, log_text, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
                except Exception: pass
                
        elif new_member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
            await delete_channel(chat_id)
            if chat_id in CHANNEL_CACHE: del CHANNEL_CACHE[chat_id]
            try:
                remove_log = (
                    "<blockquote><b>❌ Bᴏᴛ Rᴇᴍᴏᴠᴇᴅ Fʀᴏᴍ Cʜᴀɴɴᴇʟ!</b>\n\n"
                    f"<b>📣 Cʜᴀɴɴᴇʟ:</b> {chat_title}\n"
                    f"<b>🆔 ID:</b> <code>{chat_id}</code>\n"
                    f"<b>👤 Rᴇᴍᴏᴠᴇᴅ Bʏ:</b> {adder_mention} (<code>{adder_id}</code>)</blockquote>"
                )
                await client.send_message(DATABASE_CHANNEL, remove_log, parse_mode=ParseMode.HTML)
            except Exception: pass

@Client.on_message(filters.command("channels") & filters.private & is_owner_or_admin)
async def list_channels(client: Client, message: Message):
    channels = await get_channels()
    if not channels:
        return await message.reply("<blockquote><b>❌ No channels added yet!</b></blockquote>", parse_mode=ParseMode.HTML)
    
    channel_data = []
    for ch_id in channels:
        title = CHANNEL_CACHE.get(ch_id)
        if not title:
            try:
                title = (await client.get_chat(ch_id)).title
                CHANNEL_CACHE[ch_id] = title
            except: title = f"ID: {ch_id}"
        channel_data.append({"id": ch_id, "title": title})
        
    channel_data.sort(key=lambda x: x["title"].lower())
    text = f"<blockquote><b>📊 Connected Channels ({len(channels)}):</b>\n\n"
    for ch in channel_data: text += f"• {ch['title']} (<code>{ch['id']}</code>)\n"
    text += "</blockquote>"
    await message.reply(text, parse_mode=ParseMode.HTML)


# ==========================================
# 2️⃣ PRE-POST SETTINGS & FSM
# ==========================================

def pre_post_markup(mode: str, notif: bool, protect: bool):
    notif_text = "🟢 ON" if notif else "🔴 OFF"
    protect_text = "🟢 ON" if protect else "🔴 OFF"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➡️ Next", callback_data=f"cp_next_{mode}")],
        [InlineKeyboardButton("🔔 Notification", callback_data="cp_notif_help"), InlineKeyboardButton(notif_text, callback_data="cp_toggle_notif")],
        [InlineKeyboardButton("🛡 Protection", callback_data="cp_protect_help"), InlineKeyboardButton(protect_text, callback_data="cp_toggle_protect")],
        [InlineKeyboardButton("⬅️ Back", callback_data="start_menu"), InlineKeyboardButton("✖️ Close", callback_data="close")]
    ])

@Client.on_callback_query(filters.regex("^(create_post|multi_post)$"))
async def start_post_creation(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    mode = "single" if query.data == "create_post" else "multi"
    POST_STATE[user_id] = {"state": "SETTINGS", "mode": mode, "selected_channels": [], "notif": True, "protect": False}
    
    text = "<blockquote><b>📨 Cʀᴇᴀᴛᴇ Pᴏsᴛ • Sᴇᴛᴛɪɴɢs</b>\n\nChoose the settings for your post and press Next.</blockquote>"
    await query.message.edit_caption(text, reply_markup=pre_post_markup(mode, True, False), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(cp_notif_help|cp_protect_help)$"))
async def setting_help_alert(client: Client, query: CallbackQuery):
    if query.data == "cp_notif_help":
        await query.answer("🔔 Notification: ON = Users will be notified. OFF = Silent message.", show_alert=True)
    else:
        await query.answer("🛡 Protection: ON = Message cannot be forwarded or saved. OFF = Allowed.", show_alert=True)

@Client.on_callback_query(filters.regex("^cp_toggle_"))
async def toggle_settings(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if user_id not in POST_STATE: return await query.answer("❌ Session expired!", show_alert=True)
    
    if "notif" in query.data: POST_STATE[user_id]["notif"] = not POST_STATE[user_id]["notif"]
    elif "protect" in query.data: POST_STATE[user_id]["protect"] = not POST_STATE[user_id]["protect"]
        
    mode = POST_STATE[user_id]["mode"]
    notif = POST_STATE[user_id]["notif"]
    protect = POST_STATE[user_id]["protect"]
    await query.message.edit_reply_markup(pre_post_markup(mode, notif, protect))

@Client.on_callback_query(filters.regex("^cp_next_"))
async def go_to_message_step(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if user_id not in POST_STATE: return await query.answer("❌ Session expired!", show_alert=True)
    
    POST_STATE[user_id]["state"] = "WAITING_FOR_MESSAGE"
    text = "<blockquote><b>Send the post message or media</b>\n💡 To attach a media under the post, send it here.</blockquote>"
    try: await query.message.edit_caption(text, parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, parse_mode=ParseMode.HTML)


def preview_markup(mode: str):
    nav_button = [InlineKeyboardButton("➡️ Next (Choose Channel)", callback_data="ch_list_single")] if mode == "single" else [InlineKeyboardButton("📚 Next (Choose Channels)", callback_data="ch_list_multi")]
    return InlineKeyboardMarkup([
        nav_button,
        [InlineKeyboardButton("🕒 Schedule Post", callback_data="schedule_post"), InlineKeyboardButton("📌 Pin Post", callback_data="pin_post")],
        [InlineKeyboardButton("⚙️ Change Button", callback_data="edit_button")],
        [InlineKeyboardButton("📝 Change Caption", callback_data="edit_caption"), InlineKeyboardButton("🖼 Change Media", callback_data="edit_media")],
        [InlineKeyboardButton("⬅️ Back", callback_data="show_preview"), InlineKeyboardButton("🏠 Menu", callback_data="start_menu")]
    ])
    
# ==========================================
# PREVIEW HELPER FUNCTION                        
# ==========================================
async def show_preview(client, user_id, chat_id):
    post_data = POST_STATE[user_id]
    await post_data["message_obj"].copy(chat_id, reply_markup=post_data.get("buttons"))
    await client.send_message(
        chat_id, 
        "<blockquote><b>👀 Post Preview Ready!</b>\nWhat do you want to do next?</blockquote>", 
        reply_markup=preview_markup(post_data["mode"]), 
        parse_mode=ParseMode.HTML
    )


# ==========================================
# MAIN MESSAGE CATCHER (DRAFT + LIVE EDIT)
# ======================================.  
@Client.on_message(filters.private & is_owner_or_admin, group=-1)
async def catch_post_content(client: Client, message: Message):
    if message.text and message.text.startswith("/"):
        return 
        
    user_id = message.from_user.id
    state = POST_STATE.get(user_id, {}).get("state", "")

    if state and state.startswith("WAITING_FOR_TIME_"): 
        return 

    # 🔥 1. NEW: FAV BUTTON SAVE LOGIC
    if state == "WAITING_FOR_FAV_INPUT":
        if not message.text:
            return await message.reply("❌ Please send text only in the correct format.")
            
        try:
            name, link = message.text.split('-', 1)
            new_btn = {"name": name.strip(), "url": link.strip()}
            if user_id not in USER_FAV_BUTTONS:
                USER_FAV_BUTTONS[user_id] = []
            USER_FAV_BUTTONS[user_id].append(new_btn)
            
            POST_STATE[user_id]["state"] = "" # Reset state
            markup = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Back to Fav Buttons", callback_data="fav_buttons")]])
            return await message.reply("<blockquote><b>✅ Favourite Button Saved Successfully!</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
        except:
            return await message.reply("❌ Invalid format! Please use:\n<code>Name - Link</code>", parse_mode=ParseMode.HTML)

    # --- 2. LIVE CHANNEL EDIT FLOW ---
    if state in ["LIVE_WAIT_CAP", "LIVE_WAIT_BTN", "LIVE_WAIT_MEDIA"]:
        chat_id = POST_STATE[user_id].get("live_chat_id")
        msg_id = POST_STATE[user_id].get("live_msg_id")
        if not chat_id or not msg_id: return await message.reply("❌ Live edit session expired!")
        
        try:
            if state == "LIVE_WAIT_CAP":
                new_cap = message.text or message.caption or ""
                await client.edit_message_caption(chat_id, msg_id, caption=new_cap, parse_mode=ParseMode.HTML)
                await message.reply("<blockquote><b>✅ Caption updated successfully in the channel.</b></blockquote>", parse_mode=ParseMode.HTML)
                
            elif state == "LIVE_WAIT_BTN":
                if message.text.lower() == "skip":
                    parsed_buttons = None
                else:
                    buttons = []
                    for row in message.text.split('\n'):
                        row_buttons = []
                        for btn in row.split('&&'):
                            name, link = btn.split('-', 1)
                            name = name.strip(); link = link.strip()
                            btn_style = None
                            if name.lower().startswith("#g "): btn_style = ButtonStyle.SUCCESS; name = name[3:].strip()
                            elif name.lower().startswith("#r "): btn_style = ButtonStyle.DANGER; name = name[3:].strip()
                            elif name.lower().startswith("#b "): btn_style = ButtonStyle.PRIMARY; name = name[3:].strip()
                            
                            if btn_style: row_buttons.append(InlineKeyboardButton(name, url=link, style=btn_style))
                            else: row_buttons.append(InlineKeyboardButton(name, url=link))
                        buttons.append(row_buttons)
                    parsed_buttons = InlineKeyboardMarkup(buttons)
                await client.edit_message_reply_markup(chat_id, msg_id, reply_markup=parsed_buttons)
                await message.reply("<blockquote><b>✅ Buttons updated successfully in the channel.</b></blockquote>", parse_mode=ParseMode.HTML)
                
            elif state == "LIVE_WAIT_MEDIA":
                from pyrogram.types import InputMediaPhoto, InputMediaVideo, InputMediaAnimation, InputMediaDocument
                old_msg = await client.get_messages(chat_id, msg_id)
                final_caption = message.caption or old_msg.caption or old_msg.text or ""
                
                media = None
                if message.photo: media = InputMediaPhoto(message.photo.file_id, caption=final_caption, parse_mode=ParseMode.HTML)
                elif message.video: media = InputMediaVideo(message.video.file_id, caption=final_caption, parse_mode=ParseMode.HTML)
                elif message.animation: media = InputMediaAnimation(message.animation.file_id, caption=final_caption, parse_mode=ParseMode.HTML)
                elif message.document: media = InputMediaDocument(message.document.file_id, caption=final_caption, parse_mode=ParseMode.HTML)
                
                if media:
                    await client.edit_message_media(chat_id, msg_id, media=media)
                    await message.reply("<blockquote><b>✅ Media updated successfully!</b></blockquote>", parse_mode=ParseMode.HTML)
                else: await message.reply("❌ Unsupported media type.")
        except Exception as e: await message.reply(f"<blockquote><b>❌ Error:</b> {e}</blockquote>", parse_mode=ParseMode.HTML)
        POST_STATE[user_id]["state"] = "IDLE_POST" 
        return message.stop_propagation()

    # --- 3. CREATE POST FLOW ---
    if state == "WAITING_FOR_MESSAGE":
        POST_STATE[user_id]["message_obj"] = message
        POST_STATE[user_id]["state"] = "WAITING_FOR_BUTTONS"
        button_text = "<blockquote><b>⚙️ Sᴇᴛ ᴛʜᴇ Iɴʟɪɴᴇ Bᴜᴛᴛᴏɴs</b>\n\n<b>Example Format:</b>\n<code>Button Name - https://t.me/link</code>\n\n• <b>Single:</b> <code>Btn 1 - link</code>\n• <b>Multiple:</b> <code>Btn 1 - link && Btn 2 - link</code>\n• <b>Colored (Kurigram):</b> <code>#g Green - link</code>\n\n<i>(Send 'skip' if you don't want any buttons)</i></blockquote>"
        await message.reply(button_text, parse_mode=ParseMode.HTML)
        message.stop_propagation()

    # --- 4. DRAFT EDIT WAIT FLOW ---
    elif state in ["EDIT_MEDIA", "EDIT_CAPTION"]:
        POST_STATE[user_id]["pending_change"] = message
        POST_STATE[user_id]["state"] = f"CONFIRM_{state}"
        markup = InlineKeyboardMarkup([[InlineKeyboardButton("❌ NO", callback_data="confirm_edit_no"), InlineKeyboardButton("✅ YES", callback_data="confirm_edit_yes")]])
        await message.reply("<blockquote><b>Do you confirm the changes?</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
        message.stop_propagation()

    elif state in ["WAITING_FOR_BUTTONS", "EDIT_BUTTON"]:
        if not message.text: return await message.reply("❌ Please send text for buttons or type 'skip'.")
        if message.text.lower() == "skip":
            parsed_buttons = None
        else:
            buttons = []
            try:
                for row in message.text.split('\n'):
                    row_buttons = []
                    for btn in row.split('&&'):
                        name, link = btn.split('-', 1)
                        name = name.strip(); link = link.strip()
                        btn_style = None
                        if name.lower().startswith("#g "): btn_style = ButtonStyle.SUCCESS; name = name[3:].strip()
                        elif name.lower().startswith("#r "): btn_style = ButtonStyle.DANGER; name = name[3:].strip()
                        elif name.lower().startswith("#b "): btn_style = ButtonStyle.PRIMARY; name = name[3:].strip()
                        
                        if btn_style: row_buttons.append(InlineKeyboardButton(name, url=link, style=btn_style))
                        else: row_buttons.append(InlineKeyboardButton(name, url=link))
                    buttons.append(row_buttons)
                parsed_buttons = InlineKeyboardMarkup(buttons)
            except Exception: return await message.reply("❌ Invalid Button Format! Try again or type 'skip'.")

        if state == "EDIT_BUTTON":
            POST_STATE[user_id]["pending_buttons"] = parsed_buttons
            POST_STATE[user_id]["state"] = "CONFIRM_EDIT_BUTTON"
            markup = InlineKeyboardMarkup([[InlineKeyboardButton("❌ NO", callback_data="confirm_edit_no"), InlineKeyboardButton("✅ YES", callback_data="confirm_edit_yes")]])
            await message.reply("<blockquote><b>Do you confirm the changes?</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
        else:
            POST_STATE[user_id]["buttons"] = parsed_buttons
            POST_STATE[user_id]["state"] = "PREVIEW"
            await show_preview(client, user_id, message.chat.id)
        message.stop_propagation()

    # 🔥 5. FIX: POST IDENTIFIED (ONLY WORK SOMETHING IS FORWARDED FROM CHANNEL )
    else:
        from pyrogram import enums
        if message.forward_from_chat and message.forward_from_chat.type == enums.ChatType.CHANNEL:
            live_chat_id = message.forward_from_chat.id
            live_msg_id = message.forward_from_message_id

            POST_STATE[user_id] = {
                "state": "IDLE_POST", 
                "mode": "single", 
                "message_obj": message, 
                "live_chat_id": live_chat_id,
                "live_msg_id": live_msg_id,
                "buttons": message.reply_markup if message.reply_markup else None
            }
            chat_id_str = str(live_chat_id).replace('-100', '')
            text = f"<blockquote><b>📨 Select what you want to edit</b>\n\n<b>Message link:</b> https://t.me/c/{chat_id_str}/{live_msg_id}</blockquote>"
            from plugins.start import live_edit_markup
            await message.reply(text, reply_markup=live_edit_markup(), parse_mode=ParseMode.HTML, disable_web_page_preview=True)
            message.stop_propagation()
        else:
            return
            


@Client.on_callback_query(filters.regex("^(edit_button|edit_caption|edit_media|show_preview|edit_identified_post|confirm_edit_yes|confirm_edit_no|live_edit_.*|live_rm_.*)$"))
async def edit_post_callbacks(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if user_id not in POST_STATE: 
        return await query.answer("❌ Session expired!", show_alert=True)
        
    data = query.data
    
    # 🔥 Fast click ke liye loading ghumna band
    try: await query.answer() 
    except: pass
        
    post = POST_STATE[user_id]
    
    # ==========================================
    # 1. LIVE CHANNEL EDIT (Remove & Edit Logic)
    # ==========================================
    if data.startswith("live_"):
        chat_id = post.get("live_chat_id")
        msg_id = post.get("live_msg_id")
        
        if not chat_id or not msg_id:
            return await query.answer("❌ Forward the post directly from the channel to edit it live!", show_alert=True)

        # --- REMOVE BUTTONS ACTIONS ---
        if data == "live_rm_cap":
            try:
                await client.edit_message_caption(chat_id, msg_id, caption="")
                await query.message.edit_text("<blockquote><b>✅ Caption removed from channel post.</b></blockquote>", parse_mode=ParseMode.HTML)
            except Exception as e: await query.answer(f"Error: {e}", show_alert=True)
            
        elif data == "live_rm_btn":
            try:
                await client.edit_message_reply_markup(chat_id, msg_id, reply_markup=None)
                await query.message.edit_text("<blockquote><b>✅ Buttons removed from channel post.</b></blockquote>", parse_mode=ParseMode.HTML)
            except Exception as e: await query.answer(f"Error: {e}", show_alert=True)
            
        elif data == "live_rm_media":
            await query.answer("⚠️ Telegram doesn't allow removing media completely, you can only replace (Edit) it.", show_alert=True)

        # --- LIVE EDIT WAIT ACTIONS ---
        elif data == "live_edit_cap":
            POST_STATE[user_id]["state"] = "LIVE_WAIT_CAP"
            await query.message.edit_text("<blockquote>Send the new caption:</blockquote>", parse_mode=ParseMode.HTML)
            
        elif data == "live_edit_btn":
            POST_STATE[user_id]["state"] = "LIVE_WAIT_BTN"
            await query.message.edit_text("<blockquote>Send the new buttons format:</blockquote>", parse_mode=ParseMode.HTML)
            
        elif data == "live_edit_media":
            POST_STATE[user_id]["state"] = "LIVE_WAIT_MEDIA"
            await query.message.edit_text("<blockquote>Send the new Photo/Video:</blockquote>", parse_mode=ParseMode.HTML)
        return

    # ==========================================
    # 2. DRAFT POST EDIT (Bot ke andar wala)
    # ==========================================
    if data == "edit_identified_post":
        POST_STATE[user_id]["state"] = "PREVIEW"
        await query.message.delete()
        await show_preview(client, user_id, query.message.chat.id)
        
    elif data == "show_preview":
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
        await query.message.edit_text("<blockquote>Send the new post media\nAllowed media: photos, videos, files, GIFs, audio, articles.</blockquote>", parse_mode=ParseMode.HTML)
        
    elif data == "confirm_edit_no":
        POST_STATE[user_id].pop("pending_change", None)
        POST_STATE[user_id].pop("pending_buttons", None)
        POST_STATE[user_id]["state"] = "PREVIEW"
        await query.message.edit_text("<blockquote><b>❌ Changes discarded.</b></blockquote>", parse_mode=ParseMode.HTML)
        await show_preview(client, user_id, query.message.chat.id)
        
    elif data == "confirm_edit_yes":
        state = POST_STATE[user_id].get("state", "")
        
        if state in ["CONFIRM_EDIT_MEDIA", "CONFIRM_EDIT_CAPTION"]:
            if "pending_change" in POST_STATE[user_id]:
                POST_STATE[user_id]["message_obj"] = POST_STATE[user_id].pop("pending_change")
        elif state == "CONFIRM_EDIT_BUTTON":
            if "pending_buttons" in POST_STATE[user_id]:
                POST_STATE[user_id]["buttons"] = POST_STATE[user_id].pop("pending_buttons")
                
        POST_STATE[user_id]["state"] = "PREVIEW"
        await query.message.delete()
        await client.send_message(query.message.chat.id, "<blockquote><b>✅ Post edited successfully.</b></blockquote>", parse_mode=ParseMode.HTML)
        await show_preview(client, user_id, query.message.chat.id)


@Client.on_callback_query(filters.regex("^(live_edit_|live_rm_)"))
async def live_edit_handler(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if user_id not in POST_STATE: 
        return await query.answer("❌ Session expired!", show_alert=True)
        
    try: await query.answer() 
    except: pass
    
    post = POST_STATE[user_id]
    chat_id = post.get("live_chat_id")
    msg_id = post.get("live_msg_id")
    
    if not chat_id or not msg_id:
        return await query.answer("❌ Please forward the post directly from the channel to edit it live!", show_alert=True)

    data = query.data

    # --- REMOVE ACTIONS ---
    if data == "live_rm_cap":
        try:
            await client.edit_message_caption(chat_id, msg_id, caption="")
            await query.message.edit_text("<blockquote><b>✅ Caption removed from channel post.</b></blockquote>", parse_mode=ParseMode.HTML)
        except Exception as e: await query.answer(f"Error: {e}", show_alert=True)
        
    elif data == "live_rm_btn":
        try:
            await client.edit_message_reply_markup(chat_id, msg_id, reply_markup=None)
            await query.message.edit_text("<blockquote><b>✅ Buttons removed from channel post.</b></blockquote>", parse_mode=ParseMode.HTML)
        except Exception as e: await query.answer(f"Error: {e}", show_alert=True)
        
    elif data == "live_rm_media":
        await query.answer("⚠️ Telegram API doesn't allow removing media completely, you can only replace it (Edit).", show_alert=True)

    # --- EDIT ACTIONS (Wait for new input) ---
    elif data == "live_edit_cap":
        POST_STATE[user_id]["state"] = "LIVE_WAIT_CAP"
        await query.message.edit_text("<blockquote>Send the new caption:</blockquote>", parse_mode=ParseMode.HTML)
        
    elif data == "live_edit_btn":
        POST_STATE[user_id]["state"] = "LIVE_WAIT_BTN"
        await query.message.edit_text("<blockquote>Send the new buttons format:</blockquote>", parse_mode=ParseMode.HTML)
        
    elif data == "live_edit_media":
        POST_STATE[user_id]["state"] = "LIVE_WAIT_MEDIA"
        await query.message.edit_text("<blockquote>Send the new Photo/Video:</blockquote>", parse_mode=ParseMode.HTML)
        
# ==========================================
# 3️⃣ PIN & SCHEDULE POST FEATURES
# ==========================================

@Client.on_callback_query(filters.regex("^pin_post$"))
async def execute_pin_post(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if user_id not in POST_STATE or "message_obj" not in POST_STATE[user_id]:
        return await query.answer("❌ No post found in memory!", show_alert=True)
    channels = await get_channels()
    if not channels: return await query.answer("❌ No channels connected!", show_alert=True)
    await query.message.edit_text("<blockquote><i>📌 Sending and Pinning post in channels...</i></blockquote>", parse_mode=ParseMode.HTML)
    
    post_data = POST_STATE[user_id]
    msg_to_send = post_data["message_obj"]
    buttons = post_data.get("buttons")
    notif = post_data.get("notif", True)
    protect = post_data.get("protect", False)
    success = 0
    
    for ch_id in channels:
        try:
            sent_msg = await msg_to_send.copy(chat_id=ch_id, reply_markup=buttons, disable_notification=not notif, protect_content=protect)
            await sent_msg.pin(both_sides=True)
            success += 1
        except Exception: pass
    del POST_STATE[user_id]
    await query.message.edit_text(f"<blockquote><b>✅ Pᴏsᴛ Sᴇɴᴛ & Pɪɴɴᴇᴅ ɪɴ {success} Cʜᴀɴɴᴇʟs!</b></blockquote>", parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(schedule_post|schedule_del)$"))
async def ask_schedule_time(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    action = query.data
    if user_id not in POST_STATE: return await query.answer("❌ No post found!", show_alert=True)
    POST_STATE[user_id]["state"] = f"WAITING_FOR_TIME_{action}"
    text = "<blockquote><b>⏰ Sᴇᴛ Sᴄʜᴇᴅᴜʟᴇ Tɪᴍᴇ</b>\n\nSend delay time in minutes (e.g., <code>10</code>).\n<i>(Send 'cancel' to abort)</i></blockquote>"
    await query.message.edit_text(text, parse_mode=ParseMode.HTML)

@Client.on_message(filters.private & is_owner_or_admin, group=-2)
async def catch_schedule_time(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in POST_STATE: return
    state = POST_STATE[user_id].get("state", "")
    if not state.startswith("WAITING_FOR_TIME_"): return
    
    if message.text.lower() == "cancel":
        POST_STATE[user_id]["state"] = "PREVIEW"
        await message.reply("Cancelled schedule.", reply_markup=preview_markup(POST_STATE[user_id]["mode"]))
        return message.stop_propagation()

    try: seconds = int(message.text) * 60
    except ValueError:
        await message.reply("❌ Send numbers only (e.g., 10)")
        return message.stop_propagation()

    action = "schedule_post" if "schedule_post" in state else "schedule_del"
    post_data = POST_STATE.pop(user_id) 
    
    if action == "schedule_post":
        await message.reply(f"<blockquote><b>✅ Pᴏsᴛ Sᴄʜᴇᴅᴜʟᴇᴅ!</b>\nIt will be sent automatically after {int(seconds/60)} minutes.</blockquote>", parse_mode=ParseMode.HTML)
        asyncio.create_task(background_post_sender(client, post_data, seconds))
    else:
        await message.reply(f"<blockquote><b>✅ Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ Sᴄʜᴇᴅᴜʟᴇᴅ!</b>\nPost will be sent now and deleted after {int(seconds/60)} minutes.</blockquote>", parse_mode=ParseMode.HTML)
        asyncio.create_task(background_post_deleter(client, post_data, seconds))
    message.stop_propagation()

async def background_post_sender(client, post_data, delay_seconds):
    await asyncio.sleep(delay_seconds)
    msg_to_send = post_data["message_obj"]
    buttons = post_data.get("buttons")
    notif = post_data.get("notif", True)
    protect = post_data.get("protect", False)
    channels = await get_channels()
    for ch_id in channels:
        try: await msg_to_send.copy(chat_id=ch_id, reply_markup=buttons, disable_notification=not notif, protect_content=protect)
        except: pass
        await asyncio.sleep(0.5)

async def background_post_deleter(client, post_data, delay_seconds):
    msg_to_send = post_data["message_obj"]
    buttons = post_data.get("buttons")
    notif = post_data.get("notif", True)
    protect = post_data.get("protect", False)
    channels = await get_channels()
    sent_messages = []
    for ch_id in channels:
        try:
            m = await msg_to_send.copy(chat_id=ch_id, reply_markup=buttons, disable_notification=not notif, protect_content=protect)
            sent_messages.append(m)
        except: pass
        await asyncio.sleep(0.5)
    await asyncio.sleep(delay_seconds)
    for m in sent_messages:
        try: await m.delete()
        except: pass


# ==========================================
# 4️⃣ CHANNEL PAGINATION & FINAL SENDING
# ==========================================

async def get_channel_list_markup(client: Client, page: int, mode: str, selected: list):
    channels = await get_channels()
    channel_data = []
    for ch_id in channels:
        title = CHANNEL_CACHE.get(ch_id)
        if not title:
            try: title = (await client.get_chat(ch_id)).title; CHANNEL_CACHE[ch_id] = title
            except: title = f"ID: {str(ch_id)[-6:]}"
        channel_data.append({"id": ch_id, "title": title})
        
    channel_data.sort(key=lambda x: x["title"].lower())
    total_pages = math.ceil(len(channel_data) / 10) if channel_data else 1
    
    markup = []
    current_channels = channel_data[page*10 : (page*10)+10]
    
    row = []
    for ch in current_channels:
        display_title = ch["title"][:14] + ".." if len(ch["title"]) > 15 else ch["title"]
        prefix = "✅ " if ch["id"] in selected and mode == "multi" else ""
        
        callback = f"select_ch_{ch['id']}_{page}" if mode == "multi" else f"send_to_{ch['id']}"
        row.append(InlineKeyboardButton(f"{prefix}{display_title}", callback_data=callback))
        if len(row) == 2: markup.append(row); row = []
    if row: markup.append(row)
    
    nav_row = []
    if page > 0: nav_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"ch_page_{page-1}"))
    if page < total_pages - 1: nav_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"ch_page_{page+1}"))
    if nav_row: markup.append(nav_row)
    
    if mode == "multi":
        markup.append([InlineKeyboardButton("🚀 Send to Selected (Done)", callback_data="execute_multi_post")])
        markup.append([InlineKeyboardButton("☑️ Select All", callback_data=f"select_all_{page}")])
        
    markup.append([InlineKeyboardButton("⬅️ Back to Preview", callback_data="show_preview")])
    return InlineKeyboardMarkup(markup)

@Client.on_callback_query(filters.regex("^(ch_list_single|ch_list_multi|ch_page|select_ch|select_all)"))
async def channel_pagination_handler(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if user_id not in POST_STATE: return await query.answer("❌ Session expired! Restart process.", show_alert=True)
    
    if query.data in ["ch_list_single", "ch_list_multi"]:
        POST_STATE[user_id]["mode"] = "single" if query.data == "ch_list_single" else "multi"
        
    mode = POST_STATE[user_id]["mode"]
    data = query.data.split("_")
    page = 0
    
    if data[0] == "ch" and data[1] == "page": page = int(data[2])
    elif data[0] == "select" and data[1] == "ch":
        ch_id = int(data[2]); page = int(data[3])
        if ch_id in POST_STATE[user_id]["selected_channels"]: POST_STATE[user_id]["selected_channels"].remove(ch_id)
        else: POST_STATE[user_id]["selected_channels"].append(ch_id)
    elif data[0] == "select" and data[1] == "all":
        page = int(data[2]); POST_STATE[user_id]["selected_channels"] = await get_channels()

    markup = await get_channel_list_markup(client, page, mode, POST_STATE[user_id]["selected_channels"])
    text = "<blockquote><b>📣 Select Channel(s)</b>\n<i>Choose where to send the post.</i>"
    if mode == "multi": text += f"\n\n<b>Selected:</b> {len(POST_STATE[user_id]['selected_channels'])}"
    text += "</blockquote>"
    try: await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception: pass

@Client.on_callback_query(filters.regex("^(send_to_|execute_multi_post)"))
async def execute_final_post(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    if user_id not in POST_STATE: return await query.answer("❌ Session expired!", show_alert=True)
    
    post_data = POST_STATE[user_id]
    msg_to_send = post_data["message_obj"]
    buttons = post_data.get("buttons")
    mode = post_data["mode"]
    notif = post_data.get("notif", True)
    protect = post_data.get("protect", False)
    
    target_channels = [int(query.data.split("_")[2])] if query.data.startswith("send_to_") else post_data["selected_channels"]
    if not target_channels: return await query.answer("❌ Select at least 1 channel!", show_alert=True)

    await query.message.edit_text("<blockquote><i>🔄 Broadcasting post... Please wait.</i></blockquote>", parse_mode=ParseMode.HTML)
    
    post_id = str(uuid.uuid4())[:8]
    SAVED_POSTS[post_id] = {"message_obj": msg_to_send, "buttons": buttons, "mode": mode, "notif": notif, "protect": protect}
    
    success, failed = 0, 0
    success_links = []
    
    for ch_id in target_channels:
        try:
            chat = await client.get_chat(ch_id)
            ch_title = chat.title
            ch_link = f"https://t.me/{chat.username}" if chat.username else (chat.invite_link or await client.export_chat_invite_link(ch_id))
            
            await msg_to_send.copy(chat_id=ch_id, reply_markup=buttons, disable_notification=not notif, protect_content=protect)
            if mode == "multi": success_links.append(f"<a href='{ch_link}'>{ch_title}</a>")
            success += 1
            
            # 🔥 DUMP CHANNEL BACKUP & STATS SAVING LOGIC
            try:
                dump_msg = await msg_to_send.copy(chat_id=DATABASE_CHANNEL, reply_markup=buttons)
                
                is_photo = 1 if msg_to_send.photo else 0
                is_video = 1 if msg_to_send.video else 0
                is_gif = 1 if msg_to_send.animation else 0
                is_text = 1 if (msg_to_send.text and not msg_to_send.media) else 0
                
                if ch_id not in DUMP_DATA:
                    DUMP_DATA[ch_id] = {"total": 0, "text": 0, "photo": 0, "video": 0, "gif": 0, "dump_ids": []}
                    
                DUMP_DATA[ch_id]["total"] += 1
                DUMP_DATA[ch_id]["text"] += is_text
                DUMP_DATA[ch_id]["photo"] += is_photo
                DUMP_DATA[ch_id]["video"] += is_video
                DUMP_DATA[ch_id]["gif"] += is_gif
                DUMP_DATA[ch_id]["dump_ids"].append(dump_msg.id)
            except Exception as e:
                print(f"Dump save failed: {e}")
            # 🔥 END DUMP LOGIC
            
        except FloodWait as e: 
            await asyncio.sleep(e.value + 1)
            try:
                await msg_to_send.copy(chat_id=ch_id, reply_markup=buttons, disable_notification=not notif, protect_content=protect)
                success += 1
            except:
                failed += 1
        except Exception: 
            failed += 1
            
        await asyncio.sleep(0.5) 
            
    del POST_STATE[user_id]
    bot = await client.get_me()
    
    if success_links:
        links_text = "\n".join([f"• {l}" for l in success_links])
        final_text = f"<blockquote><b>✅ Pᴏsᴛ sᴇɴᴛ ᴛᴏ ᴄʜᴀɴɴᴇʟs!</b>\n\n<b>Pᴏsᴛᴇᴅ ɪɴ:</b>\n{links_text}\n\n"
    else:
        final_text = f"<blockquote><b>✅ Pᴏsᴛ sᴇɴᴛ ᴛᴏ ᴄʜᴀɴɴᴇʟ!</b>\n\n"
        
    final_text += (
        "• Press \"Resend post\" to send this post to other channels\n"
        "• Press \"Resend identical post\" to send this post to other channels with the same settings\n"
        f"• Through this link you can make other users use this post: <code>t.me/{bot.username}?start=resend_{post_id}</code></blockquote>"
    )
    
    resend_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Resend post", callback_data=f"resend_menu_{post_id}")],
        [InlineKeyboardButton("🔄 Resend identical post", callback_data=f"resend_menu_{post_id}")],
        [InlineKeyboardButton("✏️ Edit post", callback_data=f"edit_saved_{post_id}"), InlineKeyboardButton("🏠 Menu", callback_data="start_menu")]
    ])
    
    await query.message.edit_text(final_text, reply_markup=resend_markup, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
    

# ==========================================
# 5️⃣ RESEND, EDIT & DEEP LINK SYSTEM
# ==========================================

@Client.on_message(filters.command("start") & filters.private & is_owner_or_admin, group=2)
async def deep_link_resend(client: Client, message: Message):
    if len(message.command) > 1 and message.command[1].startswith("resend_"):
        post_id = message.command[1].split("_")[1]
        if post_id in SAVED_POSTS:
            markup = InlineKeyboardMarkup([
                [InlineKeyboardButton("➡️ Send to Single Channel", callback_data=f"start_resend_{post_id}_single")],
                [InlineKeyboardButton("📚 Send to Multiple Channels", callback_data=f"start_resend_{post_id}_multi")],
                [InlineKeyboardButton("✖️ Cancel", callback_data="close")]
            ])
            await message.reply("<blockquote><b>🔄 Hᴏᴡ ᴅᴏ ʏᴏᴜ ᴡᴀɴᴛ ᴛᴏ ʀᴇsᴇɴᴅ ᴛʜɪs ᴘᴏsᴛ?</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
            message.stop_propagation()

@Client.on_callback_query(filters.regex("^resend_menu_"))
async def handle_resend_btns(client: Client, query: CallbackQuery):
    post_id = query.data.split("_")[-1]
    if post_id not in SAVED_POSTS: return await query.answer("❌ Post expired from memory!", show_alert=True)
        
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("➡️ Send to Single Channel", callback_data=f"start_resend_{post_id}_single")],
        [InlineKeyboardButton("📚 Send to Multiple Channels", callback_data=f"start_resend_{post_id}_multi")],
        [InlineKeyboardButton("⬅️ Back", callback_data="start_menu")]
    ])
    await query.message.edit_text("<blockquote><b>🔄 Hᴏᴡ ᴅᴏ ʏᴏᴜ ᴡᴀɴᴛ ᴛᴏ ʀᴇsᴇɴᴅ ᴛʜɪs ᴘᴏsᴛ?</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
    
@Client.on_callback_query(filters.regex("^start_resend_"))
async def execute_start_resend(client: Client, query: CallbackQuery):
    data = query.data.split("_")
    post_id = data[2]
    mode = data[3]
    
    if post_id not in SAVED_POSTS: return await query.answer("❌ Post expired!", show_alert=True)
        
    user_id = query.from_user.id
    post = SAVED_POSTS[post_id]
    POST_STATE[user_id] = {
        "state": "PREVIEW", "mode": mode, "message_obj": post["message_obj"], "buttons": post["buttons"],
        "selected_channels": [], "notif": post.get("notif", True), "protect": post.get("protect", False)
    }
    await query.message.delete()
    await show_preview(client, user_id, query.message.chat.id)

@Client.on_callback_query(filters.regex("^edit_saved_"))
async def edit_saved_post(client: Client, query: CallbackQuery):
    post_id = query.data.split("_")[-1]
    if post_id not in SAVED_POSTS: return await query.answer("❌ Post expired!", show_alert=True)
        
    user_id = query.from_user.id
    post = SAVED_POSTS[post_id]
    POST_STATE[user_id] = {
        "state": "PREVIEW", "mode": post.get("mode", "single"), "message_obj": post["message_obj"],
        "buttons": post["buttons"], "selected_channels": [], "notif": post.get("notif", True), "protect": post.get("protect", False)
    }
    await query.message.delete()
    await show_preview(client, user_id, query.message.chat.id)


@Client.on_callback_query(filters.regex("^my_posts$"))
async def my_posts_menu(client: Client, query: CallbackQuery):
    channels = await get_channels()
    if not channels:
        return await query.answer("❌ Koi channel connected nahi hai!", show_alert=True)
        
    markup = []
    for ch_id in channels:
        title = CHANNEL_CACHE.get(ch_id, f"ID: {ch_id}")
        markup.append([InlineKeyboardButton(title, callback_data=f"ch_stats_{ch_id}")])
        
    markup.append([InlineKeyboardButton("⬅️ Back", callback_data="start_menu")])
    await query.message.edit_text("<blockquote><b>🗂 My Posts Tracker</b>\n\nSelect a channel to view its stats and repost backup:</blockquote>", reply_markup=InlineKeyboardMarkup(markup), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^ch_stats_"))
async def channel_stats_menu(client: Client, query: CallbackQuery):
    ch_id = int(query.data.split("_")[2])
    title = CHANNEL_CACHE.get(ch_id, str(ch_id))
    
    stats = DUMP_DATA.get(ch_id, {"total": 0, "text": 0, "photo": 0, "video": 0, "gif": 0, "dump_ids": []})
    
    text = f"<blockquote><b>📊 Stats for {title}</b>\n\n"
    text += f"📝 Text Msgs: {stats['text']}\n"
    text += f"🖼 Photos: {stats['photo']}\n"
    text += f"🎥 Videos: {stats['video']}\n"
    text += f"🎆 GIFs: {stats['gif']}\n\n"
    text += f"<b>Total Posts Backup: {stats['total']}</b></blockquote>"
    
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Repost Data to New Channel", callback_data=f"repost_sel_{ch_id}")],
        [InlineKeyboardButton("⬅️ Back", callback_data="my_posts")]
    ])
    await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^repost_sel_"))
async def select_repost_target(client: Client, query: CallbackQuery):
    from_ch_id = int(query.data.split("_")[2])
    channels = await get_channels()
    
    markup = []
    for ch_id in channels:
        if ch_id != from_ch_id: # Khud usi channel me wapas list na kare
            title = CHANNEL_CACHE.get(ch_id, f"ID: {ch_id}")
            markup.append([InlineKeyboardButton(f"Send to: {title}", callback_data=f"do_repost_{from_ch_id}_{ch_id}")])
            
    markup.append([InlineKeyboardButton("⬅️ Back", callback_data=f"ch_stats_{from_ch_id}")])
    await query.message.edit_text("<blockquote><b>🔄 Select Destination Channel</b>\nKonsi nayi channel me poora backup bhej du?</blockquote>", reply_markup=InlineKeyboardMarkup(markup), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^do_repost_"))
async def execute_repost_loop(client: Client, query: CallbackQuery):
    data = query.data.split("_")
    from_ch_id = int(data[2])
    to_ch_id = int(data[3])
    
    stats = DUMP_DATA.get(from_ch_id)
    if not stats or not stats["dump_ids"]:
        return await query.answer("❌ Is channel ka koi backup nahi mila!", show_alert=True)
        
    await query.message.edit_text("<blockquote><b>🔄 Reposting Started...</b>\n<i>Please wait, FloodWait safety active hai. Bot crash nahi hoga.</i></blockquote>", parse_mode=ParseMode.HTML)
    
    success = 0
    failed = 0
    
    for msg_id in stats["dump_ids"]:
        try:
            # DATABASE_CHANNEL (dump) se nayi channel me copy kar raha hai
            await client.copy_message(chat_id=to_ch_id, from_chat_id=DATABASE_CHANNEL, message_id=msg_id)
            success += 1
        except FloodWait as e:
            # Floodwait handle karega aur utne seconds ruke ga[span_2](start_span)[span_2](end_span)
            await asyncio.sleep(e.value + 1)
            try:
                await client.copy_message(chat_id=to_ch_id, from_chat_id=DATABASE_CHANNEL, message_id=msg_id)
                success += 1
            except:
                failed += 1
        except Exception:
            failed += 1
            
        await asyncio.sleep(1) # Safe server limits ke liye 1 sec ka normal delay
        
    final_text = f"<blockquote><b>✅ Reposting Completed!</b>\n\nTotal Sent: {success}\nFailed: {failed}</blockquote>"
    await query.message.edit_text(final_text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🏠 Menu", callback_data="start_menu")]]), parse_mode=ParseMode.HTML)
    
# --- HOME & BACK GENERAL HANDLERS ---
@Client.on_callback_query(filters.regex("^(start_menu|close)$"))
async def general_navigation(client: Client, query: CallbackQuery):
    try: await query.answer() 
    except: pass
    
    data = query.data
    if data == "close":
        await query.message.delete()
    elif data == "start_menu":
        user_mention = query.from_user.mention
        from config import START_PIC
        from start import CHANNEL_HELP_START, start_markup # Apne import ke hisab se adjust kar lena
        try:
            await query.message.edit_media(
                media=InputMediaPhoto(media=START_PIC, caption=CHANNEL_HELP_START.format(mantion=user_mention)),
                reply_markup=start_markup()
            )
        except:
            await query.message.delete()
            await client.send_photo(query.message.chat.id, photo=START_PIC, caption=CHANNEL_HELP_START.format(mantion=user_mention), reply_markup=start_markup())


# ==========================================
# 1️⃣ FAVOURITE BUTTONS FEATURE
# ==========================================
@Client.on_callback_query(filters.regex("^fav_buttons$"))
async def favourite_buttons_menu(client: Client, query: CallbackQuery):
    try:
        await query.answer()
    except:
        pass
        
    user_id = query.from_user.id
    favs = USER_FAV_BUTTONS.get(user_id, [])
    
    text = "<b>⭐ Favourite Buttons Manager</b>\n\nSave your frequently used inline buttons here to quickly attach them to future posts.\n\n"
    if favs:
        text += "<b>Saved Buttons:</b>\n"
        for i, btn in enumerate(favs, 1):
            text += f"{i}. {btn['name']} - <code>{btn['url']}</code>\n"
    else:
        text += "<i>No favourite buttons have been saved yet.</i>"
        
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Add New Button", callback_data="add_fav_btn")],
        [InlineKeyboardButton("🗑 Clear All", callback_data="clear_fav_btn")] if favs else [],
        [InlineKeyboardButton("⬅️ Back", callback_data="settings"), InlineKeyboardButton("🏠 Menu", callback_data="start_menu")]
    ])
    await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^add_fav_btn$"))
async def ask_fav_button_input(client: Client, query: CallbackQuery):
    try:
        await query.answer()
    except:
        pass
        
    user_id = query.from_user.id
    POST_STATE[user_id] = {"state": "WAITING_FOR_FAV_INPUT"}
    
    text = (
        "<b>➕ Add Favourite Button</b>\n\n"
        "<b>Required Format:</b>\n"
        "<code>Button Name - https://t.me/link</code>\n\n"
        "Please forward or send the button data in the exact format shown above:"
    )
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("⬅️ Back", callback_data="fav_buttons"), InlineKeyboardButton("🏠 Menu", callback_data="start_menu")]
    ])
    await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

# ==========================================
# 2️⃣ DEFAULT REACTIONS FEATURE
# ==========================================
@Client.on_callback_query(filters.regex("^def_reactions$"))
async def default_reactions_menu(client: Client, query: CallbackQuery):
    try:
        await query.answer()
    except:
        pass
        
    user_id = query.from_user.id
    current_reaction = USER_REACTIONS.get(user_id, "None ❌")
    
    text = (
        "<b>🎭 Default Reactions</b>\n\n"
        "The bot will automatically attach this reaction to newly published posts.\n\n"
        f"<b>Current Reaction:</b> {current_reaction}\n\n"
        "Select your preferred default emoji below:"
    )
    
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔥", callback_data="set_react_🔥"), InlineKeyboardButton("👍", callback_data="set_react_👍"), InlineKeyboardButton("❤️", callback_data="set_react_❤️")],
        [InlineKeyboardButton("🎉", callback_data="set_react_🎉"), InlineKeyboardButton("⚡", callback_data="set_react_⚡"), InlineKeyboardButton("😎", callback_data="set_react_😎")],
        [InlineKeyboardButton("❌ Remove Reaction", callback_data="set_react_REMOVE")],
        [InlineKeyboardButton("⬅️ Back", callback_data="settings"), InlineKeyboardButton("🏠 Menu", callback_data="start_menu")]
    ])
    await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^set_react_"))
async def save_default_reaction(client: Client, query: CallbackQuery):
    try:
        await query.answer()
    except:
        pass
        
    user_id = query.from_user.id
    emoji = query.data.split("_")[2]
    
    if emoji == "REMOVE":
        USER_REACTIONS.pop(user_id, None)
        try:
            await query.answer("❌ Default reaction disabled.", show_alert=True)
        except:
            pass
    else:
        USER_REACTIONS[user_id] = emoji
        try:
            await query.answer(f"✅ Default reaction successfully set to {emoji}", show_alert=True)
        except:
            pass
        
    await default_reactions_menu(client, query)
    
