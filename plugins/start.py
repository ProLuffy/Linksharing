import asyncio
import datetime
import random
from pyrogram import filters
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.types import (
    InlineKeyboardMarkup, 
    CallbackQuery, 
    Message,
    LinkPreviewOptions
)
from pyrogram.types import InlineKeyboardButton as PyroButton

# Teri Bot class import karni zaruri hai handlers ke liye
from bot import Bot

# Config file se baaki details import
from config import (
    UPI_ID, LOG_CHANNEL,
    PLAN_1_DAYS, PLAN_1_PRICE, PLAN_2_DAYS, PLAN_2_PRICE, PLAN_3_DAYS, PLAN_3_PRICE,
    BTN_1_NAME, BTN_1_DATA, BTN_2_NAME, BTN_2_DATA, BTN_3_NAME, BTN_3_DATA
)

from database.database import add_user, save_active_subscription

# --- 🔥 PICS LIST 🔥 ---
PICS = [
    "https://files.catbox.moe/bvwsb0.jpg"
]

# --- 🔥 PREMIUM EMOJI CAPTION (FIXED WITH tg-emoji) 🔥 ---
START_MSG = (
    "<b>Choose Your Perfect Plan <tg-emoji emoji-id=\"5382357040008021292\">😀</tg-emoji></b>\n\n"
    "<tg-emoji emoji-id=\"5116414868357907335\">😀</tg-emoji> Unlock premium materials instantly\n"
    "<tg-emoji emoji-id=\"5123230779593196220\">😀</tg-emoji> Limited-time access • High-quality content\n\n"
    "<tg-emoji emoji-id=\"5256186332669035163\">👛</tg-emoji> Secure UPI Payments\n"
    "<tg-emoji emoji-id=\"5085022089103016925\">😀</tg-emoji> Fast Delivery: Within 1 sec\n"
    "<tg-emoji emoji-id=\"4913497231492908158\">😀</tg-emoji> Trusted by 1000+ users\n\n"
    "<tg-emoji emoji-id=\"5116275208906343429\">😀</tg-emoji> <i>Hurry! Prices may increase soon</i>\n\n"
    "<tg-emoji emoji-id=\"4916105371858240403\">😀</tg-emoji> <b>Select your plan below & get started:</b>"
)

# --- NATIVE STATE MANAGEMENT ---
user_states = {}

# --- 🔥 KURIGRAM COLORED BUTTONS WITH PREMIUM ICONS 🔥 ---
class Button(PyroButton):
    def __init__(self, text, callback_data=None, url=None, web_app=None,
                 login_url=None, user_id=None, switch_inline_query=None,
                 switch_inline_query_current_chat=None, callback_game=None,
                 requires_password=None, pay=None, copy_text=None,
                 icon_custom_emoji_id=None, style=None):
        if style is None:
            lower_text = text.lower()
            if any(x in lower_text for x in ["close", "cancel", "delete", "ban", "❌", "✖️", "back", "⬅️", "reject"]):
                style = ButtonStyle.DANGER
            elif any(x in lower_text for x in ["done", "download", "✅", "success", "add", "➕", "start", "join", "buy", "accept"]):
                style = ButtonStyle.SUCCESS
            else:
                style = ButtonStyle.PRIMARY

        super().__init__(text, callback_data=callback_data, url=url, web_app=web_app,
                         login_url=login_url, user_id=user_id, switch_inline_query=switch_inline_query,
                         switch_inline_query_current_chat=switch_inline_query_current_chat,
                         callback_game=callback_game, requires_password=requires_password,
                         pay=pay, copy_text=copy_text, icon_custom_emoji_id=icon_custom_emoji_id,
                         style=style)

# ==========================================
#               KEYBOARDS
# ==========================================
def main_menu_markup():
    return InlineKeyboardMarkup([
        [Button(BTN_1_NAME, callback_data="buy_btn1", icon_custom_emoji_id=5116414868357907335)],
        [Button(BTN_2_NAME, callback_data="buy_btn2", icon_custom_emoji_id=5123230779593196220)],
        [Button(BTN_3_NAME, callback_data="buy_btn3", icon_custom_emoji_id=5256186332669035163)],
        [Button("Cʟᴏsᴇ", callback_data="close", style=ButtonStyle.DANGER, icon_custom_emoji_id=4916105371858240403)]
    ])

def plans_markup(btn_id):
    return InlineKeyboardMarkup([
        [Button(f"{PLAN_1_DAYS} Dᴀʏs - ₹{PLAN_1_PRICE}", callback_data=f"qr_{btn_id}_{PLAN_1_DAYS}_{PLAN_1_PRICE}", icon_custom_emoji_id=5085022089103016925)],
        [Button(f"{PLAN_2_DAYS} Dᴀʏs - ₹{PLAN_2_PRICE}", callback_data=f"qr_{btn_id}_{PLAN_2_DAYS}_{PLAN_2_PRICE}", icon_custom_emoji_id=5085022089103016925)],
        [Button(f"Lɪғᴇᴛɪᴍᴇ - ₹{PLAN_3_PRICE}", callback_data=f"qr_{btn_id}_{PLAN_3_DAYS}_{PLAN_3_PRICE}", icon_custom_emoji_id=4913497231492908158)],
        [Button("Bᴀᴄᴋ", callback_data="start_menu", icon_custom_emoji_id=5116275208906343429), 
         Button("Cʟᴏsᴇ", callback_data="close", style=ButtonStyle.DANGER)]
    ])

def get_pic_text(text):
    return f"<a href='{random.choice(PICS)}'>&#8203;</a>{text}"

# ==========================================
#             COMMAND HANDLERS
# ==========================================
@Bot.on_message(filters.command("start") & filters.private)
async def start_command(client: Bot, message: Message):
    await add_user(message.from_user.id)
    
    if message.from_user.id in user_states:
        del user_states[message.from_user.id]
    
    await message.reply_text(
        text=get_pic_text(START_MSG),
        reply_markup=main_menu_markup(),
        parse_mode=ParseMode.HTML,
        link_preview_options=LinkPreviewOptions(is_disabled=False, prefer_large_media=True, show_above_text=True)
    )

# ==========================================
#   SCREENSHOT HANDLER (FIXED: ONLY PHOTO)
# ==========================================
@Bot.on_message(filters.photo & filters.private, group=5)
async def handle_screenshot(client: Bot, message: Message):
    user_id = message.from_user.id
    
    if user_id not in user_states:
        return 
        
    state_data = user_states[user_id]
    btn_id = state_data["btn_id"]
    days = state_data["days"]
    price = state_data["price"]
    
    btn_name = BTN_1_NAME if btn_id == "btn1" else (BTN_2_NAME if btn_id == "btn2" else BTN_3_NAME)
    current_time = datetime.datetime.now().strftime("%d-%b-%Y %I:%M %p")
    
    log_caption = (
        f"<blockquote><b>🧾 Nᴇᴡ Pᴀʏᴍᴇɴᴛ Vᴇʀɪғɪᴄᴀᴛɪᴏɴ</b>\n\n"
        f"<b>👤 Usᴇʀ:</b> {message.from_user.mention} (<code>{user_id}</code>)\n"
        f"<b>⏰ Tɪᴍᴇ:</b> {current_time}\n"
        f"<b>📦 Pʟᴀɴ:</b> {days} Dᴀʏs\n"
        f"<b>💰 Aᴍᴏᴜɴᴛ:</b> ₹{price}\n"
        f"<b>🛒 Iᴛᴇᴍ:</b> {btn_name}</blockquote>"
    )
    
    admin_markup = InlineKeyboardMarkup([
        [
            Button("Aᴄᴄᴇᴘᴛ", callback_data=f"accept_{user_id}_{btn_id}_{days}", style=ButtonStyle.SUCCESS, icon_custom_emoji_id=5116414868357907335),
            Button("Rᴇᴊᴇᴄᴛ", callback_data=f"reject_{user_id}", style=ButtonStyle.DANGER, icon_custom_emoji_id=5116275208906343429)
        ]
    ])
    
    try:
        await client.send_photo(
            chat_id=LOG_CHANNEL,
            photo=message.photo.file_id,
            caption=log_caption,
            reply_markup=admin_markup,
            parse_mode=ParseMode.HTML
        )
        
        await message.reply_text("✅ <b>Sᴄʀᴇᴇɴsʜᴏᴛ Sᴇɴᴛ ᴛᴏ Aᴅᴍɪɴs!</b>\n<i>Pʟᴇᴀsᴇ ᴡᴀɪᴛ ғᴏʀ ᴠᴇʀɪғɪᴄᴀᴛɪᴏɴ.</i>", parse_mode=ParseMode.HTML)
        del user_states[user_id]
        
    except Exception as e:
        await message.reply_text(f"❌ <b>Eʀʀᴏʀ:</b> Bot could not send the screenshot to the Log Channel.\n\n<code>{e}</code>", parse_mode=ParseMode.HTML)


# ==========================================
#           CALLBACK QUERIES
# ==========================================
@Bot.on_callback_query()
async def callback_handler(client: Bot, query: CallbackQuery):
    data = query.data
    user_id = query.from_user.id
    chat = query.message.chat

    if data == "close":
        return await query.message.delete()
        
    elif data == "start_menu":
        if user_id in user_states:
            del user_states[user_id]
            
        await query.message.edit_text(
            text=get_pic_text(START_MSG),
            reply_markup=main_menu_markup(),
            parse_mode=ParseMode.HTML,
            link_preview_options=LinkPreviewOptions(is_disabled=False, prefer_large_media=True, show_above_text=True)
        )
        return

    # --- SELECTING PACKAGE ---
    elif data.startswith("buy_"):
        btn_id = data.split("_")[1] 
        btn_name = BTN_1_NAME if btn_id == "btn1" else (BTN_2_NAME if btn_id == "btn2" else BTN_3_NAME)
        
        cap = f"<blockquote><b>🛒 Yᴏᴜ Sᴇʟᴇᴄᴛᴇᴅ: {btn_name}</b>\n\nCʜᴏᴏsᴇ ʏᴏᴜʀ sᴜʙsᴄʀɪᴘᴛɪᴏɴ ᴘʟᴀɴ ʙᴇʟᴏᴡ:</blockquote>"
        await query.message.edit_text(
            text=get_pic_text(cap),
            reply_markup=plans_markup(btn_id),
            parse_mode=ParseMode.HTML,
            link_preview_options=LinkPreviewOptions(is_disabled=False, prefer_large_media=True, show_above_text=True)
        )
        return

    # --- GENERATE QR ---
    elif data.startswith("qr_"):
        _, btn_id, days, price = data.split("_")
        
        qr_url = f"https://quickchart.io/qr?text=upi://pay?pa={UPI_ID}%26pn=Admin%26am={price}%26cu=INR&size=400x400"
        
        ss_markup = InlineKeyboardMarkup([
            [Button("Sᴇɴᴅ Pᴀʏᴍᴇɴᴛ Sᴄʀᴇᴇɴsʜᴏᴛ", callback_data=f"send_ss_{btn_id}_{days}_{price}", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=5382357040008021292)],
            [Button("Bᴀᴄᴋ", callback_data=f"buy_{btn_id}", icon_custom_emoji_id=5116275208906343429)]
        ])
        
        cap = f"<a href='{qr_url}'>&#8203;</a><blockquote><b>💳 Pᴀʏᴍᴇɴᴛ Gᴀᴛᴇᴡᴀʏ</b>\n\n<b>Pʟᴀɴ:</b> {days} Dᴀʏs\n<b>Aᴍᴏᴜɴᴛ:</b> ₹{price}\n<b>UPI ID:</b> <code>{UPI_ID}</code>\n\n<i>Sᴄᴀɴ ᴛʜᴇ QR ᴄᴏᴅᴇ ᴀʙᴏᴠᴇ ᴏʀ ᴄᴏᴘʏ ᴛʜᴇ UPI ID ᴛᴏ ᴘᴀʏ. Oɴᴄᴇ ᴅᴏɴᴇ, ᴄʟɪᴄᴋ ᴛʜᴇ ʙᴜᴛᴛᴏɴ ʙᴇʟᴏᴡ ᴛᴏ sᴇɴᴅ ᴛʜᴇ sᴄʀᴇᴇɴsʜᴏᴛ.</i></blockquote>"
        
        await query.message.edit_text(
            text=cap,
            reply_markup=ss_markup,
            parse_mode=ParseMode.HTML,
            link_preview_options=LinkPreviewOptions(is_disabled=False, prefer_large_media=True, show_above_text=True)
        )
        return

    # --- ASK FOR SCREENSHOT (FIXED CRASH HERE) ---
    elif data.startswith("send_ss_"):
        # Yahan issue tha, split() list mein 5 values banti hai, isliye 2 variables ignore ( _, _, ) karne padenge.
        _, _, btn_id, days, price = data.split("_")
        await query.message.delete()
        
        user_states[user_id] = {
            "btn_id": btn_id,
            "days": days,
            "price": price
        }
        
        await client.send_message(
            chat_id=chat.id,
            text="📸 <b>Pʟᴇᴀsᴇ sᴇɴᴅ ᴛʜᴇ ᴘᴀʏᴍᴇɴᴛ sᴄʀᴇᴇɴsʜᴏᴛ ɴᴏᴡ.</b>\n<i>Mᴀᴋᴇ sᴜʀᴇ ᴛʜᴇ Tʀᴀɴsᴀᴄᴛɪᴏɴ ID ɪs ᴄʟᴇᴀʀʟʏ ᴠɪsɪʙʟᴇ.</i>",
            parse_mode=ParseMode.HTML
        )
        return

    # ==========================================
    #       ADMIN ACTIONS (IN LOG CHANNEL)
    # ==========================================
    
    elif data.startswith("reject_"):
        target_user = int(data.split("_")[1])
        await query.message.edit_caption(caption=f"{query.message.caption}\n\n<b>❌ REJECTED BY ADMIN</b>")
        try:
            await client.send_message(target_user, "❌ <b>Yᴏᴜʀ ᴘᴀʏᴍᴇɴᴛ ᴡᴀs ʀᴇᴊᴇᴄᴛᴇᴅ.</b>")
        except Exception: pass
        return

    # --- ADMIN ACCEPT (1 MINUTE TEST MODE) ---
    elif data.startswith("accept_"):
        _, target_user, btn_id, days = data.split("_")
        target_user = int(target_user)
        
        if btn_id == "btn1":
            links_array, btn_name = BTN_1_DATA, BTN_1_NAME
        elif btn_id == "btn2":
            links_array, btn_name = BTN_2_DATA, BTN_2_NAME
        else:
            links_array, btn_name = BTN_3_DATA, BTN_3_NAME
            
        working_chat_id, working_link = None, None
        
        for chat_data in links_array:
            try:
                await client.get_chat(chat_data["chat_id"])
                working_chat_id, working_link = chat_data["chat_id"], chat_data["link"]
                break
            except Exception: continue
                
        if not working_link:
            return await query.answer("❌ All links dead for this button!", show_alert=True)
            
        expiry_time = datetime.datetime.now() + datetime.timedelta(minutes=1)
        
        await save_active_subscription(target_user, btn_id, working_chat_id, btn_name, expiry_time)
        
        await query.message.edit_caption(caption=f"{query.message.caption}\n\n<b>✅ ACCEPTED (TEST MODE: 1 MIN)</b>\n<i>Access given to: {working_chat_id}</i>")
        
        try:
            await client.send_message(
                chat_id=target_user,
                text=f"🎉 <b>Pᴀʏᴍᴇɴᴛ Aᴘᴘʀᴏᴠᴇᴅ!</b>\n\n🔗 <b>Yᴏᴜʀ Aᴄᴄᴇss Lɪɴᴋ:</b>\n👉 {working_link}\n\n<i>⚠️ TEST MODE: Yᴏᴜ ᴡɪʟʟ ʙᴇ ᴋɪᴄᴋᴇᴅ ɪɴ EXACTLY 1 MINUTE.</i>",
                disable_web_page_preview=True
            )
        except Exception:
            await query.answer("Accepted, but failed to DM user.", show_alert=True)
            
