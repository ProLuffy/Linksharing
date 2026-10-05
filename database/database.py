# +++ Made By Obito [@i_killed_my_clan] +++
import motor.motor_asyncio
from config import DB_URI, DB_NAME

dbclient = motor.motor_asyncio.AsyncIOMotorClient(DB_URI)
database = dbclient[DB_NAME]

user_data = database['users']
admin_data = database['admins']
channel_data = database['channels']
settings_data = database['bot_settings']

# ==========================================
# 👥 USER & ADMIN MANAGEMENT
# ==========================================

async def present_user(user_id: int):
    found = await user_data.find_one({'_id': user_id})
    return bool(found)

async def add_user(user_id: int):
    if not await present_user(user_id):
        await user_data.insert_one({'_id': user_id})

async def full_userbase():
    docs = user_data.find()
    return [doc['_id'] async for doc in docs]

async def del_user(user_id: int):
    await user_data.delete_one({'_id': user_id})

async def is_admin(user_id: int):
    found = await admin_data.find_one({'_id': user_id})
    return bool(found)

async def add_admin(user_id: int):
    if not await is_admin(user_id):
        await admin_data.insert_one({'_id': user_id})
        return True
    return False

async def remove_admin(user_id: int):
    if await is_admin(user_id):
        await admin_data.delete_one({'_id': user_id})
        return True
    return False

async def list_admins():
    docs = admin_data.find()
    return [doc['_id'] async for doc in docs]

# ==========================================
# 📣 CHANNEL MANAGEMENT
# ==========================================

async def save_channel(chat_id: int, title: str = "Channel"):
    await channel_data.update_one(
        {'_id': chat_id},
        {'$set': {'title': title}},
        upsert=True
    )

async def delete_channel(chat_id: int):
    await channel_data.delete_one({'_id': chat_id})
    # If deleted channel was Main Channel, reset it
    cfg = await get_forward_settings()
    if cfg.get("main_channel") == chat_id:
        await update_forward_setting("main_channel", None)

async def get_all_channels():
    """Returns list of dicts: [{'id': -100xxx, 'title': 'Name'}, ...]"""
    docs = channel_data.find()
    channels = []
    async for doc in docs:
        channels.append({'id': doc['_id'], 'title': doc.get('title', f"ID: {doc['_id']}")})
    channels.sort(key=lambda x: x['title'].lower())
    return channels

# ==========================================
# ⚙️ AUTO-FORWARDER SETTINGS (PERSISTENT)
# ==========================================

DEFAULT_SETTINGS = {
    '_id': 'forward_config',
    'is_enabled': True,       # Master Switch ON/OFF
    'forward_tag': False,     # False = Copy (No Tag), True = Forward (With Tag)
    'main_channel': None      # Source Channel ID
}

async def get_forward_settings() -> dict:
    doc = await settings_data.find_one({'_id': 'forward_config'})
    if not doc:
        await settings_data.insert_one(DEFAULT_SETTINGS)
        return DEFAULT_SETTINGS.copy()
    return doc

async def update_forward_setting(key: str, value):
    await settings_data.update_one(
        {'_id': 'forward_config'},
        {'$set': {key: value}},
        upsert=True
    )
    
