
import os
import aiohttp
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.enums import ParseMode

# Dictionary to track user sessions and their received photos
IMG_SESSIONS = {}

# 🛠️ HELPER FUNCTION: Uploads image to Graph.org (With Browser Spoofing)
async def upload_to_graph(file_path):
    try:
        # 🛑 FIX: Spoofing a real browser so the server doesn't block the VPS
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36",
            "Referer": "https://telegra.ph/"
        }
        
        async with aiohttp.ClientSession(headers=headers) as session:
            with open(file_path, 'rb') as f:
                form = aiohttp.FormData()
                form.add_field('file', f, filename=os.path.basename(file_path))
                
                async with session.post('https://telegra.ph/upload', data=form) as response:
                    if response.status == 200:
                        json_resp = await response.json()
                        if isinstance(json_resp, list) and 'src' in json_resp[0]:
                            return f"https://graph.org{json_resp[0]['src']}"
                    else:
                        error_text = await response.text()
                        print(f"❌ [Server Error] Status: {response.status}, Response: {error_text}")
                        
    except Exception as e:
        print(f"❌ [Python Error] Graph Upload Error: {e}")
        
    return None

# --- 1️⃣ BATCH MODE START ---
@Client.on_message(filters.command("img") & filters.private)
async def start_img_session(client: Client, message: Message):
    user_id = message.from_user.id
    
    # Initialize session with an empty list for photos and a placeholder for the tracking message
    IMG_SESSIONS[user_id] = {
        "photos": [],
        "tracker_msg": None
    }
    
    await message.reply(
        "<blockquote><b>📸 Batch Upload Mode Activated!</b>\n\n"
        "Please send all your photos now.\n"
        "When you are finished sending, simply type <code>/done</code>.</blockquote>",
        parse_mode=ParseMode.HTML
    )

# --- 2️⃣ SMART PHOTO HANDLER & COUNTER ---
@Client.on_message(filters.photo & filters.private)
async def handle_photos(client: Client, message: Message):
    user_id = message.from_user.id
    
    # 📌 IF BATCH MODE IS ACTIVE
    if user_id in IMG_SESSIONS:
        IMG_SESSIONS[user_id]["photos"].append(message)
        count = len(IMG_SESSIONS[user_id]["photos"])
        
        status_text = f"<blockquote><i>📥 Received {count} photos so far... Keep sending or type /done.</i></blockquote>"
        
        # Edit the tracker message to update the count, or send a new one if it doesn't exist
        if not IMG_SESSIONS[user_id]["tracker_msg"]:
            tracker = await message.reply(status_text, parse_mode=ParseMode.HTML)
            IMG_SESSIONS[user_id]["tracker_msg"] = tracker
        else:
            try:
                await IMG_SESSIONS[user_id]["tracker_msg"].edit(status_text, parse_mode=ParseMode.HTML)
            except Exception:
                pass # Ignores errors if the text is exactly the same
        return
        
    # 📌 IF SINGLE DIRECT PHOTO IS SENT
    status_msg = await message.reply("<blockquote><i>🔄 Uploading to server...</i></blockquote>", parse_mode=ParseMode.HTML)
    
    file_path = await message.download()
    link = await upload_to_graph(file_path)
    
    if os.path.exists(file_path):
        os.remove(file_path)
        
    if link:
        final_text = f"<b>✅ Upload Successful!</b>\n\n<pre language='python'>PICS = [\n    \"{link}\"\n]</pre>"
        await status_msg.edit(final_text, parse_mode=ParseMode.HTML)
    else:
        await status_msg.edit("<blockquote><b>❌ Upload Failed!</b> The server rejected the file.</blockquote>", parse_mode=ParseMode.HTML)

# --- 3️⃣ BATCH MODE END PROCESSOR ---
@Client.on_message(filters.command("done") & filters.private)
async def process_batch_photos(client: Client, message: Message):
    user_id = message.from_user.id
    
    if user_id not in IMG_SESSIONS or len(IMG_SESSIONS[user_id]["photos"]) == 0:
        return await message.reply("<blockquote><b>❌ No photos found!</b> Please send <code>/img</code> first and send some photos.</blockquote>", parse_mode=ParseMode.HTML)
    
    messages = IMG_SESSIONS[user_id]["photos"]
    total_photos = len(messages)
    
    # Clean up the tracker message to keep the chat tidy
    if IMG_SESSIONS[user_id]["tracker_msg"]:
        try: await IMG_SESSIONS[user_id]["tracker_msg"].delete()
        except: pass

    status_msg = await message.reply(f"<blockquote><i>🔄 Processing {total_photos} photos... Please wait.</i></blockquote>", parse_mode=ParseMode.HTML)
    
    links = []
    for index, msg in enumerate(messages, start=1):
        try:
            if index % 2 == 0:
                try: await status_msg.edit(f"<blockquote><i>🔄 Uploading... ({index}/{total_photos})</i></blockquote>", parse_mode=ParseMode.HTML)
                except: pass
            
            file_path = await msg.download()
            link = await upload_to_graph(file_path)
            
            if link:
                links.append(link)
                
            if os.path.exists(file_path):
                os.remove(file_path)
            
            # 🛑 CRITICAL FIX: Sleep to prevent graph.org from blocking the bot's IP
            await asyncio.sleep(1.5)
                
        except Exception as e:
            continue

    del IMG_SESSIONS[user_id]
    
    if not links:
        return await status_msg.edit("<blockquote><b>❌ All uploads failed!</b> The server might be temporarily down or blocking requests.</blockquote>", parse_mode=ParseMode.HTML)
    
    # EXACT FORMAT OUTPUT
    formatted_string = "PICS = [\n"
    formatted_string += ",\n".join([f'    "{link}"' for link in links])
    formatted_string += "\n]"
    
    final_text = f"<b>✅ Batch Successful ({len(links)}/{total_photos})!</b>\n\n<pre language='python'>{formatted_string}</pre>"
    await status_msg.edit(final_text, parse_mode=ParseMode.HTML)
    
