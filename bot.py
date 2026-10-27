# +++ Modified By obito [telegram username: @i_killed_my_clan]

import pyromod.listen
import asyncio
import sys
from datetime import datetime
from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.handlers import MessageHandler
from config import API_HASH, APP_ID, LOGGER, TG_BOT_TOKEN, TG_BOT_WORKERS, PORT, OWNER_ID
from plugins import web_server
import pyrogram.utils
from aiohttp import web

# 🆕 Import for Userbot Auto-Start
from database.database import get_all_sessions
from plugins.login import USER_CLIENTS
from plugins.autoforward import auto_forward_channel_post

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

    # 🆕 Function to auto-start all saved userbots on VPS restart
    async def start_saved_userbots(self):
        sessions = await get_all_sessions()
        for s in sessions:
            try:
                uid = s['id']
                ubot = Client(f"ubot_{uid}", session_string=s['session'], api_id=APP_ID, api_hash=API_HASH)
                ubot.add_handler(MessageHandler(auto_forward_channel_post, filters.channel))
                await ubot.start()
                USER_CLIENTS[uid] = ubot
                self.LOGGER(__name__).info(f"✅ Userbot Auto-Started for User ID: {uid}")
            except Exception as e:
                self.LOGGER(__name__).error(f"❌ Failed to start userbot for {uid}: {e}")

    async def start(self, *args, **kwargs):
        await super().start()
        usr_bot_me = await self.get_me()
        self.uptime = datetime.now()

        # Notify owner of bot restart
        try:
            await self.send_message(
                chat_id=OWNER_ID,
                text="<b><blockquote>🤖 Bot Restarted ♻️</blockquote></b>",
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            self.LOGGER(__name__).warning(f"Failed to notify owner ({OWNER_ID}) of bot start: {e}")

        self.set_parse_mode(ParseMode.HTML)
        self.LOGGER(__name__).info("Bot Running..!\n\nCreated by \nhttps://t.me/ProObito")
        self.LOGGER(__name__).info(f"{name}")
        self.username = usr_bot_me.username

        # 🆕 Start Userbots concurrently
        await self.start_saved_userbots()

        # Web-response
        try:
            app = web.AppRunner(await web_server())
            await app.setup()
            bind_address = "0.0.0.0"
            await web.TCPSite(app, bind_address, PORT).start()
            self.LOGGER(__name__).info(f"Web server started on {bind_address}:{PORT}")
        except Exception as e:
            self.LOGGER(__name__).error(f"Failed to start web server: {e}")

    async def stop(self, *args):
        await super().stop()
        
        # Stop all userbots safely
        for uid, ubot in USER_CLIENTS.items():
            try:
                await ubot.stop()
            except:
                pass
                
        self.LOGGER(__name__).info("Bot stopped.")

# Global cancel flag for broadcast
is_canceled = False
cancel_lock = asyncio.Lock()

if __name__ == "__main__":
    Bot().run()
    
