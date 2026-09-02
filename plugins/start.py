import asyncio
import datetime
import random
from pyrogram import filters
from pyrogram.enums import ParseMode, ButtonStyle
from pyrogram.types import (
    InlineKeyboardMarkup, 
    CallbackQuery, 
    Message,
    InputMediaPhoto
)
from pyrogram.types import InlineKeyboardButton as PyroButton

from bot import Bot

# Config se BTN_4 ko bhi import kiya hai
from config import (
    UPI_ID, LOG_CHANNEL,
    PLAN_1_DAYS, PLAN_1_PRICE, PLAN_2_DAYS, PLAN_2_PRICE, PLAN_3_DAYS, PLAN_3_PRICE,
    BTN_1_NAME, BTN_1_DATA, BTN_2_NAME, BTN_2_DATA, BTN_3_NAME, BTN_3_DATA, BTN_4_NAME, BTN_4_DATA
)

from database.database import add_user, save_active_subscription

# --- 🔥 PICS LIST 🔥 ---
PICS = [
    "https://files.catbox.moe/bvwsb0.jpg"
]

# --- 🔥 PREMIUM EMOJI CAPTION 🔥 ---
START_MSG = (
    "<b>Choose Your Perfect Plan <emoji id=\"5382357040008021292\">😀</emoji></b>\n\n"
    "<emoji id=\"5116414868357907335\">😀</emoji> Unlock premium materials instantly\n"
    "<emoji id=\"5123230779593196220\">😀</emoji> Limited-time access • High-quality content\n\n"
    "<emoji id=\"5256186332669035163\">👛</emoji> Secure UPI Payments\n"
    "<emoji id=\"5085022089103016925\">😀</emoji> Fast Delivery: Within 1 sec\n"
    "<emoji id=\"4913497231492908158\">😀</emoji> Trusted by 1000+ users\n\n"
    "<emoji id=\"5116275208906343429\">😀</emoji> <i>Hurry! Prices may increase soon</i>\n\n"
    "<emoji id=\"4916105371858240403\">😀</emoji> <b>Select your plan below & get started:</b>"
)

user_states = {}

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

def main_menu_markup():
    return InlineKeyboardMarkup([
        [
            Button(BTN_1_NAME, callback_data="buy_btn1", icon_custom_emoji_id=5116414868357907335),
            Button(BTN_2_NAME, callback_data="buy_btn2", icon_custom_emoji_id=5123230779593196220)
        ],
        [
            Button(BTN_3_NAME, callback_data="buy_btn3", icon_custom_emoji_id=5256186332669035163),
            Button(BTN_4_NAME, callback_data="buy_btn4", icon_custom_emoji_id=5085022089103016925)
        ],
        [Button("Cʟᴏsᴇ", callback_data="close", style=ButtonStyle.DANGER, icon_custom_emoji_id=4916105371858240403)]
    ])

def plans_markup(btn_id):
    return InlineKeyboardMarkup([
        [Button(f"{PLAN_1_DAYS} Dᴀʏs - ₹{PLAN_1_PRICE}", callback_data=f"qr_{btn_id}_{PLAN_1_DAYS}_{PLAN_1_PRICE}", icon_custom_emoji_id=5085022089103016925)],
        [Button(f"{PLAN_2_DAYS} Dᴀʏs - ₹{PLAN_2_PRICE}", callback_data=f"qr_{btn_id}_{PLAN_2_DAYS}_{PLAN_2_PRICE}", icon_custom_emoji_id=5085022089103016925)],
        [Button(f"Lɪғᴇᴛɪᴍᴇ - ₹{PLAN_3_PRICE}", callback_data=f"qr_{btn_id}_{PLAN_3_DAYS}_{PLAN_3_PRICE}", icon_custom_emoji_id=4913497231492908158)],
        [Button("Bᴀᴄᴋ", callback_data="start_menu", icon_custom_emoji_id=5116275208906343429), 
         Button("Cʟᴏsᴇ", callback_data="close", style=ButtonStyle.DANGER, icon_custom_emoji_id=4916105371858240403)]
    ])

@Bot.on_message(filters.command("start") & filters.private)
async def start_command(client: Bot, message: Message):
    await add_user(message.from_user.id)
    if message.from_user.id in user_states:
        del user_states[message.from_user.id]
    
    await message.reply_photo(
        photo=random.choice(PICS),
        caption=START_MSG,
        reply_markup=main_menu_markup(),
        parse_mode=ParseMode.HTML
    )

@Bot.on_message(filters.photo & filters.private, group=5)
async def handle_screenshot(client: Bot, message: Message):
    user_id = message.from_user.id
    if user_id not in user_states:
        return 
        
    state_data = user_states[user_id]
    btn_id = state_data["btn_id"]
    days = state_data["days"]
    price = state_data["price"]
    
    if btn_id == "btn1": btn_name = BTN_1_NAME
    elif btn_id == "btn2": btn_name = BTN_2_NAME
    elif btn_id == "btn3": btn_name = BTN_3_NAME
    else: btn_name = BTN_4_NAME

    current_time = datetime.datetime.now().strftime("%d-%b-%Y %I:%M %p")
    
    # --- 🔥 VIP LOG CHANNEL CAPTION 🔥 ---
    log_caption = (
        f"<emoji id=\"5472180551517477902\">📸</emoji> <b>𝐍𝐞𝐰 𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐕𝐞𝐫𝐢𝐟𝐢𝐜𝐚𝐭𝐢𝐨𝐧</b>\n\n"
        f"<emoji id=\"5384115975144616620\">👤</emoji> <b>𝐔𝐬𝐞𝐫:</b> {message.from_user.mention} (<code>{user_id}</code>)\n"
        f"<emoji id=\"6219549292458150316\">⏰</emoji> <b>𝐓𝐢𝐦𝐞:</b> {current_time}\n"
        f"<emoji id=\"5406745015365943482\">📦</emoji> <b>𝐏𝐥𝐚𝐧:</b> {days} Dᴀʏs\n"
        f"<emoji id=\"5379872186678914958\">💰</emoji> <b>𝐀𝐦𝐨𝐮𝐧𝐭:</b> ₹{price}\n"
        f"<emoji id=\"6248772353019355067\">🛒</emoji> <b>𝐈𝐭𝐞𝐦:</b> {btn_name}"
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
        
        # --- 🔥 SUCCESS MSG ---
        await message.reply_text(
            f"<emoji id=\"5116414868357907335\">✅</emoji> <b>𝐒𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 𝐒𝐞𝐧𝐭 𝐭𝐨 𝐀𝐝𝐦𝐢𝐧𝐬!</b>\n"
            f"<emoji id=\"5406745015365943482\">⏳</emoji> <i>Please wait for verification.</i>", 
            parse_mode=ParseMode.HTML
        )
        del user_states[user_id]
    except Exception as e:
        await message.reply_text(f"<emoji id=\"5116275208906343429\">❌</emoji> <b>𝐄𝐫𝐫𝐨𝐫:</b> Bot could not send the screenshot to Log Channel.\n\n<code>{e}</code>", parse_mode=ParseMode.HTML)

async def kick_user_after_delay(client, chat_id, user_id, delay_seconds, btn_name):
    await asyncio.sleep(delay_seconds)
    try:
        await client.ban_chat_member(chat_id, user_id)
        await client.unban_chat_member(chat_id, user_id)
        
        # --- 🔥 VIP EXPIRED MSG ---
        await client.send_message(
            chat_id=user_id,
            text=(
                f"<emoji id=\"5440660757194744323\">⚠️</emoji> <b>𝐒𝐮𝐛𝐬𝐜𝐫𝐢𝐩𝐭𝐢𝐨𝐧 𝐄𝐱𝐩𝐢𝐫𝐞𝐝!</b>\n\n"
                f"Your access to <b>{btn_name}</b> has been revoked.\n\n"
                f"<emoji id=\"5384115975144616620\">♻️</emoji> <i>Please renew your plan to get access again.</i>"
            ),
            parse_mode=ParseMode.HTML
        )
    except Exception as e:
        print(f"Kick error: {e}")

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
        
        media = InputMediaPhoto(random.choice(PICS), caption=START_MSG, parse_mode=ParseMode.HTML)
        await query.message.edit_media(media=media, reply_markup=main_menu_markup())
        return

    elif data.startswith("buy_"):
        btn_id = data.split("_")[1] 
        
        cap = (
            f"<b><emoji id=\"5258391252914676042\">😀</emoji> Premium Content Included:</b>\n"
            f"<emoji id=\"6219525412439984045\">😀</emoji> Instagram Viral Videos\n"
            f"<emoji id=\"6222029992553875665\">😀</emoji> Viral Demand Videos\n"
            f"<emoji id=\"6219618059179526172\">😀</emoji> Paki Collection\n"
            f"<emoji id=\"6219826747345471627\">😀</emoji> Snapchat Videos\n"
            f"<emoji id=\"6219909202127620214\">😀</emoji> Tango Live\n"
            f"<emoji id=\"6219549292458150316\">😀</emoji> ...and many more exclusive updates!\n\n"
            f"<emoji id=\"5384115975144616620\">😀</emoji> <b>Best membership in the whole market!</b>\n\n"
            f"<emoji id=\"4916105371858240403\">😀</emoji> <b>Choose Your Plan Duration Below:</b> <emoji id=\"5406745015365943482\">😀</emoji>"
        )
        
        media = InputMediaPhoto(random.choice(PICS), caption=cap, parse_mode=ParseMode.HTML)
        await query.message.edit_media(media=media, reply_markup=plans_markup(btn_id))
        return

    elif data.startswith("qr_"):
        _, btn_id, days, price = data.split("_")
        qr_url = f"https://quickchart.io/qr?text=upi://pay?pa={UPI_ID}%26pn=Admin%26am={price}%26cu=INR&size=400x400"
        
        ss_markup = InlineKeyboardMarkup([
            [Button("Sᴇɴᴅ Pᴀʏᴍᴇɴᴛ Sᴄʀᴇᴇnsʜᴏᴛ", callback_data=f"send_ss_{btn_id}_{days}_{price}", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=5382357040008021292)],
            [Button("Bᴀᴄᴋ", callback_data=f"buy_{btn_id}", icon_custom_emoji_id=5116275208906343429)]
        ])
        
        cap = (
            f"<emoji id=\"5264895611517300926\">🏦</emoji> <b>𝐏𝐚𝐲 & 𝐀𝐜𝐭𝐢𝐯𝐚𝐭𝐞 𝐘𝐨𝐮𝐫 𝐏𝐥𝐚𝐧</b>\n\n"
            f"<emoji id=\"5379872186678914958\">💰</emoji> <b>𝐏𝐚𝐲 𝐄𝐱𝐚𝐜𝐭𝐥𝐲:</b> ₹{price}.00\n"
            f"<emoji id=\"6248772353019355067\">👛</emoji> <b>𝐔𝐏𝐈 𝐈𝐃:</b> <code>{UPI_ID}</code>\n\n"
            f"<b>𝐂𝐨𝐦𝐩𝐥𝐞𝐭𝐞 𝐭𝐡𝐞𝐬𝐞 𝟐 𝐬𝐢𝐦𝐩𝐥𝐞 𝐬𝐭𝐞𝐩𝐬:</b>\n\n"
            f"<emoji id=\"5440410042773824003\">🔳</emoji> Scan the QR code or use the UPI ID.\n\n"
            f"<emoji id=\"5472180551517477902\">📸</emoji> Send the payment screenshot.\n\n"
            f"<emoji id=\"5440660757194744323\">‼️</emoji> Make sure to send the payment screenshot."
        )
        
        media = InputMediaPhoto(qr_url, caption=cap, parse_mode=ParseMode.HTML)
        await query.message.edit_media(media=media, reply_markup=ss_markup)
        return

    elif data.startswith("send_ss_"):
        _, _, btn_id, days, price = data.split("_")
        await query.message.delete()
        user_states[user_id] = {"btn_id": btn_id, "days": days, "price": price}
        
        # --- 🔥 VIP ASK SS MSG ---
        await client.send_message(
            chat_id=chat.id,
            text=(
                f"<emoji id=\"5472180551517477902\">📸</emoji> <b>𝐏𝐥𝐞𝐚𝐬𝐞 𝐬𝐞𝐧𝐝 𝐭𝐡𝐞 𝐩𝐚𝐲𝐦𝐞𝐧𝐭 𝐬𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 𝐧𝐨𝐰.</b>\n"
                f"<emoji id=\"5440660757194744323\">‼️</emoji> <i>Make sure the Transaction ID is clearly visible.</i>"
            ),
            parse_mode=ParseMode.HTML
        )
        return

    elif data.startswith("reject_"):
        target_user = int(data.split("_")[1])
        await query.message.edit_caption(caption=f"{query.message.caption}\n\n<emoji id=\"5116275208906343429\">❌</emoji> <b>REJECTED BY ADMIN</b>")
        try:
            await client.send_message(target_user, f"<emoji id=\"5116275208906343429\">❌</emoji> <b>𝐘𝐨𝐮𝐫 𝐩𝐚𝐲𝐦𝐞𝐧𝐭 𝐰𝐚𝐬 𝐫𝐞𝐣𝐞𝐜𝐭𝐞𝐝.</b>")
        except Exception: pass
        return

    elif data.startswith("accept_"):
        _, target_user, btn_id, days = data.split("_")
        target_user = int(target_user)
        
        if btn_id == "btn1": chats_array, btn_name = BTN_1_DATA, BTN_1_NAME
        elif btn_id == "btn2": chats_array, btn_name = BTN_2_DATA, BTN_2_NAME
        elif btn_id == "btn3": chats_array, btn_name = BTN_3_DATA, BTN_3_NAME
        else: chats_array, btn_name = BTN_4_DATA, BTN_4_NAME
            
        working_chat_id = None
        working_link = None
        
        for chat_item in chats_array:
            chat_id = chat_item["chat_id"] if isinstance(chat_item, dict) else chat_item
            try:
                await client.get_chat(chat_id)
                invite = await client.create_chat_invite_link(chat_id=chat_id, member_limit=1)
                working_chat_id = chat_id
                working_link = invite.invite_link
                break
            except Exception as e:
                print(f"Chat {chat_id} failed: {e}")
                continue
                
        if not working_link:
            return await query.answer("❌ Bot is not admin in any of the channels or all links failed!", show_alert=True)
            
        expiry_time = datetime.datetime.now() + datetime.timedelta(minutes=1)
        await save_active_subscription(target_user, btn_id, working_chat_id, btn_name, expiry_time)
        
        await query.message.edit_caption(caption=f"{query.message.caption}\n\n<emoji id=\"5116414868357907335\">✅</emoji> <b>ACCEPTED & LINK GENERATED (1 MIN TEST)</b>\n<i>Chat ID: {working_chat_id}</i>")
        
        try:
            # --- 🔥 VIP LINK DELIVERY MSG ---
            await client.send_message(
                chat_id=target_user,
                text=(
                    f"<emoji id=\"5382357040008021292\">🎉</emoji> <b>𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐀𝐩𝐩𝐫𝐨𝐯𝐞𝐝!</b>\n\n"
                    f"<emoji id=\"6248772353019355067\">🔗</emoji> <b>𝐘𝐨𝐮𝐫 𝐅𝐫𝐞𝐬𝐡 𝐀𝐜𝐜𝐞𝐬𝐬 𝐋𝐢𝐧𝐤:</b>\n"
                    f"👉 {working_link}\n\n"
                    f"<emoji id=\"5440660757194744323\">⚠️</emoji> <i>TEST MODE: You will be kicked in EXACTLY 1 MINUTE.</i>"
                ),
                disable_web_page_preview=True
            )
            
            asyncio.create_task(kick_user_after_delay(client, working_chat_id, target_user, 60, btn_name))
            
        except Exception:
            await query.answer("Accepted, but failed to DM user.", show_alert=True)
            
