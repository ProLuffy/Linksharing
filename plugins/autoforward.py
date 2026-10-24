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
    add_ch_to_list, rem_ch_from_list,
    add_admin, remove_admin, list_admins
)
from config import OWNER_ID, LOG_CHANNEL
from plugins.start import EMOJI, pe, btn, is_staff

INPUT_STATE = {}

# ==========================================
# 1️⃣ AUTO-FORWARDER DASHBOARD (MULTI-CHANNEL)
# ==========================================

async def build_af_dashboard(client: Client = None):
    cfg = await get_forward_settings()
    
    is_on = cfg.get("is_enabled", True)
    fwd_tag = cfg.get("forward_tag", False)
    log_on = cfg.get("log_enabled", False)
    
    main_chs = cfg.get("main_channels", [])
    target_chs = cfg.get("target_channels", [])

    status_str = "🟢 ACTIVE" if is_on else "🔴 PAUSED"
    tag_str = "🟢 ON (With Forward Tag)" if fwd_tag else "🔴 OFF (Clean Copy / No Tag)"
    log_str = "🟢 ON" if log_on else "🔴 OFF"

    text = (
        f"<blockquote>{pe('bolt', '⚡')} <b>Aᴜᴛᴏ-Fᴏʀᴡᴀʀᴅᴇʀ Cᴏɴᴛʀᴏʟ Pᴀɴᴇʟ</b>\n\n"
        f"• <b>System Status:</b> {status_str}\n"
        f"• <b>Forward Tag:</b> {tag_str}\n"
        f"• <b>Log Channel:</b> {log_str}\n\n"
        f"• <b>🎯 Main Source Channels:</b> <code>{len(main_chs)} Connected</code>\n"
        f"• <b>📡 Added Target Channels:</b> <code>{len(target_chs)} Connected</code>\n\n"
        f"<i>💡 Any post in ANY of the Main Channels will be blasted to ALL Target Channels!</i></blockquote>"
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
        [btn(f"Main Channels ({len(main_chs)})", "af_main_menu", "bolt", "🎯", ButtonStyle.PRIMARY)],
        [btn(f"Target Channels ({len(target_chs)})", "af_target_menu", "megaphone", "📡", ButtonStyle.SUCCESS)],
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
# 2️⃣ DYNAMIC CHANNEL MANAGERS (MAIN & TARGET)
# ==========================================

async def render_channel_menu(client, query, list_type):
    cfg = await get_forward_settings()
    if list_type == "main":
        ch_list = cfg.get("main_channels", [])
        menu_title = "Mᴀɪɴ Cʜᴀɴɴᴇʟs (Sᴏᴜʀᴄᴇ)"
        icon = "🎯"
        cb_prefix = "af_main"
        desc = "Whatever you post in these channels will be forwarded to your Target Channels."
    else:
        ch_list = cfg.get("target_channels", [])
        menu_title = "Tᴀʀɢᴇᴛ Cʜᴀɴɴᴇʟs (Dᴇsᴛɪɴᴀᴛɪᴏɴ)"
        icon = "📡"
        cb_prefix = "af_target"
        desc = "These channels will receive posts blasted from your Main Channels."

    text = (
        f"<blockquote>{pe('bolt', icon)} <b>{menu_title} Mᴀɴᴀɢᴇʀ</b>\n\n"
        f"• <b>Total Connected:</b> <code>{len(ch_list)}</code>\n\n"
        f"• <b>➕ Add:</b> Add a new channel via Forward or ID.\n"
        f"• <b>➖ Remove:</b> Remove an existing channel from this list.\n"
        f"• <b>👁️ View:</b> Generate 5-Min Invite Links!\n\n"
        f"<i>💡 {desc}</i></blockquote>"
    )

    markup = InlineKeyboardMarkup([
        [
            btn("Add Channel", f"{cb_prefix}_add", "check", "➕", ButtonStyle.SUCCESS),
            btn("Remove", f"{cb_prefix}_rem_0", "trash", "➖", ButtonStyle.DANGER)
        ],
        [btn(f"View Channels ({len(ch_list)})", f"{cb_prefix}_view_0", "bolt", "👁️", ButtonStyle.PRIMARY)],
        [btn("Back to Panel", "af_home", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(af_main_menu|af_target_menu)$"))
async def open_channel_menus(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    INPUT_STATE.pop(query.from_user.id, None)
    ctype = "main" if "main" in query.data else "target"
    await render_channel_menu(client, query, ctype)


# --- ➕ ADD CHANNEL PROMPTS ---
@Client.on_callback_query(filters.regex("^(af_main_add|af_target_add)$"))
async def add_channel_prompt(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    ctype = "Main Source" if "main" in query.data else "Target"
    stype = "main_channels" if "main" in query.data else "target_channels"
    INPUT_STATE[query.from_user.id] = {"action": "ADD_CH", "type": stype}
    
    text = (
        f"<blockquote>{pe('check', '➕')} <b>Aᴅᴅ Nᴇᴡ {ctype} Cʜᴀɴɴᴇʟ</b>\n\n"
        f"1. Make sure the bot is <b>Admin</b> in the channel.\n"
        f"2. <b>Forward any message</b> from that channel here, OR send its <b>Channel ID</b> (e.g. <code>-100123456789</code>):</blockquote>"
    )
    back_btn = "af_main_menu" if "main" in query.data else "af_target_menu"
    markup = InlineKeyboardMarkup([[btn("Cancel", back_btn, "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# --- ➖/👁️ LIST GENERATOR (REMOVE & VIEW) ---
async def generate_ch_list_ui(client, query, action, list_type, page):
    cfg = await get_forward_settings()
    db_channels = await get_all_channels()
    ch_map = {c["id"]: c["title"] for c in db_channels}
    
    db_list_key = "main_channels" if list_type == "main" else "target_channels"
    ch_ids = cfg.get(db_list_key, [])
    
    if not ch_ids:
        return await query.answer(f"❌ No {list_type.capitalize()} Channels added yet!", show_alert=True)

    total_pages = math.ceil(len(ch_ids) / 8)
    if page >= total_pages: page = max(0, total_pages - 1)
    chunk = ch_ids[page * 8 : (page + 1) * 8]

    buttons = []
    for cid in chunk:
        title = ch_map.get(cid, str(cid))[:22]
        if action == "rem":
            buttons.append([btn(title, f"af_del_{list_type}_{cid}_{page}", "trash", "🗑️", ButtonStyle.DANGER)])
        elif action == "view":
            buttons.append([btn(title, f"af_genlink_{list_type}_{cid}_{page}", "bolt", "📣", ButtonStyle.PRIMARY)])

    nav = []
    if page > 0:
        nav.append(btn("Prev", f"af_{list_type}_{action}_{page-1}", "back", "⬅️"))
    if page < total_pages - 1:
        nav.append(btn("Next", f"af_{list_type}_{action}_{page+1}", "bolt", "➡️"))
    if nav: buttons.append(nav)

    menu_cb = "af_main_menu" if list_type == "main" else "af_target_menu"
    buttons.append([btn("Back", menu_cb, "back", "⬅️")])

    action_text = "Rᴇᴍᴏᴠᴇ" if action == "rem" else "Vɪᴇᴡ & Lɪɴᴋ"
    icon = "➖" if action == "rem" else "👁️"
    
    text = (
        f"<blockquote>{pe('bolt', icon)} <b>{action_text} {list_type.capitalize()} Cʜᴀɴɴᴇʟs ({len(ch_ids)})</b>\n\n"
        f"Tap on any channel below to {'remove it from the list' if action == 'rem' else 'generate a 5-Min Invite Link'}:</blockquote>"
    )
    try:
        await query.message.edit_caption(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)


# Callbacks for displaying Remove/View lists
@Client.on_callback_query(filters.regex("^(af_main_rem_|af_target_rem_|af_main_view_|af_target_view_)"))
async def show_channel_lists(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    list_type = parts[1] # "main" or "target"
    action = parts[2]    # "rem" or "view"
    page = int(parts[3])
    await generate_ch_list_ui(client, query, action, list_type, page)

# Execution of Remove
@Client.on_callback_query(filters.regex("^af_del_(main|target)_"))
async def execute_remove_ch(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    list_type = parts[2]
    ch_id = int(parts[3])
    page = int(parts[4])
    
    db_list = "main_channels" if list_type == "main" else "target_channels"
    await rem_ch_from_list(db_list, ch_id)
    await query.answer("🗑️ Channel Removed!", show_alert=True)
    
    query.data = f"af_{list_type}_rem_{page}"
    await show_channel_lists(client, query)

# Execution of View / Link
@Client.on_callback_query(filters.regex("^af_genlink_(main|target)_"))
async def generate_5min_1user_link(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    list_type = parts[2]
    ch_id = int(parts[3])
    page = int(parts[4])

    await query.answer("🔗 Generating 5-Min (1 User) Invite Link...", show_alert=False)

    try:
        chat = await client.get_chat(ch_id)
        ch_title = chat.title
        await save_channel(ch_id, ch_title)
        
        expire_time = datetime.now() + timedelta(minutes=5)
        invite = await client.create_chat_invite_link(chat_id=ch_id, name="5Min-1User-View", expire_date=expire_time, member_limit=1)
        link_url = invite.invite_link
    except Exception as e:
        return await query.answer(f"❌ Failed to create link! Check Bot permissions.\n({e})", show_alert=True)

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
        [btn("Back to List", f"af_{list_type}_view_{page}", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 3️⃣ MANAGE ADMINS (INLINE + COMMANDS)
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
    INPUT_STATE[query.from_user.id] = {"action": query.data}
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
# 4️⃣ CATCH MANUAL INPUTS (CHANNELS & ADMINS)
# ==========================================

@Client.on_message(filters.private & ~filters.command(["start", "help", "panel", "forward", "settings", "broadcast", "addadmin", "deladmin", "removeadmin", "sysinfo"]), group=-2)
async def catch_manual_inputs(client: Client, message: Message):
    uid = message.from_user.id
    if uid not in INPUT_STATE: return
    if not await is_staff(uid):
        INPUT_STATE.pop(uid, None)
        return

    state_data = INPUT_STATE.pop(uid)
    action = state_data.get("action")

    if action == "ADD_CH":
        list_type_db = state_data.get("type") # "main_channels" or "target_channels"
        cb_back = "af_main_menu" if list_type_db == "main_channels" else "af_target_menu"
        ch_type_str = "Main Source" if list_type_db == "main_channels" else "Target"
        
        ch_id = None
        if message.forward_from_chat:
            ch_id = message.forward_from_chat.id
        elif message.text and message.text.strip().lstrip("-").isdigit():
            ch_id = int(message.text.strip())

        markup = InlineKeyboardMarkup([[btn("Back", cb_back, "back", "⬅️")]])
        if not ch_id:
            await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Invalid Input!</b> Send a forwarded post or valid Channel ID.</blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
            return message.stop_propagation()

        try:
            chat = await client.get_chat(ch_id)
            ch_title = chat.title or f"Channel {ch_id}"
            bot_member = await client.get_chat_member(ch_id, "me")
            if str(bot_member.status) not in ["ChatMemberStatus.ADMINISTRATOR", "ChatMemberStatus.OWNER", "administrator", "creator"]:
                raise Exception("Bot is not an Administrator in this channel.")
        except Exception as e:
            await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Cannot Add Channel!</b>\nMake sure the bot is <b>Admin</b>.\n<code>{e}</code></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
            return message.stop_propagation()

        await save_channel(ch_id, ch_title)
        await add_ch_to_list(list_type_db, ch_id)
        
        icon_for_add = "af_main_add" if "main" in list_type_db else "af_target_add"
        success_markup = InlineKeyboardMarkup([
            [btn("Add Another", icon_for_add, "check", "➕", ButtonStyle.SUCCESS),
             btn("Back to Menu", cb_back, "megaphone", "📡", ButtonStyle.PRIMARY)]
        ])
        await message.reply(
            f"<blockquote>{pe('check', '✅')} <b>{ch_type_str} Cʜᴀɴɴᴇʟ Aᴅᴅᴇᴅ!</b>\n\n• <b>Channel:</b> {ch_title}\n• <b>ID:</b> <code>{ch_id}</code></blockquote>",
            reply_markup=success_markup, parse_mode=ParseMode.HTML
        )
        return message.stop_propagation()

    elif action in ["af_add_admin", "af_rem_admin"]:
        try:
            target_id = int(message.text.strip())
        except Exception:
            await message.reply("❌ Invalid User ID!")
            return message.stop_propagation()

        markup = InlineKeyboardMarkup([[btn("Back to Admins", "af_admins", "back", "⬅️")]])
        if action == "af_add_admin":
            await add_admin(target_id)
            await message.reply(f"<blockquote>{pe('check', '✅')} <b>Added <code>{target_id}</code> as Admin!</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
        else:
            await remove_admin(target_id)
            await message.reply(f"<blockquote>{pe('trash', '🗑️')} <b>Removed <code>{target_id}</code> from Admins!</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
        return message.stop_propagation()


# ==========================================
# 5️⃣ REAL-TIME MULTI-MAIN -> MULTI-TARGET FORWARDER
# ==========================================

@Client.on_message(filters.channel, group=5)
async def auto_forward_channel_post(client: Client, message: Message):
    cfg = await get_forward_settings()
    
    if not cfg.get("is_enabled", True):
        return
        
    main_chs = cfg.get("main_channels", [])
    target_chs = cfg.get("target_channels", [])
    
    # Ignore if message is not from ANY of our Main Channels
    if message.chat.id not in main_chs:
        return
        
    # Remove the source channel from targets if it happens to be in both
    actual_targets = [t for t in target_chs if t != message.chat.id]
    if not actual_targets:
        return

    use_forward_tag = cfg.get("forward_tag", False)
    success, failed = 0, 0

    for target_id in actual_targets:
        try:
            if use_forward_tag:
                await message.forward(chat_id=target_id)
            else:
                # Bypass to preserve Premium Custom Emojis without forward tag
                if message.text:
                    await client.send_message(chat_id=target_id, text=message.text.html, reply_markup=message.reply_markup, parse_mode=ParseMode.HTML)
                else:
                    await message.copy(chat_id=target_id, caption=message.caption.html if message.caption else "", reply_markup=message.reply_markup, parse_mode=ParseMode.HTML)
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
                f"• <b>Source:</b> <code>{message.chat.id}</code>\n"
                f"• <b>Mode:</b> {mode_str}\n"
                f"• <b>Delivered:</b> <code>{success}</code> channels\n"
                f"• <b>Failed:</b> <code>{failed}</code></blockquote>",
                parse_mode=ParseMode.HTML
            )
        except Exception:
            pass
