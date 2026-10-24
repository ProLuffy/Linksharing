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
# 📣 CHANNEL DATA MANAGEMENT (NAMES/TITLES)
# ==========================================

async def save_channel(chat_id: int, title: str = "Channel"):
    await channel_data.update_one(
        {'_id': chat_id},
        {'$set': {'title': title}},
        upsert=True
    )

# 🛑 YAHAN THA WO GAYAB HUA CODE!
async def delete_channel(chat_id: int):
    await channel_data.delete_one({'_id': chat_id})
    # Clean up from both main and target lists automatically
    await settings_data.update_one(
        {'_id': 'forward_config'},
        {'$pull': {'main_channels': chat_id, 'target_channels': chat_id}}
    )

async def get_all_channels():
    docs = channel_data.find()
    channels = []
    async for doc in docs:
        channels.append({'id': doc['_id'], 'title': doc.get('title', f"ID: {doc['_id']}")})
    return channels

# ==========================================
# ⚙️ AUTO-FORWARDER SETTINGS (MULTI-CHANNEL)
# ==========================================

DEFAULT_SETTINGS = {
    '_id': 'forward_config',
    'is_enabled': True,       # Master Switch ON/OFF
    'forward_tag': False,     # False = Copy (No Tag), True = Forward (With Tag)
    'log_enabled': False,     # Log Channel Switch
    'main_channels': [],      # MULTIPLE Source Channels
    'target_channels': []     # MULTIPLE Target Channels
}

async def get_forward_settings() -> dict:
    doc = await settings_data.find_one({'_id': 'forward_config'})
    if not doc:
        await settings_data.insert_one(DEFAULT_SETTINGS)
        return DEFAULT_SETTINGS.copy()
    
    # Ensure lists exist for older databases
    if 'main_channels' not in doc:
        doc['main_channels'] = []
    if 'target_channels' not in doc:
        doc['target_channels'] = []
    return doc

async def update_forward_setting(key: str, value):
    await settings_data.update_one(
        {'_id': 'forward_config'},
        {'$set': {key: value}},
        upsert=True
    )

# Helpers to manage the Multiple Channels arrays
async def add_ch_to_list(list_type: str, chat_id: int):
    await settings_data.update_one({'_id': 'forward_config'}, {'$addToSet': {list_type: chat_id}}, upsert=True)

async def rem_ch_from_list(list_type: str, chat_id: int):
    await settings_data.update_one({'_id': 'forward_config'}, {'$pull': {list_type: chat_id}}, upsert=True)
    
