# +++ Modified By obito [telegram username: @i_killed_my_clan]
import pyromod.listen
import asyncio
import sys
from datetime import datetime
from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.handlers import MessageHandler, ChatMemberUpdatedHandler
from config import API_HASH, APP_ID, LOGGER, TG_BOT_TOKEN, TG_BOT_WORKERS, PORT, OWNER_ID
from plugins import web_server
import pyrogram.utils
from aiohttp import web

from database.database import get_all_sessions
from plugins.login import USER_CLIENTS
from plugins.autoforward import auto_forward_channel_post, userbot_joined_channel_alert

pyrogram.utils.MIN_CHANNEL_ID = -1009147483647

name = """
Links Sharing Started
"""

class Bot(Client):
    def __init__(self):
        super().__init__(
            name="Bot",
            api_hash=API_HASH,
            api_id=APP_ID,
            plugins={"root": "plugins"},
            workers=TG_BOT_WORKERS,
            bot_token=TG_BOT_TOKEN,
        )
        self.LOGGER = LOGGER

    async def start_saved_userbots(self):
        sessions = await get_all_sessions()
        for s in sessions:
            try:
                uid = s['id']
                ubot = Client(f"ubot_{uid}", session_string=s['session'], api_id=APP_ID, api_hash=API_HASH)
                
                # 🔥 THE ULTIMATE FIX: ~filters.me catches BOTH Channels & Supergroups (Betting Groups)
                ubot.add_handler(MessageHandler(auto_forward_channel_post, ~filters.me))
                ubot.add_handler(ChatMemberUpdatedHandler(userbot_joined_channel_alert))
                
                await ubot.start()
                USER_CLIENTS[uid] = ubot
                self.LOGGER(__name__).info(f"✅ Userbot Auto-Started for User ID: {uid}")
            except Exception as e:
                self.LOGGER(__name__).error(f"❌ Failed to start userbot for {uid}: {e}")

    async def start(self, *args, **kwargs):
        await super().start()
        usr_bot_me = await self.get_me()
        self.uptime = datetime.now()

        try:
            await self.send_message(
                chat_id=OWNER_ID,
                text="<b><blockquote>🤖 Bot Restarted ♻️</blockquote></b>",
                parse_mode=ParseMode.HTML
            )
        except Exception:
            pass

        self.set_parse_mode(ParseMode.HTML)
        self.LOGGER(__name__).info("Bot Running..!")
        self.username = usr_bot_me.username

        await self.start_saved_userbots()

        try:
            app = web.AppRunner(await web_server())
            await app.setup()
            bind_address = "0.0.0.0"
            await web.TCPSite(app, bind_address, PORT).start()
        except Exception:
            pass

    async def stop(self, *args):
        await super().stop()
        for uid, ubot in USER_CLIENTS.items():
            try: await ubot.stop()
            except: pass

if __name__ == "__main__":
    Bot().run()
    
