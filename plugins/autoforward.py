import math
import asyncio
from datetime import datetime, timedelta
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.errors import FloodWait, ChatAdminRequired, ChannelPrivate

from database.database import (
    save_channel, delete_channel, get_all_channels,
    get_forward_settings, update_forward_setting,
    create_new_group, delete_routing_group, add_ch_to_group, rem_ch_from_group,
    add_admin, remove_admin, list_admins
)
from config import OWNER_ID, LOG_CHANNEL
from plugins.start import EMOJI, pe, btn, is_staff

INPUT_STATE = {}

# ==========================================
# 1️⃣ GLOBAL AUTO-FORWARDER DASHBOARD
# ==========================================

async def build_af_dashboard():
    cfg = await get_forward_settings()
    
    is_on = cfg.get("is_enabled", True)
    fwd_tag = cfg.get("forward_tag", False)
    log_on = cfg.get("log_enabled", False)
    groups = cfg.get("routing_groups", {})

    status_str = "🟢 ACTIVE" if is_on else "🔴 PAUSED"
    tag_str = "🟢 ON (Forward Tag)" if fwd_tag else "🔴 OFF (Clean Copy)"
    log_str = "🟢 ON" if log_on else "🔴 OFF"

    text = (
        f"<blockquote>{pe('bolt', '⚡')} <b>Aᴜᴛᴏ-Fᴏʀᴡᴀʀᴅᴇʀ Cᴏɴᴛʀᴏʟ (Gʀᴏᴜᴘs)</b>\n\n"
        f"• <b>System Status:</b> {status_str}\n"
        f"• <b>Forward Tag:</b> {tag_str}\n"
        f"• <b>Log Channel:</b> {log_str}\n\n"
        f"• <b>📁 Active Routing Groups:</b> <code>{len(groups)}</code>\n\n"
        f"<i>💡 Create groups to route specific Main Channels to specific Target Channels independently!</i></blockquote>"
    )

    power_btn = btn("System: ON", "af_toggle_power", "check", "🟢", ButtonStyle.SUCCESS) if is_on else btn("System: OFF", "af_toggle_power", "cross", "🔴", ButtonStyle.DANGER)
    tag_btn = btn("Tag: ON", "af_toggle_tag", "check", "🏷️", ButtonStyle.SUCCESS) if fwd_tag else btn("Tag: OFF", "af_toggle_tag", "cross", "🏷️", ButtonStyle.PRIMARY)
    log_btn = btn("Log: ON", "af_toggle_log", "check", "📋", ButtonStyle.SUCCESS) if log_on else btn("Log: OFF", "af_toggle_log", "cross", "📋", ButtonStyle.DANGER)

    markup = InlineKeyboardMarkup([
        [power_btn, tag_btn, log_btn],
        [btn(f"📁 Manage Connection Groups ({len(groups)})", "af_group_list_0", "bolt", "📁", ButtonStyle.PRIMARY)],
        [btn("Back to Start Menu", "start_cb", "back", "⬅️")]
    ])
    return text, markup

@Client.on_message(filters.command(["forward", "panel", "settings"]) & filters.private)
async def open_af_panel_cmd(client: Client, message: Message):
    if not await is_staff(message.from_user.id): return
    INPUT_STATE.pop(message.from_user.id, None)
    text, markup = await build_af_dashboard()
    await message.reply(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_home$"))
async def open_af_panel_cb(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    INPUT_STATE.pop(query.from_user.id, None)
    text, markup = await build_af_dashboard()
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(af_toggle_power|af_toggle_tag|af_toggle_log)$"))
async def toggle_af_switches(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    cfg = await get_forward_settings()
    if query.data == "af_toggle_power":
        await update_forward_setting("is_enabled", not cfg.get("is_enabled", True))
    elif query.data == "af_toggle_tag":
        await update_forward_setting("forward_tag", not cfg.get("forward_tag", False))
    elif query.data == "af_toggle_log":
        await update_forward_setting("log_enabled", not cfg.get("log_enabled", False))

    text, markup = await build_af_dashboard()
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 2️⃣ ROUTING GROUPS LIST & CREATION
# ==========================================

@Client.on_callback_query(filters.regex("^af_group_list_"))
async def list_routing_groups(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    INPUT_STATE.pop(query.from_user.id, None)
    page = int(query.data.split("_")[-1])
    cfg = await get_forward_settings()
    groups = cfg.get("routing_groups", {})
    
    group_items = list(groups.items())
    total_pages = math.ceil(len(group_items) / 8) if group_items else 1
    if page >= total_pages: page = max(0, total_pages - 1)
    chunk = group_items[page * 8 : (page + 1) * 8]

    buttons = []
    for gid, gdata in chunk:
        gname = gdata.get("name", "Unnamed Group")
        buttons.append([btn(f"📁 {gname} (M:{len(gdata['mains'])} | T:{len(gdata['targets'])})", f"af_gview_{gid}", "bolt", "📁")])

    nav = []
    if page > 0: nav.append(btn("Prev", f"af_group_list_{page-1}", "back", "⬅️"))
    if page < total_pages - 1: nav.append(btn("Next", f"af_group_list_{page+1}", "bolt", "➡️"))
    if nav: buttons.append(nav)

    buttons.append([btn("➕ Create New Group", "af_create_group", "check", "➕", ButtonStyle.SUCCESS)])
    buttons.append([btn("Back to Panel", "af_home", "back", "⬅️")])

    text = (
        f"<blockquote>{pe('bolt', '📁')} <b>Rᴏᴜᴛɪɴɢ Gʀᴏᴜᴘs Mᴀɴᴀɢᴇʀ</b>\n\n"
        f"Select a group below to configure its Main and Target channels, or create a new routing group.</blockquote>"
    )
    try:
        await query.message.edit_caption(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_create_group$"))
async def create_group_prompt(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    INPUT_STATE[query.from_user.id] = {"action": "CREATE_GROUP"}
    text = f"<blockquote>{pe('check', '➕')} <b>Cʀᴇᴀᴛᴇ Gʀᴏᴜᴘ</b>\n\nSend a name for your new Routing Group (e.g., <code>Anime Channels</code>):</blockquote>"
    markup = InlineKeyboardMarkup([[btn("Cancel", "af_group_list_0", "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 3️⃣ INSIDE A SPECIFIC GROUP (DASHBOARD)
# ==========================================

@Client.on_callback_query(filters.regex("^af_gview_"))
async def view_specific_group(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    INPUT_STATE.pop(query.from_user.id, None)
    gid = query.data.split("af_gview_")[1]
    
    cfg = await get_forward_settings()
    groups = cfg.get("routing_groups", {})
    if gid not in groups:
        return await query.answer("❌ Group not found!", show_alert=True)
    
    gdata = groups[gid]
    gname = gdata.get("name", "Unknown")
    mains = gdata.get("mains", [])
    targets = gdata.get("targets", [])

    text = (
        f"<blockquote>{pe('bolt', '📁')} <b>Gʀᴏᴜᴘ: {gname}</b>\n\n"
        f"• <b>🎯 Main Channels:</b> <code>{len(mains)}</code>\n"
        f"• <b>📡 Target Channels:</b> <code>{len(targets)}</code>\n\n"
        f"<i>💡 Posts from this group's Mains will ONLY go to this group's Targets.</i></blockquote>"
    )

    markup = InlineKeyboardMarkup([
        [btn(f"🎯 Set Main Channels ({len(mains)})", f"af_chmenu_main_{gid}", "check", "🎯", ButtonStyle.PRIMARY)],
        [btn(f"📡 Set Target Channels ({len(targets)})", f"af_chmenu_target_{gid}", "megaphone", "📡", ButtonStyle.SUCCESS)],
        [btn("🗑️ Delete Group", f"af_gdel_{gid}", "trash", "🗑️", ButtonStyle.DANGER)],
        [btn("⬅️ Back to Groups", "af_group_list_0", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_gdel_"))
async def delete_group_cb(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    gid = query.data.split("af_gdel_")[1]
    await delete_routing_group(gid)
    await query.answer("🗑️ Group Deleted!", show_alert=True)
    query.data = "af_group_list_0"
    await list_routing_groups(client, query)


# ==========================================
# 4️⃣ GROUP CHANNEL MANAGERS (MAIN & TARGET)
# ==========================================

@Client.on_callback_query(filters.regex("^af_chmenu_"))
async def group_channel_menu(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    INPUT_STATE.pop(query.from_user.id, None)
    parts = query.data.split("_")
    list_type = parts[2] # "main" or "target"
    gid = parts[3]
    
    cfg = await get_forward_settings()
    gdata = cfg.get("routing_groups", {}).get(gid, {})
    ch_list = gdata.get(f"{list_type}s", [])
    
    menu_title = f"{'Mᴀɪɴ (Sᴏᴜʀᴄᴇ)' if list_type == 'main' else 'Tᴀʀɢᴇᴛ (Dᴇsᴛɪɴᴀᴛɪᴏɴ)'} Cʜᴀɴɴᴇʟs"
    icon = "🎯" if list_type == 'main' else "📡"

    text = (
        f"<blockquote>{pe('bolt', icon)} <b>{menu_title} ➔ {gdata.get('name', '')}</b>\n\n"
        f"• <b>Total Connected:</b> <code>{len(ch_list)}</code>\n\n"
        f"• <b>➕ Add:</b> Link a channel to this group.\n"
        f"• <b>➖ Remove:</b> Unlink a channel from this group.\n"
        f"• <b>👁️ View:</b> Generate 5-Min Invite Links!</blockquote>"
    )

    markup = InlineKeyboardMarkup([
        [
            btn("Add", f"af_chadd_{list_type}_{gid}", "check", "➕", ButtonStyle.SUCCESS),
            btn("Remove", f"af_chrem_{list_type}_{gid}_0", "trash", "➖", ButtonStyle.DANGER)
        ],
        [btn(f"View Channels ({len(ch_list)})", f"af_chview_{list_type}_{gid}_0", "bolt", "👁️", ButtonStyle.PRIMARY)],
        [btn("⬅️ Back to Group", f"af_gview_{gid}", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_chadd_"))
async def add_group_ch_prompt(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    list_type = parts[2]
    gid = parts[3]
    
    INPUT_STATE[query.from_user.id] = {"action": "ADD_GRP_CH", "type": list_type, "gid": gid}
    
    ctype = "Main Source" if list_type == "main" else "Target"
    text = (
        f"<blockquote>{pe('check', '➕')} <b>Aᴅᴅ {ctype} ᴛᴏ Gʀᴏᴜᴘ</b>\n\n"
        f"1. Make sure the bot is <b>Admin</b> in the channel.\n"
        f"2. <b>Forward any message</b> from that channel here, OR send its <b>Channel ID</b> (e.g. <code>-100123456789</code>):</blockquote>"
    )
    markup = InlineKeyboardMarkup([[btn("Cancel", f"af_chmenu_{list_type}_{gid}", "back", "⬅️", ButtonStyle.DANGER)]])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# --- GROUP CHANNEL LISTS (REMOVE / VIEW) ---
@Client.on_callback_query(filters.regex("^(af_chrem_|af_chview_)"))
async def show_group_ch_lists(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    action = "rem" if "rem" in parts[1] else "view"
    list_type = parts[2]
    gid = parts[3]
    page = int(parts[4])
    
    cfg = await get_forward_settings()
    db_channels = await get_all_channels()
    ch_map = {c["id"]: c["title"] for c in db_channels}
    
    gdata = cfg.get("routing_groups", {}).get(gid, {})
    ch_ids = gdata.get(f"{list_type}s", [])
    
    if not ch_ids:
        return await query.answer(f"❌ No {list_type.capitalize()} Channels in this group!", show_alert=True)

    total_pages = math.ceil(len(ch_ids) / 8)
    if page >= total_pages: page = max(0, total_pages - 1)
    chunk = ch_ids[page * 8 : (page + 1) * 8]

    buttons = []
    for cid in chunk:
        title = ch_map.get(cid, str(cid))[:22]
        if action == "rem":
            buttons.append([btn(title, f"af_gdelch_{list_type}_{gid}_{cid}_{page}", "trash", "🗑️", ButtonStyle.DANGER)])
        elif action == "view":
            buttons.append([btn(title, f"af_glink_{list_type}_{gid}_{cid}_{page}", "bolt", "📣", ButtonStyle.PRIMARY)])

    nav = []
    if page > 0: nav.append(btn("Prev", f"af_ch{action}_{list_type}_{gid}_{page-1}", "back", "⬅️"))
    if page < total_pages - 1: nav.append(btn("Next", f"af_ch{action}_{list_type}_{gid}_{page+1}", "bolt", "➡️"))
    if nav: buttons.append(nav)

    buttons.append([btn("Back", f"af_chmenu_{list_type}_{gid}", "back", "⬅️")])

    action_text = "Rᴇᴍᴏᴠᴇ" if action == "rem" else "Vɪᴇᴡ & Lɪɴᴋ"
    icon = "➖" if action == "rem" else "👁️"
    
    text = (
        f"<blockquote>{pe('bolt', icon)} <b>{action_text} {list_type.capitalize()} ➔ {gdata.get('name', '')}</b>\n\n"
        f"Tap on any channel below to {'remove it from this group' if action == 'rem' else 'generate an Invite Link'}:</blockquote>"
    )
    try:
        await query.message.edit_caption(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_gdelch_"))
async def execute_group_ch_remove(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    list_type = parts[2]
    gid = parts[3]
    cid = int(parts[4])
    page = int(parts[5])
    
    await rem_ch_from_group(gid, f"{list_type}s", cid)
    await query.answer("🗑️ Channel Unlinked from Group!", show_alert=True)
    
    query.data = f"af_chrem_{list_type}_{gid}_{page}"
    await show_group_ch_lists(client, query)

@Client.on_callback_query(filters.regex("^af_glink_"))
async def generate_group_5min_link(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    list_type = parts[2]
    gid = parts[3]
    ch_id = int(parts[4])
    page = int(parts[5])

    await query.answer("🔗 Generating 5-Min (1 User) Invite Link...", show_alert=False)
    try:
        chat = await client.get_chat(ch_id)
        ch_title = chat.title
        await save_channel(ch_id, ch_title)
        
        expire_time = datetime.now() + timedelta(minutes=5)
        invite = await client.create_chat_invite_link(chat_id=ch_id, name="5Min-1User-View", expire_date=expire_time, member_limit=1)
        link_url = invite.invite_link
    except Exception as e:
        return await query.answer(f"❌ Failed! Check Bot Admin rights.\n({e})", show_alert=True)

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
        [btn("Back to List", f"af_chview_{list_type}_{gid}_{page}", "back", "⬅️")]
    ])
    try:
        await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception:
        await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 5️⃣ CATCH MANUAL INPUTS (PYROGRAM V2 SAFE)
# ==========================================

@Client.on_message(filters.private & ~filters.command(["start", "help", "panel", "forward", "settings", "broadcast", "sysinfo", "addadmin", "deladmin", "removeadmin"]), group=-2)
async def catch_manual_inputs(client: Client, message: Message):
    if not message.from_user: return
    uid = message.from_user.id
    if uid not in INPUT_STATE: return
    if not await is_staff(uid):
        INPUT_STATE.pop(uid, None)
        return

    state_data = INPUT_STATE.pop(uid)
    action = state_data.get("action")

    if action == "CREATE_GROUP":
        gname = message.text.strip()
        gid = await create_new_group(gname)
        markup = InlineKeyboardMarkup([[btn("Configure Group Now", f"af_gview_{gid}", "bolt", "📁", ButtonStyle.SUCCESS)]])
        await message.reply(f"<blockquote>{pe('check', '✅')} <b>Gʀᴏᴜᴘ Cʀᴇᴀᴛᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!</b>\n\nName: <code>{gname}</code></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
        return message.stop_propagation()

    elif action == "ADD_GRP_CH":
        list_type = state_data.get("type") # "main" or "target"
        gid = state_data.get("gid")
        db_list = f"{list_type}s"
        cb_back = f"af_chmenu_{list_type}_{gid}"
        
        ch_id = None
        
        # 🔥 FIX FOR PYROGRAM V2 (Forward Origin Update)
        if getattr(message, "forward_origin", None):
            if getattr(message.forward_origin, "chat", None):
                ch_id = message.forward_origin.chat.id
            elif getattr(message.forward_origin, "sender_chat", None):
                ch_id = message.forward_origin.sender_chat.id
        elif getattr(message, "forward_from_chat", None):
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
# ==========================================
# 5️⃣ CATCH MANUAL INPUTS (BULLETPROOF FIX)
# ==========================================

@Client.on_message(filters.private & ~filters.command(["start", "help", "panel", "forward", "settings", "broadcast", "sysinfo", "addadmin", "deladmin", "removeadmin"]), group=-2)
async def catch_manual_inputs(client: Client, message: Message):
    if not message.from_user: return
    uid = message.from_user.id
    
    if uid not in INPUT_STATE: 
        return
        
    if not await is_staff(uid):
        INPUT_STATE.pop(uid, None)
        return

    state_data = INPUT_STATE.pop(uid)
    action = state_data.get("action")

    if action == "CREATE_GROUP":
        gname = message.text.strip() if message.text else "New Group"
        gid = await create_new_group(gname)
        markup = InlineKeyboardMarkup([[btn("Configure Group Now", f"af_gview_{gid}", "bolt", "📁", ButtonStyle.SUCCESS)]])
        await message.reply(f"<blockquote>{pe('check', '✅')} <b>Gʀᴏᴜᴘ Cʀᴇᴀᴛᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!</b>\n\nName: <code>{gname}</code></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
        return message.stop_propagation()

    elif action == "ADD_GRP_CH":
        list_type = state_data.get("type") # "main" or "target"
        gid = state_data.get("gid")
        db_list = f"{list_type}s"
        cb_back = f"af_chmenu_{list_type}_{gid}"
        
        ch_id = None
        
        # 🔥 100% BULLETPROOF ID EXTRACTION
        try:
            # 1. Check for Pyrogram V1 Forward
            if hasattr(message, "forward_from_chat") and message.forward_from_chat:
                ch_id = message.forward_from_chat.id
        except Exception:
            pass
            
        if not ch_id:
            try:
                # 2. Check for Pyrogram V2 Forward
                if hasattr(message, "forward_origin") and message.forward_origin:
                    if hasattr(message.forward_origin, "chat") and message.forward_origin.chat:
                        ch_id = message.forward_origin.chat.id
                    elif hasattr(message.forward_origin, "sender_chat") and message.forward_origin.sender_chat:
                        ch_id = message.forward_origin.sender_chat.id
            except Exception:
                pass

        if not ch_id and message.text:
            # 3. Check for Manual ID Input
            txt = message.text.strip()
            if txt.startswith("-100") and txt[1:].isdigit():
                ch_id = int(txt)
            elif txt.isdigit():
                ch_id = int(txt)

        markup = InlineKeyboardMarkup([[btn("Back", cb_back, "back", "⬅️")]])
        
        if not ch_id:
            await message.reply(f"<blockquote>{pe('cross', '❌')} <b>ID Not Found!</b>\nPlease forward a valid post from your channel, or just copy-paste the Channel ID (e.g. <code>-100123456789</code>) directly.</blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
            return message.stop_propagation()

        # TRY TO ACCESS CHANNEL
        try:
            chat = await client.get_chat(ch_id)
            ch_title = chat.title or f"Channel {ch_id}"
            
            bot_member = await client.get_chat_member(ch_id, "me")
            status = str(bot_member.status).lower()
            if "admin" not in status and "owner" not in status and "creator" not in status:
                raise Exception(f"Bot is not an Admin! Current status: {status}")
                
        except Exception as e:
            await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Channel Access Failed!</b>\n\n<b>Error:</b> <code>{e}</code>\n\n<i>Make sure you added the bot to the channel and gave it Admin rights BEFORE sending the ID/Forward!</i></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
            return message.stop_propagation()

        # SUCCESS
        await save_channel(ch_id, ch_title)
        await add_ch_to_group(gid, db_list, ch_id)
        
        success_markup = InlineKeyboardMarkup([
            [btn("Add Another", f"af_chadd_{list_type}_{gid}", "check", "➕", ButtonStyle.SUCCESS),
             btn("Back to Group", cb_back, "bolt", "📁", ButtonStyle.PRIMARY)]
        ])
        await message.reply(
            f"<blockquote>{pe('check', '✅')} <b>Cʜᴀɴɴᴇʟ Lɪɴᴋᴇᴅ ᴛᴏ Gʀᴏᴜᴘ!</b>\n\n• <b>Channel:</b> {ch_title}\n• <b>ID:</b> <code>{ch_id}</code>\n• <b>Role:</b> {list_type.capitalize()}</blockquote>",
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
# 6️⃣ REAL-TIME GROUP-BASED ROUTING ENGINE
# ==========================================

@Client.on_message(filters.channel, group=5)
async def auto_forward_channel_post(client: Client, message: Message):
    cfg = await get_forward_settings()
    
    if not cfg.get("is_enabled", True):
        return
        
    groups = cfg.get("routing_groups", {})
    if not groups:
        return
        
    # Find all target channels from groups where this channel is a MAIN
    target_ids = set()
    for gid, gdata in groups.items():
        if message.chat.id in gdata.get("mains", []):
            for t_id in gdata.get("targets", []):
                if t_id != message.chat.id:
                    target_ids.add(t_id)
                    
    if not target_ids:
        return

    use_forward_tag = cfg.get("forward_tag", False)
    success, failed = 0, 0

    for target_id in target_ids:
        try:
            if use_forward_tag:
                await message.forward(chat_id=target_id)
            else:
                # 🔥 PREMIUM EMOJI BYPASS FIX (No Tag Copy)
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
            print(f"[AutoForward Group Error] Target {target_id}: {e}")
            failed += 1

        await asyncio.sleep(0.25)

    if cfg.get("log_enabled", False) and LOG_CHANNEL and (success > 0 or failed > 0):
        mode_str = "Forwarded (With Tag)" if use_forward_tag else "Copied (Clean, Emojis Retained)"
        try:
            await client.send_message(
                LOG_CHANNEL,
                f"<blockquote>{pe('bolt', '⚡')} <b>Gʀᴏᴜᴘ Rᴏᴜᴛɪɴɢ Rᴇᴘᴏʀᴛ</b>\n\n"
                f"• <b>Source:</b> <code>{message.chat.id}</code>\n"
                f"• <b>Mode:</b> {mode_str}\n"
                f"• <b>Delivered:</b> <code>{success}</code> channels\n"
                f"• <b>Failed:</b> <code>{failed}</code></blockquote>",
                parse_mode=ParseMode.HTML
            )
        except Exception:
            pass
