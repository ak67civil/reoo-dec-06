import pymongo
from config import *
from datetime import datetime, timedelta
from datetime import datetime
from pyrogram import Client, filters 

client = pymongo.MongoClient(MONGO_URI)
db = client["telegram_bot"]
admins_col = db["admins"]
users_col = db["users"]

async def save_user(user_id):
    if not users_col.find_one({"user_id": user_id}):
        users_col.insert_one({"user_id": user_id, "joined_at": datetime.utcnow()})

# 🔥 Function to add an admin
def add_admin(user_id, days):
    expiry_date = datetime.utcnow() + timedelta(days=days)
    admins_col.insert_one({"user_id": user_id, "expiry": expiry_date})
    return f"✅ Admin Added!\n👤 User ID: `{user_id}`\n🗓 Valid for: `{days} days`"

# 🏆 Function to get all active admins
def get_admins():
    current_time = datetime.utcnow()
    admins_data = admins_col.find({"expiry": {"$gte": current_time}}, {"user_id": 1, "expiry": 1, "_id": 0})

    admins_list = []
    admin_ids = []

    for admin in admins_data:
        user_id = admin["user_id"]
        expiry = admin["expiry"]

        remaining_time = expiry - current_time
        days = remaining_time.days
        hours, remainder = divmod(remaining_time.seconds, 3600)
        minutes, _ = divmod(remainder, 60)

        admins_list.append(f"👤 **User ID:** `{user_id}`\n⏳ **Expires in:** `{days}d {hours}h {minutes}m`\n")
        admin_ids.append(user_id)

    return admin_ids  # Returns only valid admin IDs
