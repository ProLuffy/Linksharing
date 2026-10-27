import pyromod
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.handlers import MessageHandler
from pyrogram.errors import (
    PhoneNumberInvalid, PhoneCodeInvalid, PhoneCodeExpired,
    SessionPasswordNeeded, PasswordHashInvalid
)

from database.database import get_session, set_session, delete_session, get_all_sessions
from config import APP_ID, API_HASH
from plugins.start import is_staff
from plugins.autoforward import auto_forward_channel_post  # Forwarding engine import kiya

# Yahan hum saare active userbots ko store karenge
USER_CLIENTS = {}

@Client.on_message(filters.command("login") & filters.private)
async def login_command(bot: Client, message: Message):
    if not await is_staff(message.from_user.id):
        return await message.reply("🚫 Only admins can login.")

    try:
        user_id = message.from_user.id
        if await get_session(user_id) or user_id in USER_CLIENTS:
            return await message.reply("❌ **You are already logged in. Use /logout first.**")

        phone_msg = await bot.ask(
            user_id,
            "<blockquote>📱 **Send your phone number with country code**\nExample: <code>+917xxxxxxxxx</code></blockquote>",
            timeout=300
        )
        if phone_msg.text == "/cancel":
            return await phone_msg.reply("❌ Cancelled")

        temp_client = Client(":memory:", api_id=API_ID, api_hash=API_HASH)
        await temp_client.connect()

        try:
            code = await temp_client.send_code(phone_msg.text)
        except PhoneNumberInvalid:
            await temp_client.disconnect()
            return await phone_msg.reply("❌ Invalid phone number. Try again.")

        otp_msg = await bot.ask(
            user_id,
            "<blockquote>💬 **OTP Sent!**\nSend the OTP like: <code>1 2 3 4 5</code>\n<i>(Type /cancel to stop)</i></blockquote>",
            timeout=300
        )
        if otp_msg.text == "/cancel":
            await temp_client.disconnect()
            return await otp_msg.reply("❌ Cancelled")

        try:
            await temp_client.sign_in(phone_msg.text, code.phone_code_hash, otp_msg.text.replace(" ", ""))
        except PhoneCodeInvalid:
            await temp_client.disconnect()
            return await otp_msg.reply("❌ Invalid OTP. Use /login again.")
        except PhoneCodeExpired:
            await temp_client.disconnect()
            return await otp_msg.reply("❌ OTP expired.")
        except SessionPasswordNeeded:
            pass_msg = await bot.ask(
                user_id,
                "<blockquote>🔐 **Two-Step Verification Enabled!**\nPlease enter your 2FA password:</blockquote>",
                timeout=300
            )
            if pass_msg.text == "/cancel":
                await temp_client.disconnect()
                return await pass_msg.reply("❌ Cancelled")
            try:
                await temp_client.check_password(pass_msg.text)
            except PasswordHashInvalid:
                await temp_client.disconnect()
                return await pass_msg.reply("❌ Wrong password.")

        # Extract session and disconnect temp client
        session_string = await temp_client.export_session_string()
        await temp_client.disconnect()

        # Save to Database
        await set_session(user_id, session_string)
        
        # 🔥 DYNAMIC USERBOT START & BIND TO AUTO-FORWARDER 🔥
        ubot = Client(f"ubot_{user_id}", session_string=session_string, api_id=API_ID, api_hash=API_HASH)
        
        # Link Auto-Forward logic directly to Userbot
        ubot.add_handler(MessageHandler(auto_forward_channel_post, filters.channel))
        
        await ubot.start()
        USER_CLIENTS[user_id] = ubot

        await message.reply("<blockquote>✅ **Lᴏɢɪɴ Sᴜᴄᴄᴇssғᴜʟ!**\nYour account is now connected and the Auto-Forwarder Engine (Restricted Bypass) is active on your ID.</blockquote>", parse_mode="HTML")

    except Exception as e:
        await message.reply(f"❌ Error during login: <code>{e}</code>")


@Client.on_message(filters.command("logout") & filters.private)
async def logout_command(bot: Client, message: Message):
    uid = message.from_user.id
    if not await is_staff(uid): return

    if uid in USER_CLIENTS:
        try:
            await USER_CLIENTS[uid].stop()
        except Exception:
            pass
        del USER_CLIENTS[uid]

    await delete_session(uid)
    await message.reply("<blockquote>✅ **Lᴏɢɢᴇᴅ Oᴜᴛ!**\nYour Userbot session has been deleted and stopped.</blockquote>", parse_mode="HTML")
  
