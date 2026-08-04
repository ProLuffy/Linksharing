from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, Message
from pyrogram.enums import ParseMode

# --- CONSTANTS & TEXTS ---
START_TEXT = """
👋🏻 Welcome ❰⏤‌‌ 𝚯𝗕𝗜𝗧𝗢-//-❱ to Channel Help!

• Send posts with buttons simultaneously in multiple channels
• Welcome new subscribers
• Create posts that send automatically every minute, hour, or day
• Protect your channel from unwanted users
• Auto-complete: send messages in the channel and the bot will add buttons, signatures, and everything you need
...And much more!

📣 Channel
📄 Privacy policy
"""

HELP_TEXT = """
<b>ℹ️ Guide</b>

To use the Channel Help features in a channel, you need to add @{bot_username} to the channel as an administrator.

⚠️ <b>Warning:</b> If, after adding the bot to the channel, you don't receive any notification from the bot, you need to remove it and add it to the channel again.

Other administrators will also be able to use the bot for that channel.
"""

CREATE_POST_TEXT = """
<b>📨 Create posts • Guide</b>

From this menu you can choose the post settings.

• Press the buttons on the left to know how the various post settings work.
• Press the buttons on the right to change each setting: the chosen option is the one displayed.
"""

# --- KEYBOARDS ---
def start_markup():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📨 Create Post", callback_data="create_post"), 
         InlineKeyboardButton("📚 Multi Post", callback_data="multi_post")],
        [InlineKeyboardButton("ℹ️ Help & Guide", callback_data="help_menu"), 
         InlineKeyboardButton("➕ Add Channel", callback_data="add_channel")],
        [InlineKeyboardButton("🗂 My Posts", callback_data="my_posts"), 
         InlineKeyboardButton("⚙️ Settings", callback_data="settings")],
        [InlineKeyboardButton("👋 Welcome", callback_data="welcome_msg"), 
         InlineKeyboardButton("🚶‍♂️ Leave", callback_data="leave_msg")],
        [InlineKeyboardButton("⏩ Forward Mode", callback_data="forward_mode"), 
         InlineKeyboardButton("🤖 Create Clone", callback_data="clone_bot")],
        [InlineKeyboardButton("✖️ Close", callback_data="close")]
    ])

def back_close_markup(back_data):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⬅️ Back", callback_data=back_data), 
         InlineKeyboardButton("✖️ Close", callback_data="close")]
    ])

def create_post_markup(notif=True, protect=False):
    notif_btn = "🔔 ON" if notif else "🔕 OFF"
    protect_btn = "🔒 ON" if protect else "🔓 OFF"
    
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➡️ Next Step", callback_data="cp_next")],
        [InlineKeyboardButton("🔔 Notifications", callback_data="cp_help_notif"), 
         InlineKeyboardButton(notif_btn, callback_data=f"cp_toggle_notif_{notif}")],
        [InlineKeyboardButton("🛡 Protection", callback_data="cp_help_protect"), 
         InlineKeyboardButton(protect_btn, callback_data=f"cp_toggle_protect_{protect}")],
        [InlineKeyboardButton("⬅️ Back", callback_data="start_menu"), 
         InlineKeyboardButton("✖️ Close", callback_data="close")]
    ])

def post_actions_markup():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🚀 Send Post", callback_data="send_post")],
        [InlineKeyboardButton("🚀 Send to Multiple Channels", callback_data="send_multi_post")],
        [InlineKeyboardButton("🕒 Schedule Post", callback_data="schedule_post"), 
         InlineKeyboardButton("🗑 Schedule Delete", callback_data="schedule_del")],
        [InlineKeyboardButton("📌 Pin Post", callback_data="pin_post"), 
         InlineKeyboardButton("💬 Reply Post", callback_data="reply_post")],
        [InlineKeyboardButton("💾 Save Draft", callback_data="save_draft")],
        [InlineKeyboardButton("⬅️ Back", callback_data="create_post"), 
         InlineKeyboardButton("✖️ Close", callback_data="close")]
    ])

# --- COMMAND HANDLERS ---
@Client.on_message(filters.command("start") & filters.private)
async def start_command(client: Client, message: Message):
    await message.reply_text(
        text=START_TEXT,
        reply_markup=start_markup(),
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True
    )

@Client.on_message(filters.command("help") & filters.private)
async def help_command(client: Client, message: Message):
    bot = await client.get_me()
    await message.reply_text(
        text=HELP_TEXT.format(bot_username=bot.username),
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Add Channel", url=f"t.me/{bot.username}?startchannel=true")]]),
        parse_mode=ParseMode.HTML
    )

# --- CALLBACK QUERIES (NAVIGATION) ---
@Client.on_callback_query()
async def callback_handler(client: Client, query: CallbackQuery):
    data = query.data
    bot = await client.get_me()

    # Close Menu
    if data == "close":
        await query.message.delete()

    # Start Menu
    elif data == "start_menu":
        await query.message.edit_text(START_TEXT, reply_markup=start_markup(), disable_web_page_preview=True)

    # Help Menu
    elif data == "help_menu":
        markup = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Add Channel", callback_data="add_channel")],
            [InlineKeyboardButton("⬅️ Back", callback_data="start_menu"), InlineKeyboardButton("✖️ Close", callback_data="close")]
        ])
        await query.message.edit_text(HELP_TEXT.format(bot_username=bot.username), reply_markup=markup)

    # Add Channel Guide
    elif data == "add_channel":
        markup = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Add Bot to Channel", url=f"t.me/{bot.username}?startchannel=true")],
            [InlineKeyboardButton("⬅️ Back", callback_data="start_menu"), InlineKeyboardButton("✖️ Close", callback_data="close")]
        ])
        await query.message.edit_text(HELP_TEXT.format(bot_username=bot.username), reply_markup=markup)

    # Create Post (Settings Menu)
    elif data == "create_post":
        await query.message.edit_text(CREATE_POST_TEXT, reply_markup=create_post_markup(notif=True, protect=False))

    # Toggling Notifications & Protection
    elif data.startswith("cp_toggle_notif_"):
        current_state = data.split("_")[-1] == "True"
        await query.message.edit_reply_markup(create_post_markup(notif=not current_state, protect=True)) # State logic needs DB hook here

    elif data.startswith("cp_toggle_protect_"):
        current_state = data.split("_")[-1] == "True"
        await query.message.edit_reply_markup(create_post_markup(notif=True, protect=not current_state)) # State logic needs DB hook here

    # Next Step: Ask for Media/Post Content
    elif data == "cp_next":
        next_text = """
<b>Send the post message or media</b>
Allowed media: photos, videos, albums, files, stickers, GIFs, audio, voice messages, round videos.

💡 To attach a media under the post, send it here.
"""
        # Here you would trigger a database state to wait for user input (FSM)
        await query.message.edit_text(next_text, reply_markup=back_close_markup("create_post"))

    # Settings Menu
    elif data == "settings":
        settings_text = "<b>⚙️ Settings</b>\n\nConfigure your favourite buttons and default reactions here."
        markup = InlineKeyboardMarkup([
            [InlineKeyboardButton("⭐ Favourite Buttons", callback_data="fav_buttons")],
            [InlineKeyboardButton("🎭 Default Reactions", callback_data="def_reactions")],
            [InlineKeyboardButton("⬅️ Back", callback_data="start_menu"), InlineKeyboardButton("✖️ Close", callback_data="close")]
        ])
        await query.message.edit_text(settings_text, reply_markup=markup)

    # Fallback Answer
    else:
        await query.answer("This module is under development for the client!", show_alert=True)
        
