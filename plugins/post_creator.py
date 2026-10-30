from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.enums import ParseMode
from helper_func import is_owner_or_admin

# --- MEMORY STATES FOR FSM (Finite State Machine) ---
# Format: { user_id: {"state": "waiting_for_post", "media": msg_obj, "buttons": markup_obj} }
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

# 1. Hitting "Next Step" from start.py redirects here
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

# 2. Catching the actual Post (Text, Media, etc.)
@Client.on_message(filters.private & is_owner_or_admin, group=-1)
async def catch_post_content(client: Client, message: Message):
    user_id = message.from_user.id
    
    # If user is not in creation mode, ignore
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
            # (You can expand this later for popup buttons)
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
                
        # Move to Final Settings Menu
        POST_STATE[user_id]["state"] = "READY_TO_POST"
        await message.reply(
            "<blockquote><b>✅ Post Compiled Successfully!</b>\nWhat would you like to do next?</blockquote>", 
            reply_markup=post_actions_markup(),
            parse_mode=ParseMode.HTML
        )
        message.stop_propagation()
