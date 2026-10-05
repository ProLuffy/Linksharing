import math
import asyncio
from pyrogram import Client, filters
from pyrogram.types import (
    Message, ChatMemberUpdated, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from pyrogram.enums import ChatMemberStatus, ParseMode, ButtonStyle
from pyrogram.errors import FloodWait, ChatAdminRequired, ChannelPrivate

from database.database import (
    save_channel, delete_channel, get_all_channels,
    get_forward_settings, update_forward_setting,
    add_admin, remove_admin, list_admins
)
from helper_func import is_owner_or_admin
from config import OWNER_ID, LOG_CHANNEL
from plugins.start import EMOJI, pe, btn

# FSM State for manual channel/admin addition
INPUT_STATE = {}

# ==========================================
# 1️⃣ AUTO-DETECT CHANNEL WHEN BOT IS MADE ADMIN
# ==========================================

@Client.on_chat_member_updated(filters.channel)
async def auto_detect_channel(client: Client, update: ChatMemberUpdated):
    bot = await client.get_me()
    new_member = update.new_chat_member
    if not new_member or new_member.user.id != bot.id:
        return

    chat_id = update.chat.id
    chat_title = update.chat.title or f"Channel {chat_id}"

    if new_member.status == ChatMemberStatus.ADMINISTRATOR:
        await save_channel(chat_id, chat_title)
        if LOG_CHANNEL:
            try:
                await client.send_message(
                    LOG_CHANNEL,
                    f"<blockquote>{pe('check', '✅')} <b>Cʜᴀɴɴᴇʟ Cᴏɴɴᴇᴄᴛᴇᴅ!</b>\n\n"
                    f"<b>📣 Name:</b> {chat_title}\n"
                    f"<b>🆔 ID:</b> <code>{chat_id}</code></blockquote>",
                    parse_mode=ParseMode.HTML
                )
            except Exception:
                pass

    elif new_member.status in [ChatMemberStatus.LEFT, ChatMemberStatus.BANNED]:
        await delete_channel(chat_id)
        if LOG_CHANNEL:
            try:
                await client.send_message(
                    LOG_CHANNEL,
                    f"<blockquote>{pe('cross', '❌')} <b>Cʜᴀɴɴᴇʟ Dɪsᴄᴏɴɴᴇᴄᴛᴇᴅ!</b>\n\n"
                    f"<b>📣 Name:</b> {chat_title}\n"
                    f"<b>🆔 ID:</b> <code>{chat_id}</code></blockquote>",
                    parse_mode=ParseMode.HTML
                )
            except Exception:
                pass


# ==========================================
# 2️⃣ INLINE AUTO-FORWARDER DASHBOARD
# ==========================================

async def build_af_dashboard():
    cfg = await get_forward_settings()
    channels = await get_all_channels()
    
    is_on = cfg.get("is_enabled", True)
    fwd_tag = cfg.get("forward_tag", False)
    main_ch_id = cfg.get("main_channel")

    main_ch_name = "Not Set (Click Below)"
    target_count = 0
    for ch in channels:
        if ch["id"] == main_ch_id:
            main_ch_name = f"{ch['title']} ({ch['id']})"
        else:
            target_count += 1

    status_str = "🟢 ACTIVE" if is_on else "🔴 PAUSED"
    tag_str = "🟢 ON (With Forward Tag)" if fwd_tag else "🔴 OFF (Clean Copy / No Tag)"

    text = (
        f"<blockquote>{pe('bolt', '⚡')} <b>Aᴜᴛᴏ-Fᴏʀᴡᴀʀᴅᴇʀ Cᴏɴᴛʀᴏʟ Pᴀɴᴇʟ</b>\n\n"
        f"• <b>System Status:</b> {status_str}\n"
        f"• <b>Forward Tag:</b> {tag_str}\n"
        f"• <b>🎯 Main Source Channel:</b> <code>{main_ch_name}</code>\n"
        f"• <b>📡 Target Channels:</b> <code>{target_count}</code> connected\n\n"
        f"<i>💡 Anything posted in the Main Channel will automatically be sent to all {target_count} Target Channels!</i></blockquote>"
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

    markup = InlineKeyboardMarkup([
        [power_btn, tag_btn],
        [btn("Set Main Source Channel", "af_set_main_0", "bolt", "🎯", ButtonStyle.PRIMARY)],
        [
            btn(f"Target Channels ({target_count})", "af_targets_0", "megaphone", "📡"),
            btn("Add Channel", "af_add_ch", "check", "➕", ButtonStyle.SUCCESS)
        ],
        [btn("Back to Start Menu", "start_cb", "back", "⬅️")]
    ])
    return text, markup

@Client.on_message(filters.command(["forward", "panel", "settings"]) & filters.private & is_owner_or_admin)
async def open_af_panel_cmd(client: Client, message: Message):
    text, markup = await build_af_dashboard()
    await message.reply(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_home$") & is_owner_or_admin)
async def open_af_panel_cb(client: Client, query: CallbackQuery):
    INPUT_STATE.pop(query.from_user.id, None)
    text, markup = await build_af_dashboard()
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(af_toggle_power|af_toggle_tag)$") & is_owner_or_admin)
async def toggle_af_switches(client: Client, query: CallbackQuery):
    cfg = await get_forward_settings()
    if query.data == "af_toggle_power":
        new_val = not cfg.get("is_enabled", True)
        await update_forward_setting("is_enabled", new_val)
        await query.answer(f"⚡ Auto-Forwarder {'Enabled' if new_val else 'Paused'}!", show_alert=False)
    else:
        new_val = not cfg.get("forward_tag", False)
        await update_forward_setting("forward_tag", new_val)
        msg = "🏷️ Forward Tag ON: Posts will show 'Forwarded from...'" if new_val else "🏷️ Forward Tag OFF: Posts will be copied cleanly without tag!"
        await query.answer(msg, show_alert=True)

    text, markup = await build_af_dashboard()
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 3️⃣ SELECT MAIN SOURCE CHANNEL (INLINE PAGINATION)
# ==========================================

@Client.on_callback_query(filters.regex("^af_set_main_") & is_owner_or_admin)
async def select_main_channel_ui(client: Client, query: CallbackQuery):
    page = int(query.data.split("_")[-1])
    channels = await get_all_channels()
    cfg = await get_forward_settings()
    main_id = cfg.get("main_channel")

    if not channels:
        return await query.answer("❌ No channels connected yet! Add the bot as Admin in your channels first.", show_alert=True)

    total_pages = math.ceil(len(channels) / 8)
    chunk = channels[page * 8 : (page + 1) * 8]

    buttons = []
    for ch in chunk:
        is_main = (ch["id"] == main_id)
        label = f"🎯 {ch['title']} (Active Main)" if is_main else f"📣 {ch['title']}"
        style = ButtonStyle.SUCCESS if is_main else None
        buttons.append([InlineKeyboardButton(label, callback_data=f"af_pick_main_{ch['id']}_{page}", style=style)])

    nav = []
    if page > 0:
        nav.append(btn("Prev", f"af_set_main_{page-1}", "back", "⬅️"))
    if page < total_pages - 1:
        nav.append(btn("Next", f"af_set_main_{page+1}", "bolt", "➡️"))
    if nav:
        buttons.append(nav)

    if main_id:
        buttons.append([btn("Unset Main Channel", "af_unset_main", "cross", "✖️", ButtonStyle.DANGER)])
    buttons.append([btn("Back to Panel", "af_home", "back", "⬅️")])

    text = (
        f"<blockquote>{pe('bolt', '🎯')} <b>Sᴇʟᴇᴄᴛ Mᴀɪɴ Sᴏᴜʀᴄᴇ Cʜᴀɴɴᴇʟ</b>\n\n"
        f"Click on a channel below to make it your <b>Main Channel</b>.\n"
        f"Whenever you post in the Main Channel, the bot will forward it to all other connected channels!</blockquote>"
    )
    try:
        await query.message.edit_caption(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_pick_main_") & is_owner_or_admin)
async def pick_main_channel_cb(client: Client, query: CallbackQuery):
    parts = query.data.split("_")
    ch_id = int(parts[3])
    page = int(parts[4])
    await update_forward_setting("main_channel", ch_id)
    await query.answer("🎯 Main Source Channel Updated!", show_alert=False)
    query.data = f"af_set_main_{page}"
    await select_main_channel_ui(client, query)

@Client.on_callback_query(filters.regex("^af_unset_main$") & is_owner_or_admin)
async def unset_main_channel_cb(client: Client, query: CallbackQuery):
    await update_forward_setting("main_channel", None)
    await query.answer("✖️ Main Channel Unset!", show_alert=False)
    query.data = "af_set_main_0"
    await select_main_channel_ui(client, query)


# ==========================================
# 4️⃣ MANAGE TARGET CHANNELS & MANUAL ADD
# ==========================================

@Client.on_callback_query(filters.regex("^af_targets_") & is_owner_or_admin)
async def manage_target_channels_ui(client: Client, query: CallbackQuery):
    page = int(query.data.split("_")[-1])
    channels = await get_all_channels()
    cfg = await get_forward_settings()
    main_id = cfg.get("main_channel")

    targets = [ch for ch in channels if ch["id"] != main_id]
    if not targets:
        return await query.answer("📡 No target channels found! Add the bot as Admin to more channels.", show_alert=True)

    total_pages = math.ceil(len(targets) / 8)
    chunk = targets[page * 8 : (page + 1) * 8]

    buttons = []
    for ch in chunk:
        buttons.append([
            InlineKeyboardButton(f"📡 {ch['title'][:18]}", callback_data="af_noop"),
            btn("Remove", f"af_del_ch_{ch['id']}_{page}", "trash", "🗑️", ButtonStyle.DANGER)
        ])

    nav = []
    if page > 0:
        nav.append(btn("Prev", f"af_targets_{page-1}", "back", "⬅️"))
    if page < total_pages - 1:
        nav.append(btn("Next", f"af_targets_{page+1}", "bolt", "➡️️"))
    if nav:
        buttons.append(nav)

    buttons.append([btn("Refresh Names", "af_refresh_names", "gear", "🔄", ButtonStyle.PRIMARY)])
    buttons.append([btn("Back to Panel", "af_home", "back", "⬅️")])

    text = (
        f"<blockquote>{pe('megaphone', '📡')} <b>Tᴀʀɢᴇᴛ Cʜᴀɴɴᴇʟs Lɪsᴛ ({len(targets)})</b>\n\n"
        f"All posts from your Main Channel will be sent to these channels.\n"
        f"Click <b>🗑️️ Remove</b> next to any channel to disconnect it.</blockquote>"
    )
    try:
        await query.message.edit_caption(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_noop$"))
async def noop_cb(client: Client, query: CallbackQuery):
    await query.answer("📡 Active Target Channel")

@Client.on_callback_query(filters.regex("^af_del_ch_") & is_owner_or_admin)
async def remove_target_ch_cb(client: Client, query: CallbackQuery):
    parts = query.data.split("_")
    ch_id = int(parts[3])
    page = int(parts[4])
    await delete_channel(ch_id)
    await query.answer("🗑️ Channel Removed!", show_alert=False)
    query.data = f"af_targets_{page}"
    await manage_target_channels_ui(client, query)

@Client.on_callback_query(filters.regex("^af_refresh_names$") & is_owner_or_admin)
async def refresh_channel_names_cb(client: Client, query: CallbackQuery):
    await query.answer("🔄 Refreshing channel titles...", show_alert=False)
    channels = await get_all_channels()
    for ch in channels:
        try:
            chat = await client.get_chat(ch["id"])
            await save_channel(ch["id"], chat.title)
        except Exception:
            pass
    query.data = "af_targets_0"
    await manage_target_channels_ui(client, query)

@Client.on_callback_query(filters.regex("^af_add_ch$") & is_owner_or_admin)
async def manual_add_channel_prompt(client: Client, query: CallbackQuery):
    INPUT_STATE[query.from_user.id] = "ADD_CHANNEL"
    text = (
        f"<blockquote>{pe('check', '➕')} <b>Aᴅᴅ Cʜᴀɴɴᴇʟ Mᴀɴᴜᴀʟʟʏ</b>\n\n"
        f"1. Make sure the bot is <b>Admin</b> in your channel.\n"
        f"2. <b>Forward any message</b> from that channel here, OR send its <b>Channel ID</b> (e.g. <code>-100123456789</code>):</blockquote>"
    )
    markup = InlineKeyboardMarkup([[btn("Cancel", "af_home", "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 5️⃣ ADMIN MANAGEMENT (INLINE)
# ==========================================

@Client.on_callback_query(filters.regex("^af_admins$") & is_owner_or_admin)
async def af_admins_ui(client: Client, query: CallbackQuery):
    INPUT_STATE.pop(query.from_user.id, None)
    admins = await list_admins()
    text = (
        f"<blockquote>{pe('shield', '👥')} <b>Bᴏᴛ Aᴅᴍɪɴs ({len(admins)})</b>\n\n"
        f"<b>👑 Owner:</b> <code>{OWNER_ID}</code>\n"
        f"<b>🛡️ Admins:</b>\n" +
        ("\n".join([f"• <code>{a}</code>" for a in admins]) if admins else "<i>No extra admins added.</i>") +
        "</blockquote>"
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

@Client.on_callback_query(filters.regex("^(af_add_admin|af_rem_admin)$") & is_owner_or_admin)
async def af_ask_admin_id(client: Client, query: CallbackQuery):
    if query.from_user.id != OWNER_ID:
        return await query.answer("🚫 Only Bot Owner can manage admins!", show_alert=True)
    INPUT_STATE[query.from_user.id] = query.data
    prompt = "Send User ID to <b>ADD</b> as Admin:" if query.data == "af_add_admin" else "Send User ID to <b>REMOVE</b> from Admins:"
    markup = InlineKeyboardMarkup([[btn("Cancel", "af_admins", "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(f"<blockquote>{prompt}</blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(f"<blockquote>{prompt}</blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_message(filters.private & is_owner_or_admin, group=-2)
async def catch_manual_inputs(client: Client, message: Message):
    uid = message.from_user.id
    if uid not in INPUT_STATE:
        return
    state = INPUT_STATE.pop(uid)

    if state == "ADD_CHANNEL":
        ch_id = None
        ch_title = None
        if message.forward_from_chat:
            ch_id = message.forward_from_chat.id
            ch_title = message.forward_from_chat.title
        elif message.text and message.text.strip().lstrip("-").isdigit():
            ch_id = int(message.text.strip())

        if not ch_id:
            await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Invalid Input! Forward a channel post or send a valid Channel ID (-100...).</b></blockquote>", parse_mode=ParseMode.HTML)
            return message.stop_propagation()

        try:
            chat = await client.get_chat(ch_id)
            ch_title = chat.title
        except Exception as e:
            await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Bot cannot access this channel! Make sure the bot is Admin there first.</b>\n<code>{e}</code></blockquote>", parse_mode=ParseMode.HTML)
            return message.stop_propagation()

        await save_channel(ch_id, ch_title)
        text, markup = await build_af_dashboard()
        await message.reply(
            f"<blockquote>{pe('check', '✅')} <b>Added Channel:</b> {ch_title} (<code>{ch_id}</code>)</blockquote>",
            parse_mode=ParseMode.HTML
        )
        await message.reply(text, reply_markup=markup, parse_mode=ParseMode.HTML)
        return message.stop_propagation()

    elif state in ["af_add_admin", "af_rem_admin"]:
        try:
            target_id = int(message.text.strip())
        except Exception:
            await message.reply("❌ Invalid User ID!")
            return message.stop_propagation()

        if state == "af_add_admin":
            await add_admin(target_id)
            await message.reply(f"<blockquote>{pe('check', '✅')} <b>Added <code>{target_id}</code> as Admin!</b></blockquote>", parse_mode=ParseMode.HTML)
        else:
            await remove_admin(target_id)
            await message.reply(f"<blockquote>{pe('trash', '🗑️')} <b>Removed <code>{target_id}</code> from Admins!</b></blockquote>", parse_mode=ParseMode.HTML)
        return message.stop_propagation()


# ==========================================
# 6️⃣ REAL-TIME MAIN CHANNEL -> ALL CHANNELS FORWARDER
# ==========================================

@Client.on_message(filters.channel, group=5)
async def auto_forward_channel_post(client: Client, message: Message):
    cfg = await get_forward_settings()
    
    # 1. Check if Auto-Forwarder is ON and Main Channel matches current channel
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
                # 🏷️ Forward WITH tag ("Forwarded from Main Channel")
                await message.forward(chat_id=target_id)
            else:
                # 🪄 Copy WITHOUT tag (Preserves caption, media & inline buttons!)
                await message.copy(chat_id=target_id, reply_markup=message.reply_markup)
            success += 1
        except FloodWait as e:
            await asyncio.sleep(e.value + 1)
            try:
                if use_forward_tag:
                    await message.forward(chat_id=target_id)
                else:
                    await message.copy(chat_id=target_id, reply_markup=message.reply_markup)
                success += 1
            except Exception:
                failed += 1
        except (ChatAdminRequired, ChannelPrivate):
            # Bot was removed from this target channel
            await delete_channel(target_id)
            failed += 1
        except Exception as e:
            print(f"[AutoForward Error] Target {target_id}: {e}")
            failed += 1

        await asyncio.sleep(0.25)

    if LOG_CHANNEL and (success > 0 or failed > 0):
        mode_str = "Forwarded (With Tag)" if use_forward_tag else "Copied (No Tag)"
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
            
