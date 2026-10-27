# +++ Modified By obito [telegram username: @i_killed_my_clan]

import os
import math
import asyncio
from datetime import datetime, timedelta
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, ChatPrivileges
from pyrogram.enums import ParseMode, ButtonStyle, ChatMemberStatus
from pyrogram.errors import FloodWait, ChatAdminRequired, ChannelPrivate, ChatForwardsRestricted

from database.database import (
    save_channel, delete_channel, get_all_channels,
    get_forward_settings, update_forward_setting,
    create_new_group, delete_routing_group, add_ch_to_group, rem_ch_from_group,
    add_admin, remove_admin, list_admins
)
from config import OWNER_ID, LOG_CHANNEL
from plugins.start import pe, btn, is_staff

INPUT_STATE = {}

# ==========================================
# 1️⃣ GLOBAL SYNC HUB DASHBOARD
# ==========================================
async def build_af_dashboard():
    cfg = await get_forward_settings()
    is_on = cfg.get("is_enabled", True)
    fwd_tag = cfg.get("forward_tag", False)
    log_on = cfg.get("log_enabled", False)
    groups = cfg.get("routing_groups", {})

    status_str = "🟢 ONLINE" if is_on else "🔴 OFFLINE"
    tag_str = "🟢 WITH TAG" if fwd_tag else "🔴 STEALTH (No Tag)"
    log_str = "🟢 ENABLED" if log_on else "🔴 DISABLED"

    text = (f"<blockquote>{pe('bolt', '⚙️')} <b>Aᴅᴠᴀɴᴄᴇᴅ Nᴇᴛᴡᴏʀᴋ Rᴏᴜᴛᴇʀ V2</b>\n\n"
            f"• <b>Engine Status:</b> {status_str}\n"
            f"• <b>Delivery Mode:</b> {tag_str}\n"
            f"• <b>Activity Logs:</b> {log_str}\n\n"
            f"• <b>🌐 Active Sync Hubs:</b> <code>{len(groups)} Clusters</code>\n\n"
            f"<i>💡 Use Sync Hubs to establish independent relay routes between Source and Destination nodes!</i></blockquote>")

    markup = InlineKeyboardMarkup([
        [btn("Router: ON", "af_toggle_power", "check", "🟢", ButtonStyle.SUCCESS) if is_on else btn("Router: OFF", "af_toggle_power", "cross", "🔴", ButtonStyle.DANGER),
         btn("Tag Mode: ON", "af_toggle_tag", "check", "🏷️", ButtonStyle.SUCCESS) if fwd_tag else btn("Tag Mode: OFF", "af_toggle_tag", "cross", "🏷️", ButtonStyle.PRIMARY),
         btn("Telemetry: ON", "af_toggle_log", "check", "📋", ButtonStyle.SUCCESS) if log_on else btn("Telemetry: OFF", "af_toggle_log", "cross", "📋", ButtonStyle.DANGER)],
        [btn(f"🌐 Configure Sync Hubs ({len(groups)})", "af_group_list_0", "bolt", "🌐", ButtonStyle.PRIMARY)],
        [btn("⬅️ Back to Main Menu", "start_cb", "back", "⬅️")]
    ])
    return text, markup

@Client.on_message(filters.command(["forward", "panel", "settings", "router"]) & filters.private)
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
    try: await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^(af_toggle_power|af_toggle_tag|af_toggle_log)$"))
async def toggle_af_switches(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    cfg = await get_forward_settings()
    if query.data == "af_toggle_power": await update_forward_setting("is_enabled", not cfg.get("is_enabled", True))
    elif query.data == "af_toggle_tag": await update_forward_setting("forward_tag", not cfg.get("forward_tag", False))
    elif query.data == "af_toggle_log": await update_forward_setting("log_enabled", not cfg.get("log_enabled", False))

    text, markup = await build_af_dashboard()
    try: await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 2️⃣ SYNC HUBS LIST & CREATION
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
        gname = gdata.get("name", "Unnamed Hub")
        buttons.append([btn(f"🌐 {gname} (Src:{len(gdata['mains'])} | Dst:{len(gdata['targets'])})", f"af_gview_{gid}", "bolt", "🌐")])

    nav = []
    if page > 0: nav.append(btn("Prev", f"af_group_list_{page-1}", "back", "⬅️"))
    if page < total_pages - 1: nav.append(btn("Next", f"af_group_list_{page+1}", "bolt", "➡️"))
    if nav: buttons.append(nav)

    buttons.append([btn("➕ Deploy New Hub", "af_create_group", "check", "➕", ButtonStyle.SUCCESS)])
    buttons.append([btn("⬅️ Return to Control Panel", "af_home", "back", "⬅️")])

    text = f"<blockquote>{pe('bolt', '🌐')} <b>Nᴇᴛᴡᴏʀᴋ Hᴜʙs Oᴠᴇʀᴠɪᴇᴡ</b>\n\nSelect a hub cluster below to assign Source and Destination nodes, or deploy a new relay network.</blockquote>"
    try: await query.message.edit_caption(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_create_group$"))
async def create_group_prompt(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    INPUT_STATE[query.from_user.id] = {"action": "CREATE_GROUP"}
    text = f"<blockquote>{pe('check', '➕')} <b>Dᴇᴘʟᴏʏ Nᴇᴡ Hᴜʙ</b>\n\nSend a unique identifier name for your new Sync Hub (e.g., <code>Sector A Cluster</code>):</blockquote>"
    markup = InlineKeyboardMarkup([[btn("Cancel Deployment", "af_group_list_0", "back", "⬅️", ButtonStyle.DANGER)]])
    try: await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# ==========================================
# 3️⃣ HUB DASHBOARD
# ==========================================
@Client.on_callback_query(filters.regex("^af_gview_"))
async def view_specific_group(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    INPUT_STATE.pop(query.from_user.id, None)
    gid = query.data.replace("af_gview_", "")
    
    cfg = await get_forward_settings()
    groups = cfg.get("routing_groups", {})
    if gid not in groups:
        return await query.answer("❌ Hub cluster missing!", show_alert=True)
    
    gdata = groups[gid]
    text = (f"<blockquote>{pe('bolt', '🌐')} <b>Hᴜʙ Cʟᴜsᴛᴇʀ: {gdata.get('name', 'Unknown Hub')}</b>\n\n"
            f"• <b>📡 Source Nodes:</b> <code>{len(gdata.get('mains', []))}</code>\n"
            f"• <b>🛰️ Destination Nodes:</b> <code>{len(gdata.get('targets', []))}</code>\n\n"
            f"<i>💡 Traffic from Source nodes will ONLY be routed to Destination nodes within this cluster.</i></blockquote>")

    markup = InlineKeyboardMarkup([
        [btn(f"📡 Assign Source Nodes ({len(gdata.get('mains', []))})", f"af_chmenu_main_{gid}", "check", "📡", ButtonStyle.PRIMARY)],
        [btn(f"🛰️ Assign Destination Nodes ({len(gdata.get('targets', []))})", f"af_chmenu_target_{gid}", "megaphone", "🛰️", ButtonStyle.SUCCESS)],
        [btn("⚠️ Dismantle Hub", f"af_gdel_{gid}", "trash", "🗑️", ButtonStyle.DANGER)],
        [btn("⬅️ Back to Network Overview", "af_group_list_0", "back", "⬅️")]
    ])
    try: await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_gdel_"))
async def delete_group_cb(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    gid = query.data.replace("af_gdel_", "")
    await delete_routing_group(gid)
    await query.answer("🗑️ Hub Dismantled successfully!", show_alert=True)
    query.data = "af_group_list_0"
    await list_routing_groups(client, query)


# ==========================================
# 4️⃣ NODE MANAGERS (MAIN & TARGET)
# ==========================================
@Client.on_callback_query(filters.regex("^af_chmenu_"))
async def group_channel_menu(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    INPUT_STATE.pop(query.from_user.id, None)
    parts = query.data.split("_")
    list_type = parts[2]; gid = f"{parts[3]}_{parts[4]}"
    
    cfg = await get_forward_settings()
    gdata = cfg.get("routing_groups", {}).get(gid, {})
    ch_list = gdata.get(f"{list_type}s", [])
    
    menu_title = f"{'Sᴏᴜʀᴄᴇ (Iɴᴘᴜᴛ)' if list_type == 'main' else 'Dᴇsᴛɪɴᴀᴛɪᴏɴ (Oᴜᴛᴘᴜᴛ)'} Nᴏᴅᴇs"
    icon = "📡" if list_type == 'main' else "🛰️"

    text = (f"<blockquote>{pe('bolt', icon)} <b>{menu_title} ➔ {gdata.get('name', '')}</b>\n\n"
            f"• <b>Active Connections:</b> <code>{len(ch_list)}</code>\n\n"
            f"• <b>➕ Link Node:</b> Attach a channel to this cluster.\n"
            f"• <b>➖ Sever Node:</b> Detach a channel.\n"
            f"• <b>👁️ Diagnostics:</b> View nodes & generate quick-links!</blockquote>")

    markup = InlineKeyboardMarkup([
        [btn("Link Node", f"af_chadd_{list_type}_{gid}", "check", "➕", ButtonStyle.SUCCESS),
         btn("Sever Node", f"af_chrem_{list_type}_{gid}_0", "trash", "➖", ButtonStyle.DANGER)],
        [btn(f"Node Diagnostics ({len(ch_list)})", f"af_chview_{list_type}_{gid}_0", "bolt", "👁️", ButtonStyle.PRIMARY)],
        [btn("⬅️ Back to Hub", f"af_gview_{gid}", "back", "⬅️")]
    ])
    try: await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_chadd_"))
async def add_group_ch_prompt(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    list_type = parts[2]; gid = f"{parts[3]}_{parts[4]}"
    INPUT_STATE[query.from_user.id] = {"action": "ADD_GRP_CH", "type": list_type, "gid": gid}
    
    ctype = "Source Node" if list_type == "main" else "Destination Node"
    if list_type == "target":
        instruction = f"1. Add the <b>Bot</b> as an Admin in your Target Channel with <b>'Add Admins'</b> permission.\n2. The Bot will automatically promote your User ID to Admin.\n3. Forward a message or send Channel ID here:"
    else:
        instruction = f"1. You do NOT need to be admin. Just send the <b>Channel ID</b> (e.g. <code>-100123456789</code>).\n2. Or forward a message from that channel here:"

    text = f"<blockquote>{pe('check', '➕')} <b>Iɴᴛᴇɢʀᴀᴛᴇ {ctype}</b>\n\n{instruction}</blockquote>"
    markup = InlineKeyboardMarkup([[btn("Cancel Operation", f"af_chmenu_{list_type}_{gid}", "back", "⬅️", ButtonStyle.DANGER)]])
    try: await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


# --- GROUP CHANNEL LISTS (REMOVE / VIEW) ---
@Client.on_callback_query(filters.regex("^(af_chrem_|af_chview_)"))
async def show_group_ch_lists(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    action = "rem" if "rem" in parts[1] else "view"
    list_type = parts[2]; gid = f"{parts[3]}_{parts[4]}"; page = int(parts[5]) 
    
    cfg = await get_forward_settings()
    db_channels = await get_all_channels()
    ch_map = {c["id"]: c["title"] for c in db_channels}
    
    gdata = cfg.get("routing_groups", {}).get(gid, {})
    ch_ids = gdata.get(f"{list_type}s", [])
    if not ch_ids:
        return await query.answer(f"❌ No nodes active in this sector!", show_alert=True)

    total_pages = math.ceil(len(ch_ids) / 8)
    if page >= total_pages: page = max(0, total_pages - 1)
    chunk = ch_ids[page * 8 : (page + 1) * 8]

    buttons = []
    for cid in chunk:
        title = ch_map.get(cid, str(cid))[:22]
        if action == "rem": buttons.append([btn(title, f"af_gdelch_{list_type}_{gid}_{cid}_{page}", "trash", "✂️", ButtonStyle.DANGER)])
        elif action == "view": buttons.append([btn(title, f"af_glink_{list_type}_{gid}_{cid}_{page}", "bolt", "📡", ButtonStyle.PRIMARY)])

    nav = []
    if page > 0: nav.append(btn("Prev", f"af_ch{action}_{list_type}_{gid}_{page-1}", "back", "⬅️"))
    if page < total_pages - 1: nav.append(btn("Next", f"af_ch{action}_{list_type}_{gid}_{page+1}", "bolt", "➡️"))
    if nav: buttons.append(nav)
    buttons.append([btn("Back", f"af_chmenu_{list_type}_{gid}", "back", "⬅️")])

    action_text = "Sᴇᴠᴇʀ Nᴏᴅᴇ" if action == "rem" else "Nᴏᴅᴇ Dɪᴀɢɴᴏsᴛɪᴄs"
    icon = "➖" if action == "rem" else "👁️"
    
    text = f"<blockquote>{pe('bolt', icon)} <b>{action_text} ➔ {gdata.get('name', '')}</b>\n\nTap on any node below to {'disconnect it from the matrix' if action == 'rem' else 'generate a Secure Link'}:</blockquote>"
    try: await query.message.edit_caption(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)

@Client.on_callback_query(filters.regex("^af_gdelch_"))
async def execute_group_ch_remove(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    list_type = parts[2]; gid = f"{parts[3]}_{parts[4]}"; cid = int(parts[5]); page = int(parts[6])
    await rem_ch_from_group(gid, f"{list_type}s", cid)
    await query.answer("✂️ Connection Severed!", show_alert=True)
    query.data = f"af_chrem_{list_type}_{gid}_{page}"
    await show_group_ch_lists(client, query)

@Client.on_callback_query(filters.regex("^af_glink_"))
async def generate_group_5min_link(client: Client, query: CallbackQuery):
    if not await is_staff(query.from_user.id): return
    parts = query.data.split("_")
    list_type = parts[2]; gid = f"{parts[3]}_{parts[4]}"; ch_id = int(parts[5]); page = int(parts[6])
    await query.answer("🔗 Bypassing security protocol... Generating Temp Link", show_alert=False)
    try:
        chat = await client.get_chat(ch_id)
        ch_title = chat.title
        await save_channel(ch_id, ch_title)
        expire_time = datetime.now() + timedelta(minutes=5)
        invite = await client.create_chat_invite_link(chat_id=ch_id, name="Temp-Auth-Link", expire_date=expire_time, member_limit=1)
        link_url = invite.invite_link
    except Exception as e:
        return await query.answer(f"❌ Verification Failed. Engine restricted.\n({e})", show_alert=True)

    text = (f"<blockquote>{pe('check', '🔗')} <b>Tᴇᴍᴘ Aᴜᴛʜ Lɪɴᴋ Gᴇɴᴇʀᴀᴛᴇᴅ!</b>\n\n"
            f"• <b>📡 Node:</b> {ch_title}\n• <b>🆔 ID:</b> <code>{ch_id}</code>\n"
            f"• <b>⏱️ Validity:</b> <code>5 Minutes</code>\n• <b>👤 Limit:</b> <code>1 Entry</code>\n\n"
            f"<b>🔗 Access URL:</b> {link_url}</blockquote>")
    markup = InlineKeyboardMarkup([[InlineKeyboardButton("🚀 Authenticate & Join", url=link_url, style=ButtonStyle.SUCCESS)],
                                   [btn("Back to Registry", f"af_chview_{list_type}_{gid}_{page}", "back", "⬅️")]])
    try: await query.message.edit_caption(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except: await query.message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


## ==========================================
# 5️⃣ MANUAL INPUT CATCHER (SMART USERBOT AUTO-PROMOTE 🚀)
# ==========================================
@Client.on_message(filters.private & ~filters.command(["start", "help", "panel", "forward", "settings", "broadcast", "sysinfo", "addadmin", "deladmin", "removeadmin", "login", "logout"]), group=-2)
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
        gname = message.text.strip() if message.text else "New Cluster"
        gid = await create_new_group(gname)
        markup = InlineKeyboardMarkup([[btn("Initialize Cluster Now", f"af_gview_{gid}", "bolt", "🌐", ButtonStyle.SUCCESS)]])
        await message.reply(f"<blockquote>{pe('check', '✅')} <b>Hᴜʙ Dᴇᴘʟᴏʏᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!</b>\n\nCluster Name: <code>{gname}</code></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
        return message.stop_propagation()

    elif action == "ADD_GRP_CH":
        list_type = state_data.get("type") 
        gid = state_data.get("gid")
        db_list = f"{list_type}s"
        cb_back = f"af_chmenu_{list_type}_{gid}"
        
        ch_id = None
        try:
            if hasattr(message, "forward_from_chat") and message.forward_from_chat: ch_id = message.forward_from_chat.id
        except Exception: pass
            
        if not ch_id:
            try:
                if hasattr(message, "forward_origin") and message.forward_origin:
                    if hasattr(message.forward_origin, "chat") and message.forward_origin.chat: ch_id = message.forward_origin.chat.id
                    elif hasattr(message.forward_origin, "sender_chat") and message.forward_origin.sender_chat: ch_id = message.forward_origin.sender_chat.id
            except Exception: pass

        if not ch_id and message.text:
            txt = message.text.strip()
            if txt.startswith("-100") and txt[1:].isdigit(): ch_id = int(txt)
            elif txt.isdigit(): ch_id = int(txt)

        markup = InlineKeyboardMarkup([[btn("Back", cb_back, "back", "⬅️")]])
        if not ch_id:
            await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Node Unidentified!</b>\nForward a post or paste the Network ID.</blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
            return message.stop_propagation()

        ch_title = f"Node {ch_id}"
        extra_msg = ""
        
        if list_type == "target":
            # Get the exact Userbot ID that was logged in
            from plugins.login import USER_CLIENTS
            if uid not in USER_CLIENTS:
                await message.reply(f"<blockquote>{pe('cross', '❌')} <b>No Userbot Session Found!</b>\nPlease type /login first so the bot knows which account to promote.</blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
                return message.stop_propagation()
            
            try:
                ubot_client = USER_CLIENTS[uid]
                ubot_me = await ubot_client.get_me()
                target_userbot_id = ubot_me.id
            except Exception as e:
                await message.reply(f"❌ Userbot fetch error: {e}")
                return message.stop_propagation()

            try:
                # 1. Ensure main Bot is in the channel
                try:
                    chat = await client.get_chat(ch_id)
                    ch_title = chat.title or f"Node {ch_id}"
                except ChannelPrivate:
                    raise Exception("Main Bot is NOT added to the target channel! Please add the Bot to the destination channel FIRST.")

                # 2. Ensure main Bot has admin rights to promote others
                bot_member = await client.get_chat_member(ch_id, "me")
                if not bot_member.privileges or not bot_member.privileges.can_promote_members:
                    raise Exception("Bot needs 'Add New Admins' permission in the destination channel!")
                
                # 3. Promote the LOGGED IN USERBOT (not the chatting user)
                try:
                    user_member = await client.get_chat_member(ch_id, target_userbot_id)
                    if user_member.status in [ChatMemberStatus.OWNER, ChatMemberStatus.ADMINISTRATOR]:
                        extra_msg = "\n• <b>System Action:</b> Userbot is already an Admin. Skipping. 🛡️"
                    else:
                        raise Exception("Needs Promotion")
                except Exception:
                    try:
                        await client.promote_chat_member(
                            chat_id=ch_id, user_id=target_userbot_id,
                            privileges=ChatPrivileges(
                                can_manage_chat=True, can_post_messages=True, can_edit_messages=True,
                                can_delete_messages=True, can_invite_users=True, can_restrict_members=True,
                                can_pin_messages=True, can_change_info=True
                            )
                        )
                        extra_msg = "\n• <b>System Action:</b> Userbot Auto-Promoted to Admin! 🛡️"
                    except Exception as promote_err:
                        raise promote_err

            except Exception as e:
                await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Target Setup Failed!</b>\n\n<b>Error:</b> <code>{e}</code></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
                return message.stop_propagation()
        else:
            try:
                chat = await client.get_chat(ch_id) 
                ch_title = chat.title or f"Source {ch_id}"
            except Exception:
                ch_title = f"External Source {ch_id}" 

        await save_channel(ch_id, ch_title)
        await add_ch_to_group(gid, db_list, ch_id)
        
        cfg = await get_forward_settings()
        if ch_id not in cfg.get("routing_groups", {}).get(gid, {}).get(db_list, []):
            await message.reply(f"<blockquote>{pe('cross', '❌')} <b>Database Error!</b></blockquote>", reply_markup=markup, parse_mode=ParseMode.HTML)
            return message.stop_propagation()
        
        success_markup = InlineKeyboardMarkup([
            [btn("Link Another", f"af_chadd_{list_type}_{gid}", "check", "➕", ButtonStyle.SUCCESS),
             btn("Back to Hub", cb_back, "bolt", "🌐", ButtonStyle.PRIMARY)]
        ])
        await message.reply(f"<blockquote>{pe('check', '✅')} <b>Nᴏᴅᴇ Iɴᴛᴇɢʀᴀᴛᴇᴅ Sᴜᴄᴄᴇssғᴜʟʟʏ!</b>\n\n• <b>Node:</b> {ch_title}\n• <b>Net-ID:</b> <code>{ch_id}</code>\n• <b>Class:</b> {list_type.capitalize()}{extra_msg}</blockquote>", reply_markup=success_markup, parse_mode=ParseMode.HTML)
        return message.stop_propagation()

# ==========================================
# 6️⃣ ENGINE 6: FULL RESTRICTED BYPASS (SMART FALLBACK)
# ==========================================
@Client.on_message(filters.channel, group=5)
async def auto_forward_channel_post(client: Client, message: Message):
    cfg = await get_forward_settings()
    if not cfg.get("is_enabled", True): return
        
    groups = cfg.get("routing_groups", {})
    if not groups: return
        
    target_ids = set()
    for gid, gdata in groups.items():
        if message.chat.id in gdata.get("mains", []):
            for t_id in gdata.get("targets", []):
                if t_id != message.chat.id: target_ids.add(t_id)
                    
    if not target_ids: return

    use_forward_tag = cfg.get("forward_tag", False)
    success, failed = 0, 0

    for target_id in target_ids:
        try:
            if use_forward_tag:
                await message.forward(chat_id=target_id)
            else:
                await message.copy(chat_id=target_id, caption=message.caption.html if message.caption else "", parse_mode=ParseMode.HTML)
            success += 1
            
        except ChatForwardsRestricted:
            # 🔥 RESTRICTED CHANNEL FULL BYPASS (TEXT + MEDIA) 🔥
            try:
                if message.text:
                    await client.send_message(chat_id=target_id, text=message.text.html, parse_mode=ParseMode.HTML)
                else:
                    file_path = await client.download_media(message)
                    caption = message.caption.html if message.caption else ""
                    
                    if message.photo: await client.send_photo(chat_id=target_id, photo=file_path, caption=caption, parse_mode=ParseMode.HTML)
                    elif message.video: await client.send_video(chat_id=target_id, video=file_path, caption=caption, parse_mode=ParseMode.HTML)
                    elif message.document: await client.send_document(chat_id=target_id, document=file_path, caption=caption, parse_mode=ParseMode.HTML)
                    elif message.audio: await client.send_audio(chat_id=target_id, audio=file_path, caption=caption, parse_mode=ParseMode.HTML)
                    elif message.voice: await client.send_voice(chat_id=target_id, voice=file_path, caption=caption, parse_mode=ParseMode.HTML)
                    elif message.sticker: await client.send_sticker(chat_id=target_id, sticker=file_path)
                    
                    if file_path and os.path.exists(file_path):
                        os.remove(file_path)
                success += 1
            except Exception as bypass_err:
                print(f"[Restricted Bypass Failed] {bypass_err}")
                failed += 1
                
        except Exception as e:
            # Check generically if it's a restricted issue on alternative pyrogram forks
            if "FORWARDS_RESTRICTED" in str(e).upper() or "RESTRICTED" in str(e).upper():
                try:
                    if message.text:
                        await client.send_message(chat_id=target_id, text=message.text.html, parse_mode=ParseMode.HTML)
                    else:
                        file_path = await client.download_media(message)
                        caption = message.caption.html if message.caption else ""
                        if message.photo: await client.send_photo(chat_id=target_id, photo=file_path, caption=caption, parse_mode=ParseMode.HTML)
                        elif message.video: await client.send_video(chat_id=target_id, video=file_path, caption=caption, parse_mode=ParseMode.HTML)
                        elif message.document: await client.send_document(chat_id=target_id, document=file_path, caption=caption, parse_mode=ParseMode.HTML)
                        elif message.audio: await client.send_audio(chat_id=target_id, audio=file_path, caption=caption, parse_mode=ParseMode.HTML)
                        elif message.voice: await client.send_voice(chat_id=target_id, voice=file_path, caption=caption, parse_mode=ParseMode.HTML)
                        
                        if file_path and os.path.exists(file_path):
                            os.remove(file_path)
                    success += 1
                except Exception:
                    failed += 1
            else:
                print(f"[AutoForward Engine Error] Target {target_id}: {e}")
                failed += 1
            
        await asyncio.sleep(0.5)

    if cfg.get("log_enabled", False) and LOG_CHANNEL and (success > 0 or failed > 0):
        try:
            await client.send_message(LOG_CHANNEL, f"<blockquote>{pe('bolt', '⚡')} <b>Nᴇᴛᴡᴏʀᴋ Sʏɴᴄ Rᴇᴘᴏʀᴛ</b>\n\n• <b>Source Node:</b> <code>{message.chat.id}</code>\n• <b>Packets Delivered:</b> <code>{success}</code>\n• <b>Packet Loss:</b> <code>{failed}</code></blockquote>", parse_mode=ParseMode.HTML)
        except: pass


# ==========================================
# 7️⃣ ENGINE 7: USERBOT JOIN DETECTOR 🚀
# ==========================================
async def userbot_joined_channel_alert(client: Client, update):
    if not update.new_chat_member: return
    if not update.new_chat_member.user.is_self: return
    
    if update.new_chat_member.status not in [ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR]:
        return

    try:
        await client.send_message(
            OWNER_ID,
            f"<blockquote>{pe('bolt', '⚡')} <b>Nᴇᴡ Cʜᴀɴɴᴇʟ Dᴇᴛᴇᴄᴛᴇᴅ!</b>\n\n"
            f"Your Userbot account just joined a new channel:\n"
            f"• <b>Name:</b> {update.chat.title}\n"
            f"• <b>ID:</b> <code>{update.chat.id}</code>\n\n"
            f"<i>💡 To use this as a Source Node, just copy the ID above and paste it in your Sync Hub!</i></blockquote>",
            parse_mode=ParseMode.HTML
        )
    except Exception as e:
        print(f"Failed to send Join Alert: {e}")
