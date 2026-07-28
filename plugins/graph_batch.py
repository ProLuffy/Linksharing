
import os
import aiohttp
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.enums import ParseMode

# Users ka session track karne ke liye
IMG_SESSIONS = {}

# 🛠️ HELPER FUNCTION: Upload logic ek hi jagah taki code repeat na ho
async def upload_to_graph(file_path):
    try:
        async with aiohttp.ClientSession() as session:
            with open(file_path, 'rb') as f:
                form = aiohttp.FormData()
                form.add_field('file', f, filename=os.path.basename(file_path))
                
                async with session.post('https://graph.org/upload', data=form) as response:
                    if response.status == 200:
                        json_resp = await response.json()
                        if isinstance(json_resp, list) and 'src' in json_resp[0]:
                            return f"https://graph.org{json_resp[0]['src']}"
    except Exception as e:
        print(f"Graph Upload Error: {e}")
    return None

# --- 1️⃣ BATCH MODE START ---
@Client.on_message(filters.command("img") & filters.private)
async def start_img_session(client: Client, message: Message):
    user_id = message.from_user.id
    IMG_SESSIONS[user_id] = []
    
    await message.reply(
        "<blockquote><b>📸 Bᴀᴛᴄʜ Mᴏᴅᴇ Oɴ!</b>\n\n"
        "Bhai, ab 10, 20 ya 50 jitni photos hain bhej de.\n"
        "Aakhir mein bas <code>/done</code> type kar dena.</blockquote>",
        parse_mode=ParseMode.HTML
    )

# --- 2️⃣ SMART PHOTO HANDLER ---
@Client.on_message(filters.photo & filters.private)
async def handle_photos(client: Client, message: Message):
    user_id = message.from_user.id
    
    # 📌 AGAR BATCH MODE ON HAI (Multipe pics)
    if user_id in IMG_SESSIONS:
        IMG_SESSIONS[user_id].append(message)
        return
        
    # 📌 AGAR DIRECT PHOTO BHEJI HAI (Single pic)
    status_msg = await message.reply("<blockquote><i>🔄 Uᴘʟᴏᴀᴅɪɴɢ...</i></blockquote>", parse_mode=ParseMode.HTML)
    
    file_path = await message.download()
    link = await upload_to_graph(file_path)
    
    if os.path.exists(file_path):
        os.remove(file_path)
        
    if link:
        final_text = f"<b>✅ Uᴘʟᴏᴀᴅ Sᴜᴄᴄᴇssғᴜʟ!</b>\n\n<pre language='python'>PICS = [\n    \"{link}\"\n]</pre>"
        await status_msg.edit(final_text, parse_mode=ParseMode.HTML)
    else:
        await status_msg.edit("<blockquote><b>❌ Uᴘʟᴏᴀᴅ Fᴀɪʟᴇᴅ!</b> Sᴇʀᴠᴇʀ ɪssᴜᴇ.</blockquote>", parse_mode=ParseMode.HTML)

# --- 3️⃣ BATCH MODE END PROCESSOR ---
@Client.on_message(filters.command("done") & filters.private)
async def process_batch_photos(client: Client, message: Message):
    user_id = message.from_user.id
    
    if user_id not in IMG_SESSIONS or len(IMG_SESSIONS[user_id]) == 0:
        return await message.reply("<blockquote><b>❌ Kᴏɪ ᴘʜᴏᴛᴏ ɴᴀʜɪ ᴍɪʟɪ!</b> Pehle `/img` bhej kar photos send kar.</blockquote>", parse_mode=ParseMode.HTML)
    
    messages = IMG_SESSIONS[user_id]
    total_photos = len(messages)
    status_msg = await message.reply(f"<blockquote><i>🔄 Pʀᴏᴄᴇssɪɴɢ {total_photos} ᴘʜᴏᴛᴏs... Pʟᴇᴀsᴇ ᴡᴀɪᴛ.</i></blockquote>", parse_mode=ParseMode.HTML)
    
    links = []
    for index, msg in enumerate(messages, start=1):
        try:
            if index % 5 == 0:
                try: await status_msg.edit(f"<blockquote><i>🔄 Uᴘʟᴏᴀᴅɪɴɢ... ({index}/{total_photos})</i></blockquote>", parse_mode=ParseMode.HTML)
                except: pass
            
            file_path = await msg.download()
            link = await upload_to_graph(file_path)
            
            if link:
                links.append(link)
                
            if os.path.exists(file_path):
                os.remove(file_path)
                
        except Exception as e:
            continue

    # Session Clear Karo
    del IMG_SESSIONS[user_id]
    
    if not links:
        return await status_msg.edit("<blockquote><b>❌ Sᴀᴀʀɪ ᴜᴘʟᴏᴀᴅs ғᴀɪʟ ʜᴏ ɢᴀʏɪ!</b></blockquote>", parse_mode=ParseMode.HTML)
    
    # EXACT FORMAT WALA OUTPUT GENERATE KARO
    formatted_string = "PICS = [\n"
    formatted_string += ",\n".join([f'    "{link}"' for link in links])
    formatted_string += "\n]"
    
    final_text = f"<b>✅ Bᴀᴛᴄʜ Sᴜᴄᴄᴇssғᴜʟ ({len(links)}/{total_photos})!</b>\n\n<pre language='python'>{formatted_string}</pre>"
    await status_msg.edit(final_text, parse_mode=ParseMode.HTML)
