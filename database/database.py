# +++ Made By Obito [@i_killed_my_clan] +++
import motor.motor_asyncio
from config import DB_URI, DB_NAME

dbclient = motor.motor_asyncio.AsyncIOMotorClient(DB_URI)
database = dbclient[DB_NAME]

user_data = database['users']
admin_data = database['admins']
banned_data = database['banned_users']

# ==========================================
# 👥 USER MANAGEMENT
# ==========================================

async def present_user(user_id: int):
    found = await user_data.find_one({'_id': user_id})
    return bool(found)

async def add_user(user_id: int):
    if not await present_user(user_id):
        await user_data.insert_one({'_id': user_id})

async def full_userbase():
    user_docs = user_data.find()
    user_ids = []
    async for doc in user_docs:
        user_ids.append(doc['_id'])
    return user_ids

async def del_user(user_id: int):
    await user_data.delete_one({'_id': user_id})

# ==========================================
# 🛡️ ADMIN MANAGEMENT (UP TO 15)
# ==========================================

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
    admin_docs = admin_data.find()
    admin_ids = []
    async for doc in admin_docs:
        admin_ids.append(doc['_id'])
    return admin_ids

# ==========================================
# 🚫 BAN USER MANAGEMENT
# ==========================================

async def ban_user_db(user_id: int):
    found = await banned_data.find_one({'_id': user_id})
    if not found:
        await banned_data.insert_one({'_id': user_id})

async def unban_user_db(user_id: int):
    await banned_data.delete_one({'_id': user_id})

async def is_banned_db(user_id: int):
    found = await banned_data.find_one({'_id': user_id})
    return bool(found)

async def get_banned_users():
    docs = banned_data.find()
    ids = []
    async for doc in docs:
        ids.append(doc['_id'])
    return ids
    
