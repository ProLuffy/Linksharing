import math
import asyncio
from datetime import datetime, timedelta
from pyrogram import Client, filters
from pyrogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import FloodWait, ChatAdminRequired, ChannelPrivate

from database.database import (
    save_channel, delete_channel, get_all_channels,
    get_forward_settings, update_forward_setting,
    add_admin, remove_admin, list_admins
)
from config import OWNER_ID, LOG_CHANNEL
from plugins.start import EMOJI, pe, btn, is_staff

INPUT_STATE = {}

# ==========================================
# 1️⃣ AUTO-FORWARDER DASHBOARD
# ==========================================

async def build_af_dashboard(client: Client = None):
    cfg = await get_forward_settings()
    channels = await get_all_channels()
    
    is_on = cfg.get("is_enabled", True)
    fwd_tag = cfg.get("forward_tag", False)
    log_on = cfg.get("log_enabled", False)
    main_ch_id = cfg.get("main_channel")

    main_ch_name = "Not Set (Click Below)"
    if main_ch_id:
        main_ch_name = f"ID: {main_ch_id}"
        for ch in channels:
            if ch["id"] == main_ch_id:
                main_ch_name = f"{ch['title']} ({ch['id']})"
                break
        if main_ch_name.startswith("ID:") and client:
            try:
                chat = await client.get_chat(main_ch_id)
                main_ch_name = f"{chat.title} ({main_ch_id})"
            except Exception:
                pass

    targets = [ch for ch in channels if ch["id"] != main_ch_id]
    target_count = len(targets)

    status_str = "🟢 ACTIVE" if is_on else "🔴 PAUSED"
    tag_str = "🟢 ON (With Forward Tag)" if fwd_tag else "🔴 OFF (Clean Copy / No Tag)"
    log_str = "🟢 ON" if log_on else "🔴 OFF"

    text = (
        f"<blockquote>{pe('bolt', '⚡')} <b>Aᴜᴛᴏ-Fᴏʀᴡᴀʀᴅᴇʀ Cᴏɴᴛʀᴏʟ Pᴀɴᴇʟ</b>\n\n"
        f"• <b>System Status:</b> {status_str}\n"
        f"• <b>Forward Tag:</b> {tag_str}\n"
        f"• <b>Log Channel:</b> {log_str}\n"
        f"• <b>🎯 Main Source Channel:</b> <code>{main_ch_name}</code>\n"
        f"• <b>📡 Added Target Channels:</b> <code>{target_count}</code>\n\n"
        f"<i>💡 Only the channels you manually add in Target Channels will receive posts from the Main Channel!</i></blockquote>"
    )

    power_btn = (
        btn("Auto-Forward: ON", "af_toggle_power", "check", "🟢", ButtonStyle.SUCCESS)
        if is_on else
        btn("Auto-Forward: OFF", "af_toggle_power", "cross", "🔴", ButtonStyle.DANGER)
    )
    tag_btn = (
        btn("Forward Tag: ON", "af_toggle_tag", "check", "🏷️", ButtonStyle.SUCCESS)
        if fwd_tag else
        btn("Forward Tag: OFF", "af_toggle_tag", "cross", "🏷️", ButtonStyle.PRIMARY)
    )
    log_btn = (
        btn("Log Channel: ON", "af_toggle_log", "check", "📋", ButtonStyle.SUCCESS)
        if log_on else
        btn("Log Channel: OFF", "af_toggle_log", "cross", "📋", ButtonStyle.DANGER)
    )

    markup = InlineKeyboardMarkup([
        [power_btn, tag_btn],
        [log_btn],
        [btn("Set Main Source Channel", "af_main_menu", "bolt", "🎯", ButtonStyle.PRIMARY)],
        [btn(f"Target Channels ({target_count})", "af_target_menu", "megaphone", "📡", ButtonStyle.SUCCESS)],
        [btn("Back to Start Menu", "start_cb", "back", "⬅️")]
    ])
    return text, markup

@Client.on_message(filters.command(["forward", "panel", "settings"]) & filters.private)
async def open_af_panel_cmd(client: Client, message: Message):
    if not await is_staff(message.from_user.id):
        return
    INPUT_STATE.pop(message.from_user.id, None)
    text, markup = await build_af_dashboard(client)
    await message.reply(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_home$"))
async def open_af_panel_cb(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied! Admin only.", show_alert=True)
    INPUT_STATE.pop(query.from_user.id, None)
    text, markup = await build_af_dashboard(client)
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(af_toggle_power|af_toggle_tag|af_toggle_log)$"))
async def toggle_af_switches(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    cfg = await get_forward_settings()
    if query.data == "af_toggle_power":
        new_val = not cfg.get("is_enabled", True)
        await update_forward_setting("is_enabled", new_val)
        await query.answer(f"⚡ Auto-Forwarder {'Enabled' if new_val else 'Paused'}!", show_alert=False)
    elif query.data == "af_toggle_tag":
        new_val = not cfg.get("forward_tag", False)
        await update_forward_setting("forward_tag", new_val)
        msg = "🏷️ Forward Tag ON: Posts will show 'Forwarded from...'" if new_val else "🏷️ Forward Tag OFF: Posts will be copied cleanly without tag!"
        await query.answer(msg, show_alert=True)
    elif query.data == "af_toggle_log":
        new_val = not cfg.get("log_enabled", False)
        await update_forward_setting("log_enabled", new_val)
        await query.answer(f"📋 Log Channel {'Enabled (ON)' if new_val else 'Disabled (OFF)'}!", show_alert=False)

    text, markup = await build_af_dashboard(client)
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 2️⃣ SET MAIN SOURCE CHANNEL MENU
# ==========================================

@Client.on_callback_query(filters.regex("^af_main_menu$"))
async def main_channel_menu_ui(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    INPUT_STATE.pop(query.from_user.id, None)
    cfg = await get_forward_settings()
    main_id = cfg.get("main_channel")
    
    main_info = "None"
    if main_id:
        try:
            chat = await client.get_chat(main_id)
            main_info = f"{chat.title} (<code>{main_id}</code>)"
        except Exception:
            main_info = f"<code>{main_id}</code>"

    text = (
        f"<blockquote>{pe('bolt', '🎯')} <b>Mᴀɪɴ Sᴏᴜʀᴄᴇ Cʜᴀɴɴᴇʟ Sᴇᴛᴛɪɴɢs</b>\n\n"
        f"• <b>Current Main Channel:</b> {main_info}\n\n"
        f"<i>💡 Whatever you post in the Main Channel will be forwarded to your added Target Channels.</i></blockquote>"
    )
    buttons = [
        [btn("Set / Change Main Channel", "af_set_main_input", "check", "➕", ButtonStyle.SUCCESS)]
    ]
    if main_id:
        buttons.append([btn("Remove Main Channel", "af_unset_main", "trash", "🗑️", ButtonStyle.DANGER)])
    buttons.append([btn("Back to Panel", "af_home", "back", "⬅️")])

    try:
        await query.message.edit_caption(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_set_main_input$"))
async def prompt_set_main_channel(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    INPUT_STATE[query.from_user.id] = "SET_MAIN_CHANNEL"
    text = (
        f"<blockquote>{pe('bolt', '🎯')} <b>Sᴇᴛ Mᴀɪɴ Sᴏᴜʀᴄᴇ Cʜᴀɴɴᴇʟ</b>\n\n"
        f"1. Make sure the bot is <b>Admin</b> in your Main Channel.\n"
        f"2. <b>Forward any message</b> from that channel here, OR send its <b>Channel ID</b> (e.g. <code>-100123456789</code>):</blockquote>"
    )
    markup = InlineKeyboardMarkup([[btn("Cancel", "af_main_menu", "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_unset_main$"))
async def unset_main_channel_cb(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    await update_forward_setting("main_channel", None)
    await query.answer("🗑️ Main Channel Removed!", show_alert=True)
    await main_channel_menu_ui(client, query)


# ==========================================
# 3️⃣ TARGET CHANNELS SUB-MENU (ADD | REMOVE | VIEW)
# ==========================================

@Client.on_callback_query(filters.regex("^af_target_menu$"))
async def target_channels_submenu(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    INPUT_STATE.pop(query.from_user.id, None)
    channels = await get_all_channels()
    cfg = await get_forward_settings()
    main_id = cfg.get("main_channel")
    targets = [ch for ch in channels if ch["id"] != main_id]

    text = (
        f"<blockquote>{pe('megaphone', '📡')} <b>Tᴀʀɢᴇᴛ Cʜᴀɴɴᴇʟs Mᴀɴᴀɢᴇʀ</b>\n\n"
        f"• <b>Total Added Target Channels:</b> <code>{len(targets)}</code>\n\n"
        f"• <b>➕ Add:</b> Add a new target channel via Forward or ID.\n"
        f"• <b>➖ Remove:</b> Click any channel from the list to remove it.\n"
        f"• <b>👁️ View:</b> Click any channel to generate a <b>5-Min (1 Person Limit)</b> invite link!</blockquote>"
    )

    markup = InlineKeyboardMarkup([
        [
            btn("Add", "af_add_ch", "check", "➕", ButtonStyle.SUCCESS),
            btn("Remove", "af_rem_list_0", "trash", "➖", ButtonStyle.DANGER)
        ],
        [btn(f"View Channels ({len(targets)})", "af_view_list_0", "bolt", "👁️", ButtonStyle.PRIMARY)],
        [btn("Back to Panel", "af_home", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_add_ch$"))
async def manual_add_channel_prompt(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    INPUT_STATE[query.from_user.id] = "ADD_TARGET_CHANNEL"
    text = (
        f"<blockquote>{pe('check', '➕')} <b>Aᴅᴅ Tᴀʀɢᴇᴛ Cʜᴀɴɴᴇʟ</b>\n\n"
        f"1. Make sure the bot is <b>Admin</b> in the channel.\n"
        f"2. <b>Forward any message</b> from that channel here, OR send its <b>Channel ID</b> (e.g. <code>-100123456789</code>):</blockquote>"
    )
    markup = InlineKeyboardMarkup([[btn("Cancel", "af_target_menu", "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_rem_list_"))
async def remove_target_list_ui(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    page = int(query.data.split("_")[-1])
    channels = await get_all_channels()
    cfg = await get_forward_settings()
    main_id = cfg.get("main_channel")
    targets = [ch for ch in channels if ch["id"] != main_id]

    if not targets:
        return await query.answer("❌ No Target Channels added yet!", show_alert=True)

    total_pages = math.ceil(len(targets) / 8)
    if page >= total_pages:
        page = max(0, total_pages - 1)
    chunk = targets[page * 8 : (page + 1) * 8]

    buttons = []
    for ch in chunk:
        buttons.append([
            btn(f"{ch['title'][:22]}", f"af_del_ch_{ch['id']}_{page}", "trash", "🗑️", ButtonStyle.DANGER)
        ])

    nav = []
    if page > 0:
        nav.append(btn("Prev", f"af_rem_list_{page-1}", "back", "⬅️"))
    if page < total_pages - 1:
        nav.append(btn("Next", f"af_rem_list_{page+1}", "bolt", "➡️"))
    if nav:
        buttons.append(nav)

    buttons.append([btn("Back to Target Menu", "af_target_menu", "back", "⬅️")])

    text = (
        f"<blockquote>{pe('trash', '➖')} <b>Rᴇᴍᴏᴠᴇ Tᴀʀɢᴇᴛ Cʜᴀɴɴᴇʟ ({len(targets)})</b>\n\n"
        f"Tap on any channel below to immediately <b>remove</b> it from your Target Channels list:</blockquote>"
    )
    try:
        await query.message.edit_caption(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_del_ch_"))
async def execute_remove_target_ch(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    parts = query.data.split("_")
    ch_id = int(parts[3])
    page = int(parts[4])
    await delete_channel(ch_id)
    await query.answer("🗑️ Channel Removed from Targets!", show_alert=True)

    channels = await get_all_channels()
    cfg = await get_forward_settings()
    targets = [ch for ch in channels if ch["id"] != cfg.get("main_channel")]
    if not targets:
        return await target_channels_submenu(client, query)

    query.data = f"af_rem_list_{page}"
    await remove_target_list_ui(client, query)

@Client.on_callback_query(filters.regex("^af_view_list_"))
async def view_target_list_ui(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    page = int(query.data.split("_")[-1])
    channels = await get_all_channels()
    cfg = await get_forward_settings()
    main_id = cfg.get("main_channel")
    targets = [ch for ch in channels if ch["id"] != main_id]

    if not targets:
        return await query.answer("❌ No Target Channels added yet!", show_alert=True)

    total_pages = math.ceil(len(targets) / 8)
    if page >= total_pages:
        page = max(0, total_pages - 1)
    chunk = targets[page * 8 : (page + 1) * 8]

    buttons = []
    for ch in chunk:
        buttons.append([
            btn(f"{ch['title'][:24]}", f"af_genlink_{ch['id']}_{page}", "bolt", "📣", ButtonStyle.PRIMARY)
        ])

    nav = []
    if page > 0:
        nav.append(btn("Prev", f"af_view_list_{page-1}", "back", "⬅️"))
    if page < total_pages - 1:
        nav.append(btn("Next", f"af_view_list_{page+1}", "bolt", "➡️"))
    if nav:
        buttons.append(nav)

    buttons.append([btn("Back to Target Menu", "af_target_menu", "back", "⬅️")])

    text = (
        f"<blockquote>{pe('bolt', '👁️')} <b>Vɪᴇᴡ Tᴀʀɢᴇᴛ Cʜᴀɴɴᴇʟs ({len(targets)})</b>\n\n"
        f"Tap on any channel below to generate an instant <b>Invite Link</b>\n"
        f"<i>(⏱️ Expires in 5 Minutes • 👤 1 Person Limit)</i></blockquote>"
    )
    try:
        await query.message.edit_caption(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_genlink_"))
async def generate_5min_1user_link(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    parts = query.data.split("_")
    ch_id = int(parts[2])
    page = int(parts[3])

    await query.answer("🔗 Generating 5-Min (1 User) Invite Link...", show_alert=False)

    try:
        chat = await client.get_chat(ch_id)
        ch_title = chat.title
        await save_channel(ch_id, ch_title)
        
        expire_time = datetime.now() + timedelta(minutes=5)
        invite = await client.create_chat_invite_link(
            chat_id=ch_id,
            name="5Min-1User-View",
            expire_date=expire_time,
            member_limit=1
        )
        link_url = invite.invite_link
    except Exception as e:
        return await query.answer(f"❌ Failed to create link! Check Bot's 'Invite Users' admin permission.\n({e})", show_alert=True)

    text = (
        f"<blockquote>{pe('check', '🔗')} <b>Iɴᴠɪᴛᴇ Lɪɴᴋ Gᴇɴᴇʀᴀᴛᴇᴅ!</b>\n\n"
        f"• <b>📣 Channel:</b> {ch_title}\n"
        f"• <b>🆔 ID:</b> <code>{ch_id}</code>\n"
        f"• <b>⏱️ Expires In:</b> <code>5 Minutes</code>\n"
        f"• <b>👤 Member Limit:</b> <code>1 Person</code>\n\n"
        f"<b>🔗 Link:</b> {link_url}</blockquote>"
    )
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("🚀 Join / Open Channel", url=link_url, style=ButtonStyle.SUCCESS)],
        [btn("Back to View List", f"af_view_list_{page}", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 4️⃣ ADMIN MANAGEMENT (INLINE + COMMANDS)
# ==========================================

@Client.on_callback_query(filters.regex("^af_admins$"))
async def af_admins_ui(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id):
        return await query.answer("🚫 Access Denied!", show_alert=True)
    INPUT_STATE.pop(query.from_user.id, None)
    admins = await list_admins()
    text = (
        f"<blockquote>{pe('shield', '👥')} <b>Bᴏᴛ Aᴅᴍɪɴs ({len(admins)})</b>\n\n"
        f"<b>👑 Owner:</b> <code>{OWNER_ID}</code>\n"
        f"<b>🛡️ Added Admins:</b>\n" +
        ("\n".join([f"• <code>{a}</code>" for a in admins]) if admins else "<i>No extra admins added.</i>") +
        "\n\n<i>💡 Commands: /addadmin [ID] or /deladmin [ID]</i></blockquote>"
    )
    markup = InlineKeyboardMarkup([
        [btn("Add Admin", "af_add_admin", "check", "➕", ButtonStyle.SUCCESS),
         btn("Remove Admin", "af_rem_admin", "cross", "➖", ButtonStyle.DANGER)],
        [btn("Back to Home", "start_cb", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(af_add_admin|af_rem_admin)$"))
async def af_ask_admin_id(client: Client, query: CallbackQuery):
    if query.from_user.id != OWNER_ID:
        return await query.answer("🚫 Only Bot Owner can add or remove admins!", show_alert=True)
    INPUT_STATE[query.from_user.id] = query.data
    prompt = (
        f"<blockquote>{pe('check', '➕')} <b>Aᴅᴅ Nᴇᴡ Aᴅᴍɪɴ</b>\n\nSend the <b>User ID</b> of the user to make Admin:</blockquote>"
        if query.data == "af_add_admin" else
        f"<blockquote>{pe('cross', '➖')} <b>Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ</b>\n\nSend the <b>User ID</b> of the Admin to remove:</blockquote>"
    )
    markup = InlineKeyboardMarkup([[btn("Cancel", "af_admins", "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(prompt, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(prompt, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_message(filters.command(["addadmin", "deladmin", "removeadmin"]) & filters.private & filters.user(OWNER_ID))
async def admin_commands(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply(
            f"<blockquote>{pe('cross', '⚠️')} <b>Usage:</b>\n<code>/addadmin [User_ID]</code>\n<code>/deladmin [User_ID]</code></blockquote>",
            parse_mode=ParseMode.HTML
        )
    try:
        target_id = int(message.command[1])
    except ValueError:
        return await message.reply("❌ Invalid User ID!")

    if message.command[0].lower() == "addadmin":
        await add_admin(target_id)
        await message.reply(f"<blockquote>{pe('check', '✅')} <b>Added <code>{target_id}</code> as Admin!</b></blockquote>", parse_mode=ParseMode.HTML)
    else:
        await remove_admin(target_id)
        await message.reply(f"<blockquote>{pe('trash', '🗑️')} <b>Removed <code>{target_id}</code> from Admins!</b></blockquote>", parse_mode=ParseMode.HTML)


# ==========================================
# 5️⃣ CATCH MANUAL INPUTS (CHANNELS & ADMINS)
# ==========================================

@Client.on_message(filters.private & ~filters.command(["start", "help", "panel", "forward", "settings", "broadcast", "addadmin", "deladmin", "removeadmin", "sysinfo"]), group=-2)
async def catch_manual_inputs(client: Client, message: Message):
    uid = message.from_user.id
    if uid not in INPUT_STATE:
        return
    if not await is_staff(uid):
        INPUT_STATE.pop(uid, None)
        return

    state = INPUT_STATE.pop(uid)

    if state in ["ADD_TARGET_CHANNEL", "SET_MAIN_CHANNEL"]:
        ch_id = None
        if message.forward_from_chat:
            ch_id = message.forward_from_chat.id
        elif message.text and message.text.strip().lstrip("-").isdigit():
            ch_id = int(message.text.strip())

        if not ch_id:
            back_cb = "af_target_menu" if state == "ADD_TARGET_CHANNEL" else "af_main_menu"
            markup = InlineKeyboardMarkup([[btn("Back", back_cb, "back", "⬅️")]])
            await message.reply(
                f"<blockquote>{pe('cross', '❌')} <b>Invalid Input!</b>\nPlease forward a post from the channel or send a valid Channel ID (<code>-100...</code>).</blockquote>",
                reply_markup=markup,
                parse_mode=ParseMode.HTML
            )
            return message.stop_propagation()

        try:
            chat = await client.get_chat(ch_id)
            ch_title = chat.title or f"Channel {ch_id}"
            bot_member = await client.get_chat_member(ch_id, "me")
            if str(bot_member.status) not in ["ChatMemberStatus.ADMINISTRATOR", "ChatMemberStatus.OWNER", "administrator", "creator"]:
                raise Exception("Bot is not an Administrator in this channel.")
        except Exception as e:
            back_cb = "af_target_menu" if state == "ADD_TARGET_CHANNEL" else "af_main_menu"
            markup = InlineKeyboardMarkup([[btn("Back", back_cb, "back", "⬅️")]])
            await message.reply(
                f"<blockquote>{pe('cross', '❌')} <b>Cannot Add Channel!</b>\nMake sure the bot is added as an <b>Admin</b> in that channel first.\n\n<code>{e}</code></blockquote>",
                reply_markup=markup,
                parse_mode=ParseMode.HTML
            )
            return message.stop_propagation()

        if state == "SET_MAIN_CHANNEL":
            await update_forward_setting("main_channel", ch_id)
            markup = InlineKeyboardMarkup([[btn("Back to Panel", "af_home", "back", "⬅️", ButtonStyle.PRIMARY)]])
            await message.reply(
                f"<blockquote>{pe('check', '🎯')} <b>Mᴀɪɴ Sᴏᴜʀᴄᴇ Cʜᴀɴɴᴇʟ Sᴇᴛ!</b>\n\n"
                f"• <b>Channel:</b> {ch_title}\n"
                f"• <b>ID:</b> <code>{ch_id}</code></blockquote>",
                reply_markup=markup,
                parse_mode=ParseMode.HTML
            )
        else:
            await save_channel(ch_id, ch_title)
            markup = InlineKeyboardMarkup([
                [btn("Add Another", "af_add_ch", "check", "➕", ButtonStyle.SUCCESS),
                 btn("Target Menu", "af_target_menu", "megaphone", "📡", ButtonStyle.PRIMARY)]
            ])
            await message.reply(
                f"<blockquote>{pe('check', '✅')} <b>Tᴀʀɢᴇᴛ Cʜᴀɴɴᴇʟ Aᴅᴅᴇᴅ!</b>\n\n"
                f"• <b>Channel:</b> {ch_title}\n"
                f"• <b>ID:</b> <code>{ch_id}</code></blockquote>",
                reply_markup=markup,
                parse_mode=ParseMode.HTML
            )
        return message.stop_propagation()

    elif state in ["af_add_admin", "af_rem_admin"]:
        try:
            target_id = int(message.text.strip())
        except Exception:
            await message.reply("❌ Invalid User ID!")
            return message.stop_propagation()

        markup = InlineKeyboardMarkup([[btn("Back to Admins", "af_admins", "back", "⬅️")]])
        if state == "af_add_admin":
            await add_admin(target_id)
            await message.reply(f"<blockquote>{pe('check', '✅')} <b>Added <code>{target_id}</code> as Admin!</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
        else:
            await remove_admin(target_id)
            await message.reply(f"<blockquote>{pe('trash', '🗑️')} <b>Removed <code>{target_id}</code> from Admins!</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
        return message.stop_propagation()


# ==========================================
# 6️⃣ REAL-TIME MAIN CHANNEL -> TARGET CHANNELS FORWARDER
# ==========================================

@Client.on_message(filters.channel, group=5)
async def auto_forward_channel_post(client: Client, message: Message):
    cfg = await get_forward_settings()
    
    if not cfg.get("is_enabled", True):
        return
    main_ch_id = cfg.get("main_channel")
    if not main_ch_id or message.chat.id != main_ch_id:
        return

    all_channels = await get_all_channels()
    target_ids = [ch["id"] for ch in all_channels if ch["id"] != main_ch_id]
    if not target_ids:
        return

    use_forward_tag = cfg.get("forward_tag", False)
    success, failed = 0, 0

    for target_id in target_ids:
        try:
            if use_forward_tag:
                await message.forward(chat_id=target_id)
            else:
                # FIXED: Text aur Media ko alag-alag handle kiya taaki premium emoji barkarar rahe!
                if message.text:
                    await client.send_message(
                        chat_id=target_id, 
                        text=message.text.html, 
                        reply_markup=message.reply_markup, 
                        parse_mode=ParseMode.HTML
                    )
                else:
                    await message.copy(
                        chat_id=target_id, 
                        caption=message.caption.html if message.caption else "", 
                        reply_markup=message.reply_markup, 
                        parse_mode=ParseMode.HTML
                    )
            success += 1
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)
            try:
                if use_forward_tag:
                    await message.forward(chat_id=target_id)
                else:
                    if message.text:
                        await client.send_message(chat_id=target_id, text=message.text.html, reply_markup=message.reply_markup, parse_mode=ParseMode.HTML)
                    else:
                        await message.copy(chat_id=target_id, caption=message.caption.html if message.caption else "", reply_markup=message.reply_markup, parse_mode=ParseMode.HTML)
                success += 1
            except Exception:
                failed += 1
        except (ChatAdminRequired, ChannelPrivate):
            failed += 1
        except Exception as e:
            print(f"[AutoForward Error] Target {target_id}: {e}")
            failed += 1

        await asyncio.sleep(0.25)

    if cfg.get("log_enabled", False) and LOG_CHANNEL and (success > 0 or failed > 0):
        mode_str = "Forwarded (With Tag)" if use_forward_tag else "Copied (Clean, Emojis Retained)"
        try:
            await client.send_message(
                LOG_CHANNEL,
                f"<blockquote>{pe('bolt', '⚡')} <b>Aᴜᴛᴏ-Fᴏʀᴡᴀʀᴅ Rᴇᴘᴏʀᴛ</b>\n\n"
                f"• <b>Source:</b> <code>{main_ch_id}</code>\n"
                f"• <b>Mode:</b> {mode_str}\n"
                f"• <b>Delivered:</b> <code>{success}</code> channels\n"
                f"• <b>Failed:</b> <code>{failed}</code></blockquote>",
                parse_mode=ParseMode.HTML
            )
        except Exception:
            pass
