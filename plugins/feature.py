import asyncio
from pyrogram import Client, filters
from pyrogram.types import (
    ChatMemberUpdated, Message, InlineKeyboardMarkup, 
    InlineKeyboardButton, CallbackQuery
)
from pyrogram.enums import ChatMemberStatus, ParseMode
from pyrogram.errors import FloodWait, ChatAdminRequired

from database.database import save_channel, delete_channel, get_channels
from helper_func import is_owner_or_admin
from config import DATABASE_CHANNEL

# ==========================================
# 1️⃣ CHANNEL MANAGEMENT SYSTEM & LOGGING
# ==========================================

# --- AUTO CHANNEL DETECTOR ---
@Client.on_chat_member_updated(filters.channel)
async def channel_tracker(client: Client, update: ChatMemberUpdated):
    bot = await client.get_me()
    
    # Check if the update is about our bot
    new_member = update.new_chat_member
    if new_member and new_member.user.id == bot.id:
        chat_id = update.chat.id
        chat_title = update.chat.title
        
        # Jisne bot ko add kiya (Adder Details)
        adder = update.from_user
        adder_mention = adder.mention if adder else "Unknown User"
        adder_id = adder.id if adder else "Unknown ID"
        
        # If Bot is promoted to Admin
        if new_member.status == ChatMemberStatus.ADMINISTRATOR:
            success = await save_channel(chat_id)
            if success:
                print(f"✅ [CHANNEL ADDED] Bot added to {chat_title} ({chat_id})")
                
                # --- LOG CHANNEL SYSTEM ---
                try:
                    if update.chat.username:
                        chat_link = f"https://t.me/{update.chat.username}"
                    else:
                        chat_link = await client.export_chat_invite_link(chat_id)
                        
                    log_text = (
                        "<b>✅ Bᴏᴛ Aᴅᴅᴇᴅ As Aᴅᴍɪɴ ɪɴ Nᴇᴡ Cʜᴀɴɴᴇʟ!</b>\n\n"
                        f"<b>📣 Cʜᴀɴɴᴇʟ:</b> {chat_title}\n"
                        f"<b>🆔 ID:</b> <code>{chat_id}</code>\n"
                        f"<b>🔗 Lɪɴᴋ:</b> {chat_link}\n\n"
                        f"<b>👤 Aᴅᴅᴇᴅ Bʏ:</b> {adder_mention} (<code>{adder_id}</code>)"
                    )
                    
                    await client.send_message(
                        chat_id=DATABASE_CHANNEL,
                        text=log_text,
                        parse_mode=ParseMode.HTML,
                        disable_web_page_preview=True
                    )
                except Exception as e:
                    print(f"❌ Log Message Send Error: {e}")
                
        # If Bot is removed or kicked
        elif new_member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
            await delete_channel(chat_id)
            print(f"❌ [CHANNEL REMOVED] Bot removed from {chat_title} ({chat_id})")
            
            # --- REMOVAL LOG ---
            try:
                remove_log = (
                    "<b>❌ Bᴏᴛ Rᴇᴍᴏᴠᴇᴅ Fʀᴏᴍ Cʜᴀɴɴᴇʟ!</b>\n\n"
                    f"<b>📣 Cʜᴀɴɴᴇʟ:</b> {chat_title}\n"
                    f"<b>🆔 ID:</b> <code>{chat_id}</code>\n"
                    f"<b>👤 Rᴇᴍᴏᴠᴇᴅ Bʏ:</b> {adder_mention} (<code>{adder_id}</code>)"
                )
                await client.send_message(DATABASE_CHANNEL, remove_log, parse_mode=ParseMode.HTML)
            except Exception:
                pass

# --- MANUAL COMMAND TO LIST CHANNELS ---
@Client.on_message(filters.command("channels") & filters.private & is_owner_or_admin)
async def list_channels(client: Client, message: Message):
    channels = await get_channels()
    
    if not channels:
        return await message.reply("<blockquote><b>❌ No channels added yet!</b>\nAdd me to a channel as Admin to get started.</blockquote>", parse_mode=ParseMode.HTML)
    
    text = f"<b>📊 Connected Channels ({len(channels)}):</b>\n\n"
    for ch_id in channels:
        try:
            chat = await client.get_chat(ch_id)
            text += f"• {chat.title} (<code>{ch_id}</code>)\n"
        except Exception:
            text += f"• <i>Unknown Channel</i> (<code>{ch_id}</code>)\n"
            
    await message.reply(text, parse_mode=ParseMode.HTML)


# ==========================================
# 2️⃣ POST CREATOR FSM (Finite State Machine)
# ==========================================

# --- MEMORY STATES FOR POST CREATION ---
POST_STATE = {}

def post_actions_markup():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🚀 Send Post", callback_data="send_post")],
        [InlineKeyboardButton("🚀 Send to Multiple Channels", callback_data="send_multi_post")],
        [InlineKeyboardButton("🕒 Schedule Post", callback_data="schedule_post"), 
         InlineKeyboardButton("🗑 Schedule Delete", callback_data="schedule_del")],
        [InlineKeyboardButton("📌 Pin Post", callback_data="pin_post")],
        [InlineKeyboardButton("💾 Save Draft", callback_data="save_draft")],
        [InlineKeyboardButton("✖️ Close", callback_data="close")]
    ])

# --- TRIGGERING POST CREATION FROM START MENU ---
@Client.on_callback_query(filters.regex("^cp_next$"))
async def wait_for_post(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    
    # Activate Creation State
    POST_STATE[user_id] = {"state": "WAITING_FOR_MESSAGE"}
    
    text = """
<b>Send the post message or media</b>
Allowed media: photos, videos, albums, files, stickers, GIFs, audio, voice messages, round videos.

💡 To attach a media under the post, send it here.
    """
    await query.message.edit_caption(text, parse_mode=ParseMode.HTML)

# --- CATCHING THE ACTUAL POST AND BUTTONS ---
@Client.on_message(filters.private & is_owner_or_admin, group=-1)
async def catch_post_content(client: Client, message: Message):
    user_id = message.from_user.id
    
    if user_id not in POST_STATE:
        return
        
    state = POST_STATE[user_id].get("state")
    
    if state == "WAITING_FOR_MESSAGE":
        # Save the message object in memory
        POST_STATE[user_id]["message_obj"] = message
        POST_STATE[user_id]["state"] = "WAITING_FOR_BUTTONS"
        
        button_text = """
<b>Set the buttons to insert in the keyboard under the post</b>
Send a message structured as follows:

• Insert a single button:
<code>Button text - t.me/LinkExample</code>

• Insert multiple buttons in a single line:
<code>Button text - t.me/LinkExample && Button 2 - t.me/LinkExample</code>

• Insert multiple rows of buttons:
<code>Row 1 - t.me/LinkExample</code>
<code>Row 2 - t.me/LinkExample</code>

<i>(Send 'skip' if you don't want any buttons)</i>
        """
        await message.reply(button_text, parse_mode=ParseMode.HTML)
        message.stop_propagation()

    elif state == "WAITING_FOR_BUTTONS":
        user_input = message.text
        
        if user_input and user_input.lower() == "skip":
            POST_STATE[user_id]["buttons"] = None
        else:
            # Simple Button Parser logic
            buttons = []
            try:
                for row in user_input.split('\n'):
                    row_buttons = []
                    for btn in row.split('&&'):
                        name, link = btn.split('-', 1)
                        row_buttons.append(InlineKeyboardButton(name.strip(), url=link.strip()))
                    buttons.append(row_buttons)
                POST_STATE[user_id]["buttons"] = InlineKeyboardMarkup(buttons)
            except Exception:
                await message.reply("<blockquote><b>❌ Invalid Button Format!</b>\nPlease try again following the exact format, or type 'skip'.</blockquote>", parse_mode=ParseMode.HTML)
                return
                
        POST_STATE[user_id]["state"] = "READY_TO_POST"
        await message.reply(
            "<blockquote><b>✅ Post Compiled Successfully!</b>\nWhat would you like to do next?</blockquote>", 
            reply_markup=post_actions_markup(),
            parse_mode=ParseMode.HTML
        )
        message.stop_propagation()

# ==========================================
# 3️⃣ POST EXECUTION (SENDING TO CHANNELS)
# ==========================================

@Client.on_callback_query(filters.regex("^(send_post|send_multi_post)$"))
async def execute_send_post(client: Client, query: CallbackQuery):
    user_id = query.from_user.id
    
    if user_id not in POST_STATE or "message_obj" not in POST_STATE[user_id]:
        return await query.answer("❌ No post found in memory! Create a new post.", show_alert=True)
        
    post_data = POST_STATE[user_id]
    msg_to_send = post_data["message_obj"]
    buttons = post_data.get("buttons")
    
    channels = await get_channels()
    if not channels:
        return await query.answer("❌ No channels connected! Add bot to a channel first.", show_alert=True)
        
    await query.message.edit_text("<blockquote><i>🔄 Broadcasting post to channels... Please wait.</i></blockquote>", parse_mode=ParseMode.HTML)
    
    success = 0
    failed = 0
    
    for ch_id in channels:
        try:
            await msg_to_send.copy(
                chat_id=ch_id,
                reply_markup=buttons
            )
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
        
    # Clear Memory State
    del POST_STATE[user_id]
    
    final_text = (
        f"<b>✅ Pᴏsᴛ Dᴇʟɪᴠᴇʀᴇᴅ!</b>\n\n"
        f"<b>• Sᴜᴄᴄᴇssғᴜʟ:</b> {success} Cʜᴀɴɴᴇʟs\n"
        f"<b>• Fᴀɪʟᴇᴅ:</b> {failed} Cʜᴀɴɴᴇʟs"
    )
    
    await query.message.edit_text(final_text, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^save_draft$"))
async def save_draft_post(client: Client, query: CallbackQuery):
    await query.answer("✅ Post saved to Drafts! (DB hook pending)", show_alert=True)
    await query.message.delete()
    
