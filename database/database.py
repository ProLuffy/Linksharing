import motor.motor_asyncio
import time
from config import DB_URI, DB_NAME

dbclient = motor.motor_asyncio.AsyncIOMotorClient(
    DB_URI,
    serverSelectionTimeoutMS=10000,
    connectTimeoutMS=10000
)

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

async def delete_channel(chat_id: int):
    await channel_data.delete_one({'_id': chat_id})
    # Clean up from all groups
    cfg = await get_forward_settings()
    groups = cfg.get("routing_groups", {})
    changed = False
    for gid, gdata in groups.items():
        if chat_id in gdata.get("mains", []):
            gdata["mains"].remove(chat_id)
            changed = True
        if chat_id in gdata.get("targets", []):
            gdata["targets"].remove(chat_id)
            changed = True
    if changed:
        await update_forward_setting("routing_groups", groups)

async def get_all_channels():
    docs = channel_data.find()
    channels = []
    async for doc in docs:
        channels.append({'id': doc['_id'], 'title': doc.get('title', f"ID: {doc['_id']}")})
    return channels

# ==========================================
# ⚙️ AUTO-FORWARDER SETTINGS (GROUP BASED)
# ==========================================

DEFAULT_SETTINGS = {
    '_id': 'forward_config',
    'is_enabled': True,       
    'forward_tag': False,     
    'log_enabled': False,     
    'routing_groups': {}      # Format: {"group_id": {"name": "Group A", "mains": [], "targets": []}}
}

async def get_forward_settings() -> dict:
    doc = await settings_data.find_one({'_id': 'forward_config'})
    if not doc:
        await settings_data.insert_one(DEFAULT_SETTINGS)
        return DEFAULT_SETTINGS.copy()
    if 'routing_groups' not in doc:
        doc['routing_groups'] = {}
    return doc

async def update_forward_setting(key: str, value):
    await settings_data.update_one(
        {'_id': 'forward_config'},
        {'$set': {key: value}},
        upsert=True
    )

# --- GROUP HELPERS ---
async def create_new_group(name: str):
    cfg = await get_forward_settings()
    groups = cfg.get("routing_groups", {})
    group_id = f"grp_{int(time.time())}"
    groups[group_id] = {"name": name, "mains": [], "targets": []}
    await update_forward_setting("routing_groups", groups)
    return group_id

async def delete_routing_group(group_id: str):
    cfg = await get_forward_settings()
    groups = cfg.get("routing_groups", {})
    if group_id in groups:
        del groups[group_id]
        await update_forward_setting("routing_groups", groups)

async def add_ch_to_group(group_id: str, list_type: str, chat_id: int):
    # list_type = "mains" or "targets"
    cfg = await get_forward_settings()
    groups = cfg.get("routing_groups", {})
    if group_id in groups:
        if chat_id not in groups[group_id][list_type]:
            groups[group_id][list_type].append(chat_id)
            await update_forward_setting("routing_groups", groups)

async def rem_ch_from_group(group_id: str, list_type: str, chat_id: int):
    cfg = await get_forward_settings()
    groups = cfg.get("routing_groups", {})
    if group_id in groups and chat_id in groups[group_id][list_type]:
        groups[group_id][list_type].remove(chat_id)
        await update_forward_setting("routing_groups", groups)
        
# ==========================================
# 🔐 USER SESSION MANAGEMENT (LOGIN/LOGOUT)
# ==========================================

async def get_session(user_id: int):
    user = await user_data.find_one({'_id': user_id})
    return user.get('session_string') if user else None

async def set_session(user_id: int, session_string: str):
    await user_data.update_one({'_id': user_id}, {'$set': {'session_string': session_string}}, upsert=True)

async def delete_session(user_id: int):
    await user_data.update_one({'_id': user_id}, {'$unset': {'session_string': 1}})

async def get_all_sessions():
    """Bot restart hone par saare active userbots wapas on karne ke liye"""
    docs = user_data.find({"session_string": {"$exists": True}})
    sessions = []
    async for doc in docs:
        sessions.append({'id': doc['_id'], 'session': doc['session_string']})
    return sessions
    
