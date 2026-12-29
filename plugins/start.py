# +++ Modified By obito [telegram username: @i_killed_my_clan]
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import FloodWait, UserIsBlocked, InputUserDeactivated

from database.database import (
    add_user, del_user, full_userbase, is_admin,
    list_admins, add_admin, remove_admin
)
from config import START_PIC, OWNER_ID, ADMINS

ADMIN_INPUT_STATE = {}

# ==========================================
# ✨ UI ELEMENTS & EMOJI SYSTEM
# ==========================================
EMOJI = {
    "bolt": 5368324170671202286,
    "gear": 5341715473882955310,
    "check": 5206607081334906820,
    "cross": 5210952531676504517,
    "trash": 5445284980978621387,
    "back": 5359543311897998264,
    "stats": 5357315181649076022,
    "megaphone": 5328150786046175119,
    "shield": 5373141891321699086,
}

def pe(key: str, fallback: str = "✨") -> str:
    eid = EMOJI.get(key, 5368324170671202286)
    return f"<emoji id=\"{eid}\">{fallback}</emoji>"

def btn(text: str, callback_data: str, emoji_key: str, fallback_icon: str, style=None) -> InlineKeyboardButton:
    eid = EMOJI.get(emoji_key)
    kwargs = {"callback_data": callback_data}
    if eid:
        kwargs["icon_custom_emoji_id"] = int(eid)
    if style:
        kwargs["style"] = style
    return InlineKeyboardButton(f"{fallback_icon} {text}", **kwargs)

async def is_staff(user_id: int) -> bool:
    if not user_id:
        return False
    if user_id == OWNER_ID or user_id in ADMINS:
        return True
    return await is_admin(user_id)

# ==========================================
# 📝 GRAPH.ORG PUBLISHER UI TEXTS
# ==========================================
GRAPH_START_TEXT = (
    f"<blockquote>{pe('bolt', '⚡')} <b>Gʀᴀᴘʜ Pᴏsᴛ Bᴜɪʟᴅᴇʀ</b>\n\n"
    f"Publish photos, GIFs, and videos with captions directly to <b>Graph.org</b> "
    f"using a pre-configured default title and custom author metadata.\n\n"
    f"• {pe('check', '✅')} <b>Instant Media Sessions</b> (no title prompt)\n"
    f"• {pe('megaphone', '📰')} <b>Multi-Item Pages</b> (<code>/create</code> → media → <code>/done</code>)\n"
    f"• {pe('gear', '✍️')} <b>Custom Title &amp; Author</b> (<code>/settitle</code>, <code>/setauthor</code>)</blockquote>"
)

GRAPH_HELP_TEXT = (
    f"<blockquote>{pe('gear', '📖')} <b>Gʀᴀᴘʜ Pᴏsᴛ Bᴜɪʟᴅᴇʀ • Gᴜɪᴅᴇ</b>\n\n"
    f"<b>🛠️ Wᴏʀᴋғʟᴏᴡ:</b>\n"
    f"1. Run <code>/create</code> to start with your default/configured title.\n"
    f"2. Send one or more photos, GIFs, or videos with captions.\n"
    f"3. Run <code>/done</code> to publish the Graph.org page, or <code>/cancel</code> to abort.\n"
    f"4. Use <code>/settitle</code> and <code>/setauthor</code> to customize output pages.\n\n"
    f"<b>⌨️ Cᴏᴍᴍᴀɴᴅs:</b>\n"
    f"• <code>/start</code> — Open main panel\n"
    f"• <code>/help</code> — Show this guide\n"
    f"• <code>/create</code> — Start Graph.org media session\n"
    f"• <code>/done</code> — Publish current Graph.org post\n"
    f"• <code>/cancel</code> — Cancel active session\n"
    f"• <code>/settitle [Title]</code> — Set default page title\n"
    f"• <code>/setauthor [Name | URL]</code> — Set author metadata\n"
    f"• <code>/myposts</code> — View recent published links\n"
    f"• <code>/broadcast</code> — Broadcast replied message to users (staff)\n"
    f"• <code>/addadmin [ID]</code> — Grant admin access (owner)\n"
    f"• <code>/deladmin [ID]</code> — Revoke admin access (owner)</blockquote>"
)

def get_start_markup(is_admin_user: bool):
    buttons = []
    if is_admin_user:
        buttons.append([
            btn("Security Clearance", "gp_admins", "shield", "🔐", ButtonStyle.SUCCESS),
            btn("Stats", "gp_stats", "stats", "📊")
        ])
    buttons.extend([
        [btn("Documentation", "help_cb", "gear", "📖")],
        [btn("Close", "close_cb", "cross", "✖️", ButtonStyle.DANGER)]
    ])
    return InlineKeyboardMarkup(buttons)

# ==========================================
# 1️⃣ /START & NAVIGATION
# ==========================================
@Client.on_message(filters.command("start") & filters.private)
async def start_command(client: Client, message: Message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    await add_user(user_id)
    staff = await is_staff(user_id)
    markup = get_start_markup(staff)

    try:
        await message.reply_photo(
            photo=START_PIC,
            caption=GRAPH_START_TEXT,
            reply_markup=markup,
            parse_mode=ParseMode.HTML
        )
    except Exception:
        await message.reply(
            text=GRAPH_START_TEXT,
            reply_markup=markup,
            parse_mode=ParseMode.HTML
        )

@Client.on_message(filters.command("help") & filters.private)
async def help_command(client: Client, message: Message):
    markup = InlineKeyboardMarkup([[btn("Back to Start", "start_cb", "back", "⬅️")]])
    await message.reply(GRAPH_HELP_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(start_cb|help_cb|close_cb|gp_stats)$"))
async def basic_nav_callbacks(client: Client, query: CallbackQuery):
    if not query.from_user:
        return
    data = query.data
    user_id = query.from_user.id
    staff = await is_staff(user_id)

    if data == "close_cb":
        return await query.message.delete()
    if data == "start_cb":
        markup = get_start_markup(staff)
        try:
            await query.message.edit_caption(GRAPH_START_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)
        except Exception:
            await query.message.edit_text(GRAPH_START_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)
    elif data == "help_cb":
        markup = InlineKeyboardMarkup([[btn("Back to Start", "start_cb", "back", "⬅️")]])
        try:
            await query.message.edit_caption(GRAPH_HELP_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)
        except Exception:
            await query.message.edit_text(GRAPH_HELP_TEXT, reply_markup=markup, parse_mode=ParseMode.HTML)
    elif data == "gp_stats":
        if not staff:
            return await query.answer("Access denied.", show_alert=True)
        users = await full_userbase()
        await query.answer(f"Total Users: {len(users)}", show_alert=True)

# ==========================================
# 2️⃣ ADMIN MANAGEMENT
# ==========================================
@Client.on_callback_query(filters.regex("^gp_admins$"))
async def gp_admins_ui(client: Client, query: CallbackQuery):
    if not query.from_user or not await is_staff(query.from_user.id):
        return await query.answer("Unauthorized.", show_alert=True)
    ADMIN_INPUT_STATE.pop(query.from_user.id, None)
    admins = await list_admins()
    admin_lines = "\n".join([f"• <code>{a}</code>" for a in admins]) if admins else "<i>No extra admins configured.</i>"
    text = (
        f"<blockquote>{pe('shield', '🔐')} <b>Aᴅᴍɪɴ Cʟᴇᴀʀᴀɴᴄᴇ</b>\n\n"
        f"<b>Owner:</b> <code>{OWNER_ID}</code>\n"
        f"<b>Admins:</b>\n{admin_lines}\n\n"
        f"<i>Use the buttons below or /addadmin [ID] and /deladmin [ID].</i></blockquote>"
    )
    markup = InlineKeyboardMarkup([
        [
            btn("Add Admin", "gp_add_admin", "check", "➕", ButtonStyle.SUCCESS),
            btn("Remove Admin", "gp_rem_admin", "cross", "➖", ButtonStyle.DANGER)
        ],
        [btn("Back to Start", "start_cb", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(gp_add_admin|gp_rem_admin)$"))
async def gp_ask_admin_id(client: Client, query: CallbackQuery):
    if not query.from_user or query.from_user.id != OWNER_ID:
        return await query.answer("Only the bot owner can modify admins.", show_alert=True)
    ADMIN_INPUT_STATE[query.from_user.id] = query.data
    prompt = (
        f"<blockquote>{pe('check', '➕')} <b>Aᴅᴅ Aᴅᴍɪɴ</b>\n\nSend the User ID to authorize:</blockquote>"
        if query.data == "gp_add_admin" else
        f"<blockquote>{pe('cross', '➖')} <b>Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ</b>\n\nSend the User ID to revoke:</blockquote>"
    )
    markup = InlineKeyboardMarkup([[btn("Cancel", "gp_admins", "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(prompt, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(prompt, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_message(filters.command(["addadmin", "deladmin", "removeadmin"]) & filters.private & filters.user(OWNER_ID))
async def admin_commands(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply(
            "<blockquote><b>Usage:</b>\n<code>/addadmin [User_ID]</code>\n<code>/deladmin [User_ID]</code></blockquote>",
            parse_mode=ParseMode.HTML
        )
    try:
        target_id = int(message.command[1])
    except ValueError:
        return await message.reply("Invalid User ID.")

    if message.command[0].lower() == "addadmin":
        await add_admin(target_id)
        await message.reply(f"<blockquote>Admin added: <code>{target_id}</code></blockquote>", parse_mode=ParseMode.HTML)
    else:
        await remove_admin(target_id)
        await message.reply(f"<blockquote>Admin removed: <code>{target_id}</code></blockquote>", parse_mode=ParseMode.HTML)

@Client.on_message(
    filters.private
    & ~filters.command([
        "start", "help", "broadcast", "addadmin", "deladmin", "removeadmin",
        "create", "done", "cancel", "settitle", "setauthor", "myposts"
    ]),
    group=-3
)
async def catch_admin_inputs(client: Client, message: Message):
    if not message.from_user or not message.text:
        return
    uid = message.from_user.id
    if uid not in ADMIN_INPUT_STATE:
        return

    action = ADMIN_INPUT_STATE.pop(uid)
    try:
        target_id = int(message.text.strip())
    except ValueError:
        await message.reply("Invalid User ID.")
        return message.stop_propagation()

    markup = InlineKeyboardMarkup([[btn("Back to Admins", "gp_admins", "back", "⬅️")]])
    if action == "gp_add_admin":
        await add_admin(target_id)
        await message.reply(f"<blockquote>Admin added: <code>{target_id}</code></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
    else:
        await remove_admin(target_id)
        await message.reply(f"<blockquote>Admin removed: <code>{target_id}</code></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
    return message.stop_propagation()

# ==========================================
# 3️⃣ BROADCAST (/broadcast)
# ==========================================
@Client.on_message(filters.command("broadcast") & filters.private)
async def broadcast_handler(client: Client, message: Message):
    if not message.from_user or not await is_staff(message.from_user.id):
        return
    if not message.reply_to_message:
        return await message.reply(
            "<blockquote>Reply to a message with <code>/broadcast</code> to send it to all users.</blockquote>",
            parse_mode=ParseMode.HTML
        )
    users = await full_userbase()
    msg = message.reply_to_message
    status = await message.reply(
        f"<blockquote>{pe('megaphone', '🔄')} <i>Broadcasting to {len(users)} users...</i></blockquote>",
        parse_mode=ParseMode.HTML
    )

    success, failed = 0, 0
    for uid in users:
        try:
            if msg.text:
                await client.send_message(
                    chat_id=uid,
                    text=msg.text.html,
                    reply_markup=msg.reply_markup,
                    parse_mode=ParseMode.HTML
                )
            else:
                await msg.copy(
                    chat_id=uid,
                    caption=msg.caption.html if msg.caption else "",
                    reply_markup=msg.reply_markup,
                    parse_mode=ParseMode.HTML
                )
            success += 1
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)
            try:
                if msg.text:
                    await client.send_message(
                        chat_id=uid,
                        text=msg.text.html,
                        reply_markup=msg.reply_markup,
                        parse_mode=ParseMode.HTML
                    )
                else:
                    await msg.copy(
                        chat_id=uid,
                        caption=msg.caption.html if msg.caption else "",
                        reply_markup=msg.reply_markup,
                        parse_mode=ParseMode.HTML
                    )
                success += 1
            except Exception:
                failed += 1
        except (UserIsBlocked, InputUserDeactivated):
            await del_user(uid)
            failed += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.08)

    await status.edit_text(
        f"<blockquote>{pe('check', '✅')} <b>Bʀᴏᴀᴅᴄᴀsᴛ Cᴏᴍᴘʟᴇᴛᴇ</b>\n\n"
        f"• <b>Total Users:</b> <code>{len(users)}</code>\n"
        f"• <b>Delivered:</b> <code>{success}</code>\n"
        f"• <b>Failed:</b> <code>{failed}</code></blockquote>",
        parse_mode=ParseMode.HTML
    )
