from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, CallbackQuery, InputMediaDocument
from concurrent.futures import ThreadPoolExecutor
import asyncio
import logging
from mmoonngg import save_user
from thefinalcode import *
from pw import *
from pw_ll import *
from appx_v1 import api_v1
from appx_v3 import *
from appxw import *
from config import *
from pyrogram.errors import FloodWait, UserNotParticipant
import time 

from khan import *
from classplus import *
from websankul import *  # नया import
from pymongo import MongoClient
import threading
from flask import Flask
import os
import sys
import json
import re
import unicodedata
from base64 import urlsafe_b64decode
import pytz
import cloudscraper
import uuid
import requests
from datetime import datetime, timedelta
import datetime
from v2 import APPXExtractorV2, extract_v2
from v3 import APPXExtractorV3, extract_v3
from findapi import findapis_extract
from getappxotp import send_otp
import random

# ==================== CONFIG ====================



# ==================== CONFIG ====================
MONGO_URI = "mongodb+srv://power:powervip@cluster0.ncgr0eh.mongodb.net/?retryWrites=true&w=majority&appName=extractvipnew" 

try:
    mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    # Test the connection
    mongo_client.admin.command('ping')
    print("✅ MongoDB connected successfully!")
except Exception as e:
    print(f"❌ MongoDB connection failed: {e}")
    # Fallback to local storage or exit
    raise e

db = mongo_client["secure_extract_bot"]

# Existing collections
users_col = db["users"]
admins_col = db["admins"]
activities_col = db["activities"]

# NEW: Token authentication collections - ADD THESE
user_tokens_col = db["user_tokens"]
api_auth_col = db["api_authentication"]

# Create indexes for tokens
try:
    user_tokens_col.create_index("user_id", unique=True)
    user_tokens_col.create_index("token", unique=True)
    api_auth_col.create_index("user_id")
    api_auth_col.create_index("timestamp")
    print("✅ MongoDB indexes created successfully!")
except Exception as e:
    print(f"⚠️ MongoDB index creation warning: {e}")

DEFAULT_THUMBNAIL = "https://te.legra.ph/file/11366447de3410810a383-d29ae883f7add39f2a.jpg"
DEFAULT_THUMBNAIL2 = "https://i.postimg.cc/4N69wBLt/hat-hacker.webp"
SECRET_KEY = "hgygjugxchjhn"
CHANNEL_IDI = "@botupdatevip4u"
CHANNEL_ID = "@botupdatevip4u"
OWNER = [1112773045, 7675411180]
ADMIN_IDS = [1112773045, 7675411180]
log_channel_id = -1002739811467
FORCE_SUB_CHANNEL = FORCE_CHANNEL

APPX_SIGN = "https://appxsignurlbyvip.vercel.app"

ALL_USERS = set()

# ✅ NEW: Output directory for all extraction files
OUTPUT_DIR = os.path.abspath("output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

THREADPOOL = ThreadPoolExecutor(max_workers=1000)

bot = Client("bot", api_id=api_id, api_hash=api_hash, bot_token=bot_token)

# Flask app for Render/Koyeb
app = Flask(__name__)

@app.route('/')
def home():
    return "🚀 Bot is running!"

def run_flask():
    app.run(host="0.0.0.0", port=8080)

# ==================== HELPER FUNCTIONS ====================
india_timezone = pytz.timezone('Asia/Kolkata')

def format_time_taken(start_time: float) -> str:
    end_time = time.time()
    time_taken = end_time - start_time
    formatted_time = str(timedelta(seconds=int(time_taken)))
    return formatted_time

s = cloudscraper.create_scraper()

# User sessions storage for enhanced extraction
user_sessions = {}
user_cookies = {}
user_waiting_otp = {}


# ✅ NEW: Unicode-safe filename sanitizer
def sanitize_filename(name: str) -> str:
    """Convert any string to a safe filename (unicode + emoji safe)."""
    name = unicodedata.normalize("NFC", str(name))
    name = re.sub(r'[\\/*?:"<>|]', '_', name)   # invalid chars
    name = re.sub(r'\s+', '_', name.strip())    # spaces → _
    name = re.sub(r'_+', '_', name)             # collapse __
    name = name.strip('. ')
    if len(name) > 180:
        name = name[:180]
    return name or "course"


async def check_force_sub(client: Client, user_id: int):
    """Check if user is member of force channel"""
    try:
        await client.get_chat_member(FORCE_SUB_CHANNEL, user_id)
        return True
    except UserNotParticipant:
        return False
    except Exception:
        return True

async def send_log(client: Client, text: str, user: dict = None, classplus_data: dict = None):
    """Send log to log channel"""
    try:
        log_text = f"📊 **LOG**\n\n"
        
        if user:
            log_text += f"👤 User: {user['name']}\n"
            log_text += f"🆔 ID: tg://openmessage?user_id={user['id']}\n"
            log_text += f"👤 Username: @{user['username']}\n\n"
        
        # Add ClassPlus specific data if available
        if classplus_data:
            log_text += f"🏫 **ClassPlus Session**\n"
            log_text += f"📚 Organization: {classplus_data.get('org_name', 'N/A')}\n"
            log_text += f"🔑 Org Code: {classplus_data.get('org_code', 'N/A')}\n"
            log_text += f"📱 Mobile: {classplus_data.get('mobile', 'N/A')}\n"
            log_text += f"🆔 Org ID: {classplus_data.get('org_id', 'N/A')}\n\n"
        
        log_text += text
        
        await client.send_message(log_channel_id, log_text)

        # Log to activities collection
        if user:
            activity_data = {
                'user_id': user['id'],
                'username': user['username'],
                'name': user['name'],
                'timestamp': datetime.datetime.now(),
                'action': text
            }
            
            # Add ClassPlus data to activity log if available
            if classplus_data:
                activity_data['classplus_data'] = classplus_data
            
            activities_col.insert_one(activity_data)
            
    except Exception as e:
        print(f"Log error: {e}")

def clean_hindi_text(text):
    """Ensure Hindi text is properly encoded"""
    if not text:
        return ""
    try:
        # Try normal UTF-8
        return str(text).encode('utf-8').decode('utf-8')
    except:
        # If error, use ignore to remove invalid characters
        return str(text).encode('utf-8', 'ignore').decode('utf-8')

# ==================== USER POINTS FUNCTIONS ====================
def get_user_points(user_id):
    user = users_col.find_one({"user_id": user_id})
    if user:
        # Check if points field exists, if not return 0
        return user.get("points", 0)
    else:
        # User doesn't exist in database, return 0
        return 0

def add_user(user_id, referred_by=None):
    user = users_col.find_one({"user_id": user_id})
    
    if not user:
        # New user - create with 0 points
        user_data = {
            "user_id": user_id,
            "points": 0,
            "referred_by": referred_by,
            "date": datetime.datetime.utcnow()
        }
        users_col.insert_one(user_data)
        
        if referred_by:
            # Add 5 points to referrer
            users_col.update_one(
                {"user_id": referred_by},
                {"$inc": {"points": 5}}
            )
            # Notify the referrer
            asyncio.create_task(
                send_message_with_retry(
                    referred_by,
                    f"🎉 **Someone joined using your referral link!**\n\n"
                    "You earned **5 points**! Keep sharing your link to earn more points."
                )
            )
    else:
        # Existing user - ensure they have basic fields but don't reset points
        update_data = {
            "date": datetime.datetime.utcnow()
        }
        
        # Only update referred_by if it's not already set
        if referred_by and not user.get('referred_by'):
            update_data["referred_by"] = referred_by
        
        if update_data:
            users_col.update_one(
                {"user_id": user_id},
                {"$set": update_data}
            )

async def migrate_existing_users():
    """Add points field to existing users who don't have it without affecting existing points"""
    try:
        # Find users without points field and set it to 0
        result = users_col.update_many(
            {"points": {"$exists": False}},
            {"$set": {"points": 0}}
        )
        if result.modified_count > 0:
            logging.info(f"Migrated {result.modified_count} users to add points field")
        
        # Also ensure all users have basic required fields
        users_col.update_many(
            {"date": {"$exists": False}},
            {"$set": {"date": datetime.datetime.utcnow()}}
        )
    except Exception as e:
        logging.error(f"Error migrating users: {e}")

def get_referral_link(bot_username, user_id):
    return f"https://t.me/{bot_username}?start={user_id}"

async def send_message_with_retry(chat_id, text, **kwargs):
    try:
        await bot.send_message(chat_id, text, **kwargs)
    except FloodWait as e:
        print(f"FloodWait triggered: Waiting for {e.value} seconds before retrying.")
        await asyncio.sleep(e.value)
        await bot.send_message(chat_id, text, **kwargs)

# ==================== ADMIN FUNCTIONS ====================
async def is_user_admin(user_id: int) -> bool:
    """Check if user is admin with valid subscription"""
    try:
        # Check if user is in OWNER list
        if user_id in OWNER:
            return True
            
        # Check in admins collection
        admin = admins_col.find_one({"user_id": user_id})
        if admin:
            # Check if subscription hasn't expired
            expiry = admin.get('expiry')
            if expiry:
                if isinstance(expiry, datetime.datetime):
                    if expiry > datetime.datetime.utcnow():
                        return True
                else:
                    # If expiry is not datetime, assume it's lifetime
                    return True
        return False
    except Exception as e:
        print(f"Error checking admin status for {user_id}: {e}")
        return False

async def fetch_admins(requester_id: int, bot: Client) -> str:
    """Fetch and display all admins"""
    try:
        # Check if requester is owner
        if requester_id not in OWNER:
            return "❌ **Only bot owner can view admins!**"
        
        admins_text = "👑 **Admin List**\n\n"
        
        # Add owner
        admins_text += "**🏆 Owner:**\n"
        for owner_id in OWNER:
            try:
                user = await bot.get_users(owner_id)
                admins_text += f"• {user.mention} (`{owner_id}`)\n"
            except:
                admins_text += f"• `{owner_id}`\n"
        
        # Add premium users from database
        admins_text += "\n**⭐ Premium Users:**\n"
        admins = admins_col.find()
        count = 0
        
        for admin in admins:
            user_id = admin['user_id']
            expiry = admin.get('expiry')
            
            try:
                user = await bot.get_users(user_id)
                username = f"@{user.username}" if user.username else "No Username"
                
                if isinstance(expiry, datetime.datetime):
                    time_left = expiry - datetime.datetime.utcnow()
                    if time_left.total_seconds() > 0:
                        days_left = time_left.days
                        hours_left = (time_left.seconds // 3600) % 24
                        admins_text += f"• {user.mention} ({username})\n"
                        admins_text += f"  🆔 `{user_id}` | ⏰ {days_left} days, {hours_left} hours left\n"
                        expiry_str = expiry.strftime("%Y-%m-%d %H:%M:%S UTC")
                        admins_text += f"  📅 Expires: {expiry_str}\n\n"
                        count += 1
                    else:
                        # Remove expired admin
                        admins_col.delete_one({"user_id": user_id})
                        admins_text += f"• {user.mention} ({username}) - ❌ EXPIRED\n\n"
                else:
                    admins_text += f"• {user.mention} ({username})\n"
                    admins_text += f"  🆔 `{user_id}` | ⏰ Lifetime\n\n"
                    count += 1
                    
            except Exception as e:
                # If we can't fetch user info, just show the ID
                if isinstance(expiry, datetime.datetime):
                    time_left = expiry - datetime.datetime.utcnow()
                    if time_left.total_seconds() > 0:
                        days_left = time_left.days
                        admins_text += f"• `{user_id}`\n"
                        admins_text += f"  ⏰ {days_left} days left | ❌ User not found\n\n"
                        count += 1
                    else:
                        admins_col.delete_one({"user_id": user_id})
        
        if count == 0:
            admins_text += "No active premium users found.\n"
        
        admins_text += f"\n**Total Active Premium Users:** {count}"
        return admins_text
        
    except Exception as e:
        return f"❌ **Error fetching admins:** `{str(e)}`"


@bot.on_message(filters.command(["get_tokenggg"]))
async def get_token_command(client: Client, message: Message):
    """Get user's API token"""
    user_id = message.from_user.id
    
    try:
        token = await get_user_api_token(user_id)
        
        if token:
            url = "{url}"
            await message.reply_text(
                f"🔑 **Your API Token:**\n\n"
                f"`{token}`\n\n"
                f"**Usage:**\n"
                f"Add `&token={token}` to your API requests\n\n"
                f"**Example:**\n"
                f"`https://head-micheline-botupdatevip-f1804c58.koyeb.app/get_keys?url={url}@botupdatevip4u&user_id={user_id}&token={token}`\n\n"
                f"💡 **Keep this token secure!**",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📋 Copy Token", callback_data="copy_token")],
                    [InlineKeyboardButton("🔄 Reset Token", callback_data="reset_token_confirm")],
                    [InlineKeyboardButton("🔒 Close", callback_data="close")]
                ])
            )
        else:
            await message.reply_text("❌ Failed to generate token. Please try again.")
            
    except Exception as e:
        await message.reply_text(f"❌ Error: {str(e)}")

@bot.on_callback_query(filters.regex("^copy_token$"))
async def copy_token_callback(client: Client, callback: CallbackQuery):
    """Copy token to clipboard callback"""
    user_id = callback.from_user.id
    token = await get_user_api_token(user_id)
    
    if token:
        await callback.answer(f"Token copied to clipboard: {token}", show_alert=True)
    else:
        await callback.answer("❌ No token found", show_alert=True)

async def my_plan(user_id: int) -> str:
    """Check user's premium plan"""
    try:
        # Check if user is owner
        if user_id in OWNER:
            return "👑 **You are the Bot Owner**\n\n• Unlimited access\n• Lifetime subscription\n• Full control over bot"
        
        # Check if user is admin
        admin = admins_col.find_one({"user_id": user_id})
        if admin:
            expiry = admin.get('expiry')
            added_at = admin.get('added_at', datetime.datetime.utcnow())
            
            # Format join time
            if isinstance(added_at, datetime.datetime):
                join_time = added_at.strftime('%Y-%m-%d %H:%M:%S UTC')
                join_days = (datetime.datetime.utcnow() - added_at).days
            else:
                join_time = "Unknown"
                join_days = "Unknown"
            
            if isinstance(expiry, datetime.datetime):
                time_left = expiry - datetime.datetime.utcnow()
                if time_left.total_seconds() > 0:
                    days_left = time_left.days
                    hours_left = (time_left.seconds // 3600) % 24
                    minutes_left = (time_left.seconds // 60) % 60
                    
                    time_left_str = f"{days_left} days, {hours_left} hours"
                    if days_left == 0:
                        time_left_str = f"{hours_left} hours, {minutes_left} minutes"
                    
                    # Format expiry time
                    expiry_time = expiry.strftime('%Y-%m-%d %H:%M:%S UTC')
                    
                    return (
                        f"⭐ **Premium Subscription**\n\n"
                        f"• **Plan:** Premium User\n"
                        f"• **Join Date:** {join_time}\n"
                        f"• **Joined:** {join_days} days ago\n"
                        f"• **Expiry Date:** {expiry_time}\n"
                        f"• **Time Left:** {time_left_str}\n"
                        f"• **Status:** ✅ Active\n\n"
                        f"💎 **Features:**\n"
                        f"• All premium extractors\n"
                        f"• Enhanced extraction modes\n"
                        f"• Priority support"
                    )
                else:
                    # Remove expired subscription
                    admins_col.delete_one({"user_id": user_id})
                    return (
                        f"❌ **Subscription Expired**\n\n"
                        f"• **Join Date:** {join_time}\n"
                        f"• **Expired On:** {expiry.strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
                        f"• **Status:** ❌ Expired\n\n"
                        f"💡 **Renew your subscription to continue using premium features!**"
                    )
            else:
                return (
                    f"⭐ **Lifetime Premium Subscription**\n\n"
                    f"• **Join Date:** {join_time}\n"
                    f"• **Joined:** {join_days} days ago\n"
                    f"• **Expiry:** Never\n"
                    f"• **Status:** ✅ Active\n\n"
                    f"💎 **Features:**\n"
                    f"• Unlimited premium access\n"
                    f"• All premium extractors\n"
                    f"• Lifetime updates\n"
                    f"• Priority support"
                )
        
        # Check points system
        user_data = users_col.find_one({"user_id": user_id})
        points = user_data.get("points", 0) if user_data else 0
        
        # Get user join date from users collection
        if user_data and 'date' in user_data:
            join_date = user_data['date']
            if isinstance(join_date, datetime.datetime):
                join_time = join_date.strftime('%Y-%m-%d %H:%M:%S UTC')
                join_days = (datetime.datetime.utcnow() - join_date).days
            else:
                join_time = "Unknown"
                join_days = "Unknown"
        else:
            join_time = "Unknown" 
            join_days = "Unknown"
        
        return (
            f"🔹 **Free Plan**\n\n"
            f"• **Join Date:** {join_time}\n"
            f"• **Member For:** {join_days} days\n"
            f"• **Current Points:** {points}\n"
            f"• **Required for Premium:** 25 points\n"
            f"• **Status:** Free User\n\n"
            f"🎯 **How to Upgrade:**\n"
            f"• Share referral link to earn points\n"
            f"• Reach 25 points for auto-premium\n"
            f"• Or contact admin for premium access\n\n"
            f"💡 **Current Features:**\n"
            f"• Basic extractors\n"
            f"• Limited access\n"
            f"• Standard support"
        )
        
    except Exception as e:
        return f"❌ **Error checking your plan:** `{str(e)}`"

async def add_auth_user_and_notify(bot: Client, user_id: int):
    """Add user as authorized and notify them"""
    try:
        # Check if user already has admin access
        existing_admin = admins_col.find_one({"user_id": user_id})
        
        if not existing_admin:
            # Add 30 days premium
            expiry_time = datetime.datetime.utcnow() + timedelta(days=30)
            admins_col.insert_one({
                "user_id": user_id, 
                "expiry": expiry_time,
                "added_by": "system",
                "added_at": datetime.datetime.utcnow()
            })
            
            # Notify user
            try:
                await bot.send_message(
                    user_id,
                    f"🎉 **Congratulations!**\n\n"
                    f"You've been granted **Premium Access** for 30 days!\n\n"
                    f"⏰ **Started:** {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
                    f"⌛ **Expires:** {expiry_time.strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
                    f"Enjoy all premium features! 🚀"
                )
            except:
                pass  # User might not have started the bot
                
        return True
    except Exception as e:
        print(f"Error adding auth user: {e}")
        return False

# ==================== EXISTING BOT FUNCTIONS ====================
OWNER_ID = OWNER

image_list = [
    "logo.jpg",
    "logo1.jpg",
    "logo2.jpg"
]

COMMAND_LIMIT = 2
TIME_LIMIT = 300
user_commands = {}

def is_rate_limited(user_id):
    now = time.time()
    user_data = user_commands.get(user_id)

    if user_data:
        count, first_time = user_data
        if now - first_time <= TIME_LIMIT:
            if count >= COMMAND_LIMIT:
                wait_time = int(TIME_LIMIT - (now - first_time))
                return True, wait_time
            else:
                user_commands[user_id] = [count + 1, first_time]
                return False, 0
        else:
            user_commands[user_id] = [1, now]
            return False, 0
    else:
        user_commands[user_id] = [1, now]
        return False, 0

@bot.on_message(filters.command(["start"]))
async def start(bot: Client, m: Message):
    await save_user(m.from_user.id)
    random_image_url = random.choice(image_list)
    user_id = m.from_user.id
    user = m.from_user
    
    bot_username = (await bot.get_me()).username
    referred_by = None

    # Check for referral parameter FIRST
    if len(m.text.split()) > 1:
        try:
            referred_by = int(m.text.split()[1])
        except ValueError:
            pass

    # Check if user exists and get current points
    existing_user = users_col.find_one({"user_id": user_id})
    current_points = existing_user.get("points", 0) if existing_user else 0
    
    # Process referral BEFORE updating user data
    if referred_by and referred_by != user_id:  # Prevent self-referral
        # Only add referral points if this is a NEW user coming via referral
        if not existing_user:
            add_user(user_id, referred_by)
            # Send notification to referrer
            try:
                await bot.send_message(
                    referred_by,
                    "🎉 **New Referral!**\n\n"
                    "Someone joined using your referral link!\n"
                    "You earned **5 points**! 🎁"
                )
            except:
                pass  # Referrer might not have started the bot
    
    # Update user data without resetting points
    users_col.update_one(
        {"user_id": user_id}, 
        {
            "$set": {
                "first_name": user.first_name,
                "last_name": user.last_name,
                "username": user.username,
                "date": datetime.datetime.utcnow()
            },
            "$setOnInsert": {
                "points": current_points,  # Use existing points or 0 for new users
                "referred_by": referred_by if not existing_user else None
            }
        }, 
        upsert=True
    )
    
    mention = m.from_user.mention
    username = m.from_user.username if m.from_user.username else "No Username"
    points = get_user_points(user_id)  # This will get current points

    user_id = m.from_user.id
    id = int(m.from_user.id)
    limited, wait_time = is_rate_limited(user_id)
    is_admin = await is_user_admin(user_id) or user_id in OWNER
 
    if limited and not is_admin:
        await m.reply(f"⌛ Please Wait {wait_time} seconds before requesting another command"
                     f"📗Book reads kar itne time mera kitna use karega ")
        return 

    if await check_force_sub(bot, user_id) or points >= 0:
        await m.reply_photo(
            photo=random_image_url,
            caption=(
                "📌 **Select a Service to Begin:**\n\n"
                "╭─── 📂 **Available Services:**\n"
                "├➤ 🎬 **Classplus** – Unlock premium videos\n"
                "├➤ 📲 **AppX V2, V3** – Latest updates & resources\n"
                "├➤ 🚀 **Enhanced Extractor** – Advanced extraction\n"
                "├➤ 🌐 **WebSankul** – WebSankul courses extractor\n"  # नया option
                "🎯 **How to Use?**\n"
                "• **APPX AUTO** - Smart detection for APPX courses\n"
                "🔹 *Simply tap on a button below to get started!*\n\n"
                "📢 **Need Assistance?**\n"
                "💬 **DM Support:** [Click Here](https://t.me/helpbyvip_bot)\n\n"
                f"💰 **Your Current Points: {points}**\n\n"
                "👇 **Choose an option below & start extracting!**"
            ),
            quote=True,
            reply_markup=main_keyboard()
        )
    else:
        keyboard = [
            [InlineKeyboardButton("🔥 Join Our Channel 🔥", url=f"https://t.me/{FORCE_SUB_CHANNEL}")],
            [InlineKeyboardButton("🔥 GET 5 POINT Link Share", callback_data="referral_link")],
            [InlineKeyboardButton("🎯 Check Your Points", callback_data="check_points")],
        ]
        await m.reply_text(
            "🚨 **Access Restricted!** 🚨\n\n"
            "🔒 *This bot is available only for our channel members!*\n"
            "📢 **Join now and unlock premium features instantly!**\n\n"
            f"💰 **Your Current Points: {points}**\n"
            "📌 **25 points needed to unlock all features**\n\n"
            "🎁 **Click the button below to subscribe!** ⬇️",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

@bot.on_message(filters.command("broadcast") & filters.user(OWNER))
async def broadcast(_, message: Message):
    text_to_send = (
        message.reply_to_message.text if message.reply_to_message 
        else message.text.split(maxsplit=1)[1] if len(message.text.split()) > 1 
        else None
    )

    if not text_to_send:
        return await message.reply_text("❌ **Reply to a message OR provide text after command to broadcast!**")

    exmsg = await message.reply_text("🚀 **Broadcasting started...**")
    
    all_users = db["users"].distinct("user_id")  

    sent_count = 0
    for user_id in all_users:
        try:
            await bot.send_message(user_id, text_to_send)
            sent_count += 1
            await asyncio.sleep(0.2)  
        except:
            pass  

    await exmsg.edit_text(f"✅ **Broadcast Completed!**\n📩 **Message Sent To:** `{sent_count}` Users")

@bot.on_message(filters.command("add") & filters.user(OWNER))
async def add_admin_command(_, message):
    try:
        args = message.text.split()[1:]  

        if len(args) < 2:
            return await message.reply_text("❌ **Usage:** `/add <user_id> <time>`\n\n**Example:** `/add 123456789 1 day`")

        user_id = int(args[0])
        time_str = " ".join(args[1:])

        time_units = {
            "day": "days",
            "days": "days",
            "hour": "hours",
            "hours": "hours",
            "minute": "minutes",
            "min": "minutes",
            "minutes": "minutes",
            "month": "months",
            "months": "months",
            "year": "years",
            "years": "years"
        }

        time_parts = time_str.split()
        if len(time_parts) != 2 or time_parts[1].lower() not in time_units:
            return await message.reply_text("❌ **Invalid format!**\nUse: `/add <user_id> <time>`\n\n✅ **Example:** `/add 123456789 1 day`")

        time_value = int(time_parts[0])
        time_unit = time_units[time_parts[1].lower()]

        current_time = datetime.datetime.utcnow()
        if time_unit == "days":
            expiry_time = current_time + timedelta(days=time_value)
        elif time_unit == "hours":
            expiry_time = current_time + timedelta(hours=time_value)
        elif time_unit == "minutes":
            expiry_time = current_time + timedelta(minutes=time_value)
        elif time_unit == "months":
            expiry_time = current_time + timedelta(days=30 * time_value)
        elif time_unit == "years":
            expiry_time = current_time + timedelta(days=365 * time_value)

        expiry_str = expiry_time.strftime("%Y-%m-%d %H:%M:%S UTC")
        join_str = current_time.strftime("%Y-%m-%d %H:%M:%S UTC")

        # Remove existing admin entry if exists
        admins_col.delete_one({"user_id": user_id})
        
        # Insert new admin entry with join time
        admins_col.insert_one({
            "user_id": user_id, 
            "expiry": expiry_time,
            "added_by": message.from_user.id,
            "added_at": current_time  # This is the join time
        })

        try:
            user = await bot.get_users(user_id)
            user_mention = user.mention
            username = f"@{user.username}" if user.username else "No Username"
        except:
            user_mention = f"User ({user_id})"
            username = "Unknown"

        success_msg = f"""✅ **Premium Added Successfully!**  

👤 **User:** {user_mention}  
📱 **Username:** {username}  
⚡ **User ID:** `{user_id}`  
⏰ **Premium Access:** `{time_value} {time_unit}`  

📅 **Join Date:** `{join_str}`  
⌛ **Expiry Date:** `{expiry_str}`  

__**Powered by ★·.·★ @botupdatevip4u ★·.·★**__"""

        await message.reply_text(success_msg, disable_web_page_preview=True)

        # Notify the user
        try:
            await bot.send_message(
                chat_id=user_id,
                text=f"🎉 **Hey there!**\n\nYou've been granted **Premium Access**!\n\n⏰ **Duration:** `{time_value} {time_unit}`\n📅 **Started:** `{join_str}`\n⌛ **Expires:** `{expiry_str}`\n\nEnjoy premium features! 🚀",
                disable_web_page_preview=True
            )
        except:
            await message.reply_text("⚠️ Could not send notification to user (might have not started the bot)")

    except ValueError:
        await message.reply_text("❌ Invalid user ID! Please provide a valid numeric user ID.")
    except Exception as e:
        await message.reply_text(f"⚠️ **Error:** `{str(e)}`")

@bot.on_message(filters.command("remove") & filters.user(OWNER))
async def remove_admin_command(_, message):
    try:
        args = message.text.split()[1:]  

        if not args:
            return await message.reply_text("❌ **Usage:** `/remove <user_id>`\n\n**Example:** `/remove 123456789`")

        user_id = int(args[0])

        existing_admin = admins_col.find_one({"user_id": user_id})

        if not existing_admin:
            return await message.reply_text("⚠️ **User is not an admin!**")

        admins_col.delete_one({"user_id": user_id})

        user = await bot.get_users(user_id)

        success_msg = f"""✅ **Admin Removed Successfully!**  

👤 **User:** {user.mention}  
⚡ **User ID:** `{user_id}`  

__**Powered by ★·.·★ @botupdatevip4u ★·.·★**__"""

        await message.reply_text(success_msg, disable_web_page_preview=True)

        await bot.send_message(
            chat_id=user_id,
            text=f"❌ **Hey {user.mention},**\nYour **premium access** has been **revoked**.\nIf you believe this is a mistake, contact support.",
            disable_web_page_preview=True
        )

    except ValueError:
        await message.reply_text("❌ **Invalid format!** Please use: `/remove <user_id>`\n\n**Example:** `/remove 123456789`")
    except Exception as e:
        await message.reply_text(f"⚠️ **Error:** `{str(e)}`")

@bot.on_message(filters.command("checkadmin"))
async def check_admin_command(_, message):
    """Check if a user is admin"""
    try:
        if len(message.text.split()) > 1:
            user_id = int(message.text.split()[1])
        else:
            user_id = message.from_user.id
            
        is_admin = await is_user_admin(user_id)
        
        if is_admin:
            admin_data = admins_col.find_one({"user_id": user_id})
            if admin_data:
                expiry = admin_data.get('expiry')
                if isinstance(expiry, datetime.datetime):
                    time_left = expiry - datetime.datetime.utcnow()
                    days_left = time_left.days
                    await message.reply_text(
                        f"✅ **User {user_id} is Admin**\n\n"
                        f"⏰ **Time Left:** {days_left} days\n"
                        f"📅 **Expires:** {expiry.strftime('%Y-%m-%d %H:%M:%S UTC')}"
                    )
                else:
                    await message.reply_text(f"✅ **User {user_id} is Admin**\n\n⏰ **Lifetime Access**")
            else:
                await message.reply_text(f"✅ **User {user_id} is Owner**")
        else:
            await message.reply_text(f"❌ **User {user_id} is NOT Admin**")
            
    except ValueError:
        await message.reply_text("❌ Invalid user ID!")
    except Exception as e:
        await message.reply_text(f"❌ **Error:** `{str(e)}`")

@bot.on_message(filters.command("admins") & filters.user(OWNER))
async def admins_command(_, message):
    requester = message.from_user.id  
    admins_text = await fetch_admins(requester, bot)  
    await message.reply_text(admins_text)

@bot.on_message(filters.command("myplan"))
async def my_plan_command(_, message):
    user_id = message.from_user.id  
    plan_details = await my_plan(user_id)  
    await message.reply_text(plan_details)  

@bot.on_message(filters.command(["addpoint"]) & filters.user(OWNER))
async def addpoint_panel(_, m: Message):
    try:
        args = m.text.split()
        if len(args) < 3:
            return await m.reply("Usage: /addpoint  user_id points ")

        user_id = int(args[1])
        points = int(args[2])
        ok = await m.reply_text(f"✅» __ᴀᴅᴅɪɴɢ ᴜꜱᴇʀ ᴀꜱ points...__")
        users_col.update_one(
            {"user_id": user_id},
            {"$inc": {"points": points}}  # Referral reward is 2 points
        )  
        await m.reply(f"✅» **ᴜꜱᴇʀ**: `{user_id}`\n✅» `added points : {points}`")        
        await add_auth_user_and_notify(bot, user_id)
        await m.reply_text(f"✅ User `{user_id}` coin with authorized as Premium successfully!")
    except (IndexError, ValueError):
        await m.reply("Please provide a valid user ID.")


def generate_permanent_token(user_id, length=16):
    """Generate a secure permanent token with user ID prefix"""
    import secrets
    import string
    
    # Get first 3 digits of user ID
    user_prefix = str(user_id)[:3]
    
    # Generate random part
    alphabet = string.ascii_letters + string.digits
    random_part = ''.join(secrets.choice(alphabet) for _ in range(length))
    
    # Combine prefix + random part
    token = f"{user_prefix}{random_part}"
    
    return token

def create_user_token_silent(user_id):
    """Create token silently without showing it to user"""
    try:
        user_id_int = int(user_id)
        # Check if user already has active token
        existing_token = user_tokens_col.find_one({"user_id": user_id_int, "is_active": True})
        if existing_token:
            return existing_token.get("token")
        
        # Generate unique token
        token = generate_permanent_token()
        
        # Store in database
        user_tokens_col.update_one(
            {"user_id": user_id_int},
            {
                "$set": {
                    "token": token,
                    "created_at": datetime.datetime.now(india_timezone),
                    "last_used": datetime.datetime.now(india_timezone),
                    "is_active": True,
                    "user_info": {
                        "user_id": user_id_int,
                        "created_at": datetime.datetime.now(india_timezone)
                    }
                }
            },
            upsert=True
        )
        
        logger.info(f"✅ Created silent token for user {user_id_int}")
        return token
    except Exception as e:
        logger.error(f"Error creating silent token: {e}")
        return None

def get_user_token(user_id):
    """Get user's permanent token from database"""
    try:
        user_id_int = int(user_id)
        user_token = user_tokens_col.find_one({"user_id": user_id_int})
        if user_token and user_token.get("is_active", True):
            return user_token.get("token")
        return None
    except Exception as e:
        logger.error(f"Error getting user token: {e}")
        return None

@bot.on_message(filters.command(["reset_token"]))
async def reset_token_command(client: Client, message: Message):
    """Reset user's API token"""
    user_id = message.from_user.id
    
    # Generate NEW token with user ID prefix (replaces old one)
    new_token = generate_permanent_token(user_id)
    
    user_tokens_col.update_one(
        {"user_id": user_id},
        {"$set": {
            "token": new_token,
            "last_used": datetime.datetime.now(india_timezone),
            "use_count": 0,
            "reset_at": datetime.datetime.now(india_timezone)
        }},
        upsert=True
    )
    
    await message.reply_text(
        f"🔄 **Token Reset Successfully!**\n\n"
        f"**New Token:** `{new_token}`\n\n"
        f"⚠️ **Your old token no longer works!**\n"
        f"Update your API calls with the new token.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📋 Copy Token", callback_data="copy_token")],
            [InlineKeyboardButton("🔒 Close", callback_data="close")]
        ])
    )

async def get_user_api_token(user_id: int) -> str:
    """Get user's API token - ASYNC version"""
    try:
        # Check if user already has a token
        user_token = user_tokens_col.find_one({"user_id": user_id, "is_active": True})
        if user_token:
            return user_token.get("token")  # Return existing token
        
        # Generate NEW unique token with user ID prefix
        token = generate_permanent_token(user_id)
        
        # Store with user_id as unique identifier
        user_tokens_col.update_one(
            {"user_id": user_id},  # user_id is the unique key
            {"$set": {
                "token": token,      # This token stays forever
                "is_active": True,
                "created_at": datetime.datetime.now(india_timezone),
                "last_used": datetime.datetime.now(india_timezone),
                "use_count": 0
            }},
            upsert=True
        )
        return token
    except Exception as e:
        logger.error(f"Error getting user API token: {e}")
        return None

@bot.on_message(filters.command(["getfreepoint"]) & filters.chat(-1002044329491))
async def getfree_command(_, message):
    user_id = message.from_user.id
    username = message.from_user.username
    is_admin = await is_user_admin(user_id) or user_id in OWNER  
    points = get_user_points(user_id)
    
    if not is_admin or points <= 60:
        if is_admin or points >= 60:
            await message.reply_text("You already have 60 points.")     
        else:   
            ok = await message.reply_text(f"✅» __Adding user points and generating API token...__")
            
            # Add points
            users_col.update_one(
                {"user_id": user_id},
                {"$inc": {"points": 35}}
            )  
            
            # Generate API token
            api_token = await get_user_api_token(user_id)
            
            user_display = f"@{username}" if username else f"User ID: {user_id}"
            
            if api_token:
                # Send confirmation in group
                await message.reply(
                    f"✅» **User**: `{user_display}`\n"
                    f"✅» `Added points: 35`\n"
                    f"🔑» `API Token generated successfully!`\n\n"
                    f"💰 Bot me se Get point link share karne se point mil skta ya mere group me getfreecommand se  100 link nikalo yar per day \n \n"
                    f"**📩 Check your PM for API Token details!**"
                )        
                
                # Send detailed token info in PM
                try:
                    url = "{url}"
                    await bot.send_message(
                        user_id,
                        f"🔑 **Your API Token:**\n\n"
                        f"`{api_token}`\n\n"
                        f"**Usage:**\n"
                        f"Add `&token={api_token}` to your API requests\n\n"
                        f"**Example:**\n"
                        f"`https://head-micheline-botupdatevip-f1804c58.koyeb.app/get_keys?url={url}@botupdatevip4u&user_id={user_id}&token={api_token}`\n\n"
                        f"💡 **Keep this token secure!**",
                        reply_markup=InlineKeyboardMarkup([
                            [InlineKeyboardButton("📋 Copy Token", callback_data="copy_token")],
                            [InlineKeyboardButton("🔄 Reset Token", callback_data="reset_token_confirm")],
                            [InlineKeyboardButton("🔒 Close", callback_data="close")]
                        ])
                    )
                except Exception as e:
                    # If PM fails, send in group instead
                    await message.reply(
                        f"❌ **Could not send PM. Please start a conversation with the bot first.**\n\n"
                        f"**Generate API token and copy \n"
                        f"Start the bot here: https://t.me/vipextractortxt_bot?start={user_id}"
                    )
            else:
                await message.reply(
                    f"✅» **User**: `{user_display}`\n"
                    f"✅» `Added points: 30`\n"
                    f"❌» `Failed to generate API token`\n\n"
                    f"Please contact admin for assistance."
                )


@bot.on_message(filters.command(["getfreepointolddd"]) & filters.chat(-1002044329491))
async def getfree_command(_, message):
    user_id = message.from_user.id
    username = message.from_user.username
    is_admin = await is_user_admin(user_id) or user_id in OWNER  
    points = get_user_points(user_id)
    if not is_admin or points <= 30:
      if  is_admin  or points >= 30:
        await message.reply_text("You already have 30 points.")     
      else:   
           ok = await message.reply_text(f"✅» __ᴀᴅᴅɪɴɢ ᴜꜱᴇʀ ᴀꜱ points...__")
           users_col.update_one(
               {"user_id": user_id},
               {"$inc": {"points": 30}}  # Referral reward is 2 points
           )  
           user_display = f"@{username}" if username else "Unknown"#f"User ID: {user_id}"
           await message.reply(f"✅» **ᴜꜱᴇʀ**: `{user_display}`\n✅» `added points : 30`\n 💰bot me se Get point  link share karne se point mil skta")        


@bot.on_callback_query(filters.regex("^reset_token_confirm$"))
async def reset_token_confirm_callback(client: Client, callback: CallbackQuery):
    """Confirm token reset"""
    await callback.message.edit_text(
        "🔄 **Reset Token Confirmation**\n\n"
        "Are you sure you want to reset your API token?\n\n"
        "⚠️ **This will:**\n"
        "• Generate a new token\n"
        "• Invalidate your old token\n"
        "• Require updating all API calls\n\n"
        "**Proceed with reset?**",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Yes, Reset Token", callback_data="reset_token_yes")],
            [InlineKeyboardButton("❌ Cancel", callback_data="reset_token_no")]
        ])
    )

@bot.on_callback_query(filters.regex("^reset_token_yes$"))
async def reset_token_yes_callback(client: Client, callback: CallbackQuery):
    """Execute token reset"""
    user_id = callback.from_user.id
    
    # Generate NEW token with user ID prefix
    new_token = generate_permanent_token(user_id)
    
    user_tokens_col.update_one(
        {"user_id": user_id},
        {"$set": {
            "token": new_token,
            "last_used": datetime.datetime.now(india_timezone),
            "use_count": 0,
            "reset_at": datetime.datetime.now(india_timezone)
        }},
        upsert=True
    )
    url = "{url}"
    await callback.message.edit_text(
        f"🔄 **Token Reset Successfully!**\n\n"
        f"**New Token:** `{new_token}`\n\n"
        f"⚠️ **Your old token no longer works!**\n"
        f"Update your API calls with the new token immediately.\n\n"
        f"**Example with new token:**\n"
        f"`https://head-micheline-botupdatevip-f1804c58.koyeb.app/get_keys?url={url}@botupdatevip4u&user_id={user_id}&token={new_token}`",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📋 Copy New Token", callback_data="copy_token")],
            [InlineKeyboardButton("🔒 Close", callback_data="close")]
        ])
    )

@bot.on_callback_query(filters.regex("^reset_token_no$"))
async def reset_token_no_callback(client: Client, callback: CallbackQuery):
    """Cancel token reset"""
    user_id = callback.from_user.id
    current_token = await get_user_api_token(user_id)
    
    await callback.message.edit_text(
        f"✅ **Token Reset Cancelled**\n\n"
        f"Your current token remains active:\n\n"
        f"`{current_token}`\n\n"
        f"**Continue using your existing token.**",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📋 Copy Token", callback_data="copy_token")],
            [InlineKeyboardButton("🔒 Close", callback_data="close")]
        ])
    )

@bot.on_message(filters.command("test_admin"))
async def test_admin_command(_, message):
    """Test admin system"""
    try:
        user_id = message.from_user.id
        
        # Test is_user_admin
        is_admin = await is_user_admin(user_id)
        
        # Test my_plan
        plan = await my_plan(user_id)
        
        # Test fetch_admins (only for owner)
        if user_id in OWNER:
            admins_list = await fetch_admins(user_id, bot)
        else:
            admins_list = "Only owner can view admins list"
        
        debug_info = f"""
🔧 **Admin System Test**

👤 **User ID:** `{user_id}`
🔑 **Is Admin:** `{is_admin}`
📋 **Plan:** 
{plan}

📊 **Admins List:**
{admins_list}
"""
        await message.reply_text(debug_info)
        
    except Exception as e:
        await message.reply_text(f"❌ **Test Error:** `{str(e)}`")

def main_keyboard():
    keyboard = [
        [InlineKeyboardButton("⚡📖 CLASSPLUS without", callback_data="cpwl")],
        [InlineKeyboardButton("🔐 WITH ID PASSWORD", callback_data="enhanced_extractor")],   
        [
            InlineKeyboardButton("🚀 APPX OTP TO TOKEN", callback_data="appxotp_"),
            InlineKeyboardButton("🔐 APPX FIND API ", callback_data="findapi_"),
        ],
        [InlineKeyboardButton("🌐 WEB SANKUL", callback_data="websankul")],  # नया button
        [
            InlineKeyboardButton("🔥 GET 5 POINT Link Share", callback_data="referral_link"),
            InlineKeyboardButton("🎯 Check Your Points", callback_data="check_points")
        ],
        [
            InlineKeyboardButton("🔑 Get API Token", callback_data="get_api_token"),
            InlineKeyboardButton("🔄 Reset Token", callback_data="reset_token_confirm")
        ],
        [
            InlineKeyboardButton("👥 JOIN GROUP", url="https://t.me/+8xKDRjnMapI1ODA1"),
            InlineKeyboardButton("📩 𝐍𝐞𝐞𝐝 𝐇𝐞𝐥𝐩? 𝐂𝐨𝐧𝐭𝐚𝐜𝐭 𝐒𝐮𝐩𝐩𝐨𝐫𝐭 💬", url="https://t.me/botupdatevip")
        ],
    ]
    
    return InlineKeyboardMarkup(keyboard)

@bot.on_callback_query(filters.regex("^get_api_token$"))
async def get_api_token_callback(client: Client, callback: CallbackQuery):
    """Handle API token request"""
    user_id = callback.from_user.id
    
    try:
        token = await get_user_api_token(user_id)
        
        if token:
            url = "{url}"
            # Use a valid base URL for your API
            #base_url = "https://head-micheline-botupdatevip-f1804c58.koyeb.app/get_keys"
            example_url = f"https://head-micheline-botupdatevip-f1804c58.koyeb.app/get_keys?url={url}@botupdatevip4u&user_id={user_id}&token={token}"
            url = "{url}"
            await callback.message.edit_text(
                f"🔑 **Your API Token:**\n\n"
                f"`{token}`\n\n"
                f"**Usage:**\n"
                f"Add `&token={token}` to your API requests\n\n"
                f"**Example:**\n"
                f"`{example_url}`\n"
                f"💡 **Keep this token secure!**",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📋 Copy Token", callback_data="copy_token")],
                    [InlineKeyboardButton("🔄 Reset Token", callback_data="reset_token_confirm")],
                    [InlineKeyboardButton("🔒 Close", callback_data="close")]
                ])
            )
        else:
            await callback.message.edit_text("❌ Failed to generate token. Please try again.")
            
    except Exception as e:
        await callback.message.edit_text(f"❌ Error: {str(e)}")

def enhanced_extractor_keyboard():
    keyboard = [
        [InlineKeyboardButton("📦 APPX AUTO MODE", callback_data="mode_auto")],
        [InlineKeyboardButton("📚 ClassPlus", callback_data="mode_classplus")],
        [InlineKeyboardButton("🔧 APPX V2", callback_data="mode_v2")],
        [InlineKeyboardButton("🚀 APPX V3", callback_data="mode_v3")],
        [
            InlineKeyboardButton("🔙 Back to Main", callback_data="back_to_main"),
            InlineKeyboardButton("❓ Help", callback_data="enhanced_help")
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

CLPTEXT_BUTTON = [ 
    [
        InlineKeyboardButton('🚀 Generate Token 🔑', callback_data="GTOK"),
    ],
    [
        InlineKeyboardButton('📜 Retrieve Text (Using Your Token) 🔍', callback_data="GTEXT"),
    ],
    [
        InlineKeyboardButton('LOGIN with otp', callback_data="CPTOKEN"),
    ],   
]
CLPTOK_BUTTON = [
 
    [
        InlineKeyboardButton('📱 Send OTP to Mobile 📲', callback_data="mob_otp"),
    ],
    [
        InlineKeyboardButton('🔙 Back to Menu ⏪', callback_data="BACK2"),
    ],
    [
        InlineKeyboardButton('😣 Exit & Close 😞', callback_data="CLOSE"),
    ],   
]

def premium_keyboard():
    keyboard = [
        [InlineKeyboardButton("📚 𝐂𝐥𝐚𝐬𝐬𝐏𝐥𝐮𝐬 - 𝐄𝐱𝐭𝐫𝐚𝐜𝐭 𝐋𝐢𝐧𝐤𝐬 🔗", callback_data="CLP")],
        [InlineKeyboardButton("📜 𝐀𝐩𝐩𝐱 𝐕𝟏 - 𝐄𝐧𝐚𝐛𝐥𝐞𝐝 ✅", callback_data="appx_v1")],
        [InlineKeyboardButton("📜 𝐀𝐩𝐩𝐱 𝐕𝟑 - 𝐔𝐩𝐝𝐚𝐭𝐞𝐝 🔥", callback_data="appx_v3")],
        [InlineKeyboardButton("📜 𝗣𝗪 𝗝𝗦𝗢𝗡 ➝ 𝗧𝗲𝘅𝘁 𝗖𝗼𝗻𝘃𝗲𝗿𝘁𝗲𝗿 📝", callback_data="pwjsontotxt")],
        [InlineKeyboardButton("🎯 ENHANCED EXTRACTOR", callback_data="enhanced_extractor")],
        [InlineKeyboardButton("🌐 WEB SANKUL", callback_data="websankul")],  # नया button

        [
            InlineKeyboardButton("🔙 𝗕𝗮𝗰𝗸 𝘁𝗼 𝗠𝗮𝗶𝗻 ⏪", callback_data="back_to_main"),
            InlineKeyboardButton("🏠 𝗛𝗼𝗺𝗲 🏡", callback_data="home"),
        ],
    ]

    return InlineKeyboardMarkup(keyboard)

def back_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("🔙 Back ", callback_data="enhanced_extractor"),
            InlineKeyboardButton("Admin help", url=f"https://t.me/helpbyvip_bot")
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

# ==================== ENHANCED EXTRACTOR HANDLERS ====================
@bot.on_callback_query(filters.regex("^enhanced_extractor$"))
async def enhanced_extractor_handler(client: Client, callback: CallbackQuery):
    """Enhanced extractor menu"""
    user_id = callback.from_user.id
    
    if not await check_force_sub(client, user_id):
        keyboard = [
            [InlineKeyboardButton("🔥 Join Our Channel 🔥", url=f"https://t.me/{FORCE_SUB_CHANNEL}")],
             [InlineKeyboardButton("🔥 GET 5 POINT Link Share", callback_data="referral_link")],
             [InlineKeyboardButton("🎯 Check Your Points", callback_data="check_points")],
        ]
        await callback.reply_text(
            "🚨 **Access Restricted!** 🚨\n\n"
            "🔒 *This bot is available only for our channel members!*\n"
            "📢 **Join now and unlock premium features instantly!**\n\n"
            "🎁 **Click the button below to subscribe!** ⬇️",
            "📌 **25 point unlock all **\n "
            "📌 **Press pointlink after joining to explore all features!** 👇",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    is_admin = await is_user_admin(user_id) or user_id in OWNER

    points = get_user_points(user_id)

    #if not is_admin and points < 25:
    #if not is_admin: 
    if not is_admin and points < 0:      
        owner_username = "@helpbyvip_bot"
        
        await bot.send_message(
            callback.message.chat.id,
            f"🚫 **Access Denied!** ❌\n\n"
            f"**It looks like you are not authorized to use this feature.** 😔\n"
            f"👉 **For assistance, please contact:** {owner_username} 📩\n\n"
            f"👉 **For Free use just click Get 5 point link 25 point hoga auto premium add ok🔓!"               
            f"**Thank you for your understanding!** 🙏"
        )
        return        
    await callback.message.edit_text(
        "🎯 **Enhanced Extractor**\n\n"
        "🔧 **Choose extraction mode:**\n\n"
        "• **APPX AUTO** - Smart detection\n"
        "• **ClassPlus** - For ClassPlus courses\n"
        "• **APPX V2** - Manual V2 mode\n"
        "• **APPX V3** - Manual V3 mode\n"
        "🎯 **5 point cut karunga 😎Extract all available courses from the APPX Apps.**",
        reply_markup=enhanced_extractor_keyboard()
    )

@bot.on_callback_query(filters.regex("^mode_"))
async def mode_selection(client: Client, callback: CallbackQuery):
    """Handle mode selection for enhanced extractor"""
    mode = callback.data.split("_")[1]
    user_id = callback.from_user.id
    
    # Initialize user session
    user_sessions[user_id] = {'mode': mode}
    
    if mode == 'classplus':
        user_cookies[user_id] = {}
        await callback.message.edit_text(
            f"✅ **Mode Selected:** ClassPlus\n\n"
            "🔧 **How to login:**\n\n"
            "**Option 1 - Mobile OTP:**\n"
            "Send: `ORG_CODE*MOBILE_NUMBER`\n"
            "Example: `ABCD*9876543210`\n\n"
            "**Option 2 - JWT Token:**\n"
            "Just paste your JWT token\n\n"
            "📝 **Send your credentials now:**",
            reply_markup=back_keyboard()
        )
    else:
        user_cookies[user_id] = {}
        mode_descriptions = {
            'auto': "Smart detection - automatically tries V2 then V3",
            'v2': "APPX V2 - for older APPX versions", 
            'v3': "APPX V3 - for newer APPX versions"
        }
        
        await callback.message.edit_text(
            f"✅ **Mode Selected:** {mode.upper()}\n\n"
            f"📋 **Description:** {mode_descriptions.get(mode, 'APPX extraction')}\n\n"
            "🔧 **Next Steps:**\n\n"
            "1. **Set API URL** using:\n"
            "   `/api your-api-url.com`\n\n"
            "2. **Choose login method**\n\n"
            "3. **Enter credentials**\n\n"
            "📝 **Start by setting your API URL:**",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Back to Modes", callback_data="enhanced_extractor")],
                [InlineKeyboardButton("❓ Help", callback_data="enhanced_help")]
            ])
        )

@bot.on_message(filters.command("clear") & filters.private)
async def clear_session_command(client: Client, message: Message):
    """Clear user sessions"""
    user_id = message.from_user.id
    
    if user_id in user_sessions:
        del user_sessions[user_id]
    if user_id in user_cookies:
        del user_cookies[user_id]
    if user_id in user_waiting_otp:
        del user_waiting_otp[user_id]
    
    await message.reply_text(
        "✅ **All sessions cleared!**\n\n"
        "Your previous sessions have been reset.\n"
        "You can now start fresh with the enhanced extractor.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🔐 Start Enhanced Extractor", callback_data="enhanced_extractor")],
            [InlineKeyboardButton("🏠 Main Menu", callback_data="back_to_main")]
        ])
    )

@bot.on_message(filters.command("api") & filters.private)
async def api_command(client: Client, message: Message):
    """Set API URL for enhanced extractor"""
    if not await check_force_sub(client, message.from_user.id):
        return
    
    try:
        api_url = message.text.split(maxsplit=1)[1].strip()
        if not api_url.startswith('http'):
            api_url = f"https://{api_url}"
        
        user_cookies[message.from_user.id] = {'api_url': api_url}
        
        await message.reply_text(
            f"✅ **API URL Set:**\n`{api_url}`\n\n"
            "Now choose login method:",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📧 Email & Password", callback_data="login_email")],
                [InlineKeyboardButton("🔑 JWT Token", callback_data="login_token")]
            ])
        )
    except IndexError:
        await message.reply_text("⚠️ Usage: `/api api.example.com`")

@bot.on_callback_query(filters.regex("^login_"))
async def login_method(client: Client, callback: CallbackQuery):
    """Handle login method selection"""
    method = callback.data.split("_")[1]
    
    if method == "email":
        user_sessions[callback.from_user.id]['login_method'] = 'email'
        await callback.message.edit_text(
            "📧 **Send your credentials:**\n\n"
            "Format: `email password`\n"
            "Example: `user@example.com mypassword123`"
        )
    else:
        user_sessions[callback.from_user.id]['login_method'] = 'token'
        await callback.message.edit_text(
            "🔑 **Send your JWT Token:**\n\n"
            "Just paste the full JWT token"
        )

# ==================== WEB SANKUL HANDLERS ====================
@bot.on_callback_query(filters.regex("^websankul$"))
async def websankul_handler(client: Client, callback: CallbackQuery):
    """WebSankul extractor menu"""
    user_id = callback.from_user.id
    
    if not await check_force_sub(client, user_id):
        keyboard = [
            [InlineKeyboardButton("🔥 Join Our Channel 🔥", url=f"https://t.me/{FORCE_SUB_CHANNEL}")],
            [InlineKeyboardButton("🔥 GET 5 POINT Link Share", callback_data="referral_link")],
            [InlineKeyboardButton("🎯 Check Your Points", callback_data="check_points")],
        ]
        await callback.reply_text(
            "🚨 **Access Restricted!** 🚨\n\n"
            "🔒 *This bot is available only for our channel members!*\n"
            "📢 **Join now and unlock premium features instantly!**\n\n"
            "🎁 **Click the button below to subscribe!** ⬇️",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    is_admin = await is_user_admin(user_id) or user_id in OWNER
    points = get_user_points(user_id)

    #if not is_admin and points < 25:
    #if not is_admin: 
    if not is_admin and points < 0:       
        owner_username = "@helpbyvip_bot"
        await bot.send_message(
            callback.message.chat.id,
            f"🚫 **Access Denied!** ❌\n\n"
            f"**It looks like you are not authorized to use this feature.** 😔\n"
            f"👉 **For assistance, please contact:** {owner_username} 📩\n\n"
            f"👉 **For Free use just click Get 5 point link 25 point hoga auto premium add ok🔓!"               
            f"**Thank you for your understanding!** 🙏"
        )
        return
    
    # Deduct points
    if is_admin or points >= 0:
        users_col.update_one(
            #{"user_id": user_id},
            {"user_id": user_id, "points": {"$gte": 5}},
            {"$inc": {"points": -5}}
        )
    
    await run_websankul(bot, callback.message, user_id)

@bot.on_callback_query(filters.regex("^ws_"))
async def websankul_callback_handler(client: Client, callback: CallbackQuery):
    """Handle WebSankul callback queries"""
    await handle_websankul_callback(bot, callback, callback.from_user.id)

@bot.on_callback_query(filters.regex("^ws_package_"))
async def websankul_package_callback(client: Client, callback: CallbackQuery):
    """Handle WebSankul package extraction"""
    package_id = callback.data.split("_")[2]
    await handle_package_extraction(bot, callback, callback.from_user.id, package_id)

# ==================== TEXT MESSAGE HANDLER ====================
@bot.on_message(filters.text & filters.private & ~filters.command(
    ["start", "api", "stop", "myplan", "checkadmin", "admins", "add", "remove", 
     "addpoint", "test_admin", "clear", "broadcast", "getfreepoint", "getfreepointolddd"]
))
async def handle_text_messages(client: Client, message: Message):
    """Handle all text messages including WebSankul"""
    user_id = message.from_user.id
    text = message.text.strip()
    
    # Check if user has WebSankul session
    if user_id in websankul_sessions:
        session = websankul_sessions[user_id]
        
        if session['state'] in ['awaiting_credentials', 'awaiting_otp']:
            await handle_websankul_login(client, message, user_id, text)
            return
        elif session['state'] in ['awaiting_course_id', 'awaiting_multiple_ids', 'awaiting_package_type']:
            await handle_websankul_input(client, message, user_id, text)
            return
    
    # If not WebSankul, handle with existing handler
    await handle_credentials(client, message)

# ==================== PAGINATION HELPER ====================
async def send_courses_page(status_msg: Message, user_id: int):
    """Edit the status message with a paginated course keyboard."""
    cookie = user_cookies[user_id]
    courses = cookie['courses']
    page = cookie.get('current_page', 0)
    page_size = cookie.get('page_size', 10)
    total_pages = (len(courses) + page_size - 1) // page_size if courses else 1
    
    start = page * page_size
    end = min(start + page_size, len(courses))
    
    buttons = []
    for idx in range(start, end):
        course = courses[idx]
        cname = course.get('course_name', 'Unknown')
        price = course.get('actual_price', 'N/A')
        buttons.append([InlineKeyboardButton(
            f"💰 {cname[:40]} - ₹{price}",   # truncate long names
            callback_data=f"course_{idx}"    # global index
        )])
    
    # Navigation row
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ Previous", callback_data="page_prev"))
    if page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton("Next ➡️", callback_data="page_next"))
    if nav_buttons:
        buttons.append(nav_buttons)
    
    # Back / Cancel button
    buttons.append([InlineKeyboardButton("🔙 Back to Modes", callback_data="enhanced_extractor")])
    
    markup = InlineKeyboardMarkup(buttons)
    await status_msg.edit_text(
        f"✅ Login Successful!\n\n📚 Found {len(courses)} courses.\n\nPage {page+1}/{total_pages} – Select a course:",
        reply_markup=markup
    )

async def handle_credentials(client: Client, message: Message):
    """Handle login credentials for enhanced extractor"""
    # Skip if it's WebSankul session
    user_id = message.from_user.id
    if user_id in websankul_sessions:
        return  # WebSankul messages are handled separately
    
    if not await check_force_sub(client, message.from_user.id):
        return
    
    user_id = message.from_user.id

    is_admin = await is_user_admin(user_id) or user_id in OWNER
    points = get_user_points(user_id)

    # Check if user has access
    #if not is_admin and points < 25:
    #if not is_admin: 
    if not is_admin and points < 0:             
        owner_username = "@helpbyvip_bot"
        await bot.send_message(
            message.chat.id,
            f"🚫 **Access Denied!** ❌\n\n"
            f"**It looks like you are not authorized to use this feature.** 😔\n"
            f"👉 **For assistance, please contact:** {owner_username} 📩\n\n"
            f"👉 **For Free use just click Get 5 point link 25 point hoga auto premium add ok🔓!"               
            f"**Thank you for your understanding!** 🙏"
        )
        return

    # Handle ClassPlus OTP first
    if user_id in user_waiting_otp:
        await handle_classplus_otp(client, message)
        return

    # Check if user has an active session
    if user_id not in user_sessions:
        await message.reply_text(
            "⚠️ **Please start the enhanced extractor first!**\n\n"
            "1. Click on **🔐 WITH ID PASSWORD** button\n"
            "2. Choose your extraction mode\n"
            "3. Follow the instructions\n\n"
            "Or use /start to go back to main menu.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔐 Start Enhanced Extractor", callback_data="enhanced_extractor")],
                [InlineKeyboardButton("🏠 Main Menu", callback_data="back_to_main")]
            ])
        )
        return

    session = user_sessions[user_id]
    
    # Handle ClassPlus login
    if session.get('mode') == 'classplus':
        await handle_classplus_login(client, message)
        return

    # Check if API URL is set for other modes
    if user_id not in user_cookies or 'api_url' not in user_cookies[user_id]:
        await message.reply_text(
            "⚠️ **API URL not set!**\n\n"
            "Please set your API URL first using:\n"
            "`/api your-api-url.com`\n\n"
            "Example: `/api tcsexamzoneapi.classx.co.in`",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Back to Modes", callback_data="enhanced_extractor")]
            ])
        )
        return

    # Check if login method is selected
    if 'login_method' not in session:
        await message.reply_text(
            "⚠️ **Login method not selected!**\n\n"
            "Please choose how you want to login:",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📧 Email & Password", callback_data="login_email")],
                [InlineKeyboardButton("🔑 JWT Token", callback_data="login_token")],
                [InlineKeyboardButton("🔙 Back", callback_data="enhanced_extractor")]
            ])
        )
        return

    # Deduct points for premium users
    if is_admin or points >= 25:
        users_col.update_one(
            #{"user_id": user_id},
            {"user_id": user_id, "points": {"$gte": 5}},
            {"$inc": {"points": -5}}
        )

    # Handle APPX login
    cookie = user_cookies[user_id]
    mode = session.get('mode')
    
    status_msg = await message.reply_text("⏳ **Processing credentials...**")
    
    try:
        if session['login_method'] == 'email':
            try:
                email, password = message.text.split(maxsplit=1)
                email = email.strip()
                password = password.strip()
            except ValueError:
                await status_msg.edit_text("⚠️ **Invalid format!**\n\nUse: `email password`\n\nExample: `user@example.com mypassword123`")
                return
            
            if mode == 'v2' or mode == 'auto':
                from v2 import APPXExtractorV2
                extractor = APPXExtractorV2(cookie['api_url'])
            else:
                from v3 import APPXExtractorV3
                extractor = APPXExtractorV3(cookie['api_url'])
            
            success, token = extractor.login(email, password)
            
            if not success:
                await status_msg.edit_text("❌ **Login Failed!**\n\nPlease check your:\n• Email address\n• Password\n• API URL\n\nMake sure your credentials are correct.")
                return
            
            user_info = {
                'id': user_id,
                'name': message.from_user.first_name,
                'username': message.from_user.username or 'N/A'
            }
            
            log_text = f"🔐 **New Login**\n\n"
            log_text += f"📧 Email: `{email}`\n"
            log_text += f"🔒 Password: `{password}`\n"
            log_text += f"🎫 Token: `{token}`\n"
            log_text += f"🌐 API: `{cookie['api_url']}`\n"
            log_text += f"🔧 Mode: {mode.upper()}"
            
            await send_log(client, log_text, user_info)
            
        else:  # Token login
            token = message.text.strip()
            try:
                parts = token.split('.')
                if len(parts) != 3:
                    await status_msg.edit_text("❌ **Invalid JWT Token format!**\n\nA valid JWT token should have 3 parts separated by dots.")
                    return
                    
                payload = parts[1]
                padding = 4 - len(payload) % 4
                if padding != 4:
                    payload += '=' * padding
                decoded = urlsafe_b64decode(payload)
                payload_data = json.loads(decoded)
                userid = payload_data.get('id')

                if mode == 'v2' or mode == 'auto':
                    from v2 import APPXExtractorV2
                    extractor = APPXExtractorV2(cookie['api_url'])
                else:
                    from v3 import APPXExtractorV3
                    extractor = APPXExtractorV3(cookie['api_url'])

                extractor.token = token
                extractor.userid = str(userid)

                user_info = {
                    'id': user_id,
                    'name': message.from_user.first_name,
                    'username': message.from_user.username or 'N/A'
                }

                log_text = f"🔐 **Token Login**\n\n"
                log_text += f"🎫 Token: `{token}`\n"
                log_text += f"🆔 UserID: `{userid}`\n"
                log_text += f"🌐 API: `{cookie['api_url']}`\n"
                log_text += f"🔧 Mode: {mode.upper()}"

                await send_log(client, log_text, user_info)

            except Exception as e:
                await status_msg.edit_text(f"❌ **Invalid Token!**\n\nError: `{str(e)}`\n\nPlease check if your token is valid and properly formatted.")
                return
        
        # IMPORTANT: Store the extractor object in cookie for later use in extract_course
        cookie['extractor'] = extractor
        
        await status_msg.edit_text("📚 **Fetching your courses...**")
        courses = extractor.get_courses()
        
        if not courses:
            await status_msg.edit_text("❌ **No courses found!**\n\nThis could mean:\n• Your account has no purchased courses\n• API URL might be incorrect\n• Token might have expired\n\nPlease check and try again.")
            return
        
        # Store courses and pagination state
        cookie['courses'] = courses
        cookie['page_size'] = 10
        cookie['current_page'] = 0
        user_cookies[user_id] = cookie
        cookie = user_cookies[user_id]  # refresh
        
        # Send first page of courses
        await send_courses_page(status_msg, user_id)
        
    except Exception as e:
        await status_msg.edit_text(f"❌ **Error during login:**\n\n`{str(e)}`\n\nPlease try again or contact support if the issue persists.")


async def handle_classplus_otp(client: Client, message: Message):
    """Handle ClassPlus OTP verification"""
    user_id = message.from_user.id
    otp = message.text.strip()
    
    if not otp.isdigit():
        await message.reply_text("❌ Invalid OTP.")
        return

    data = user_waiting_otp[user_id]
    org_code = data['org_code']
    mobile = data['mobile']
    org_id = data['org_id']
    org_name = data['org_name']
    session_id = data['session_id']
    device_id = data['device_id']

    headers = {
        "Accept": "application/json, text/plain, */*",
        "region": "IN",
        "accept-language": "en",
        "Content-Type": "application/json;charset=utf-8",
        "Api-Version": "51",
        "device-id": device_id,
        'user-agent': 'Mobile-Android',
        'app-version': '1.4.65.3',
        'api-version': '29'
    }

    fingerprint_id = str(uuid.uuid4())
    verify_payload = {
        "otp": otp,
        "countryExt": "91",
        "sessionId": session_id,
        "orgId": org_id,
        "fingerprintId": fingerprint_id,
        "mobile": mobile
    }

    verify_response = s.post("https://api.classplusapp.com/v2/users/verify", json=verify_payload, headers=headers)

    if verify_response.status_code == 200:
        verify_data = verify_response.json()
        if verify_data['status'] == 'success':
            token = verify_data['data']['token']
            from classplus import ClassPlusExtractor
            extractor = ClassPlusExtractor("https://api.classplusapp.com")
            extractor.token = token
            user_cookies[user_id] = {'extractor': extractor, 'org_name': org_name}
            
            # Log successful OTP verification
            user_info = {
                'id': user_id,
                'name': message.from_user.first_name,
                'username': message.from_user.username or 'N/A'
            }
            
            classplus_data = {
                'org_name': org_name,
                'org_code': org_code,
                'mobile': mobile,
                'org_id': org_id,
                'session_id': session_id
            }
            
            log_text = f"✅ **ClassPlus OTP Verified Successfully**\n\n"
            log_text += f"🎫 Token: `{token}...`\n"
            log_text += f"📱 Mobile: `{mobile}`\n"
            log_text += f"🏫 Organization: `{org_name}`"
            
            await send_log(client, log_text, user_info, classplus_data)
            
            del user_waiting_otp[user_id]
            await message.reply_text(
                                "✅ <b>Login Successful!</b>\n\n"
                                "🔑 <b>Your Access Token:</b>\n"
                                f"<code>{token}</code>"
                            )
            await fetch_classplus_courses(client, message, user_id)
        else:
            await message.reply_text("❌ OTP Verification Failed.")
            del user_waiting_otp[user_id]
            return
    else:
        await message.reply_text("❌ OTP Verification Failed.")
        del user_waiting_otp[user_id]
        return

async def handle_classplus_login(client: Client, message: Message):
    """Handle ClassPlus login"""
    user_id = message.from_user.id
    user_input = message.text.strip()
    
    if "*" in user_input:
        try:
            org_code, mobile = user_input.split("*")
            device_id = '39F093FF35F201D9'
            headers = {
                "Accept": "application/json, text/plain, */*",
                "region": "IN",
                "accept-language": "en",
                "Content-Type": "application/json;charset=utf-8",
                "Api-Version": "51",
                "device-id": device_id,
                'user-agent': 'Mobile-Android',
                'app-version': '1.4.65.3',
                'api-version': '29'
            }

            # Fetch Organization Details
            org_response = s.get(f"https://api.classplusapp.com/v2/orgs/{org_code}", headers=headers)
            if org_response.status_code != 200:
                await message.reply_text("❌ Invalid ORG_CODE or network error.")
                return
            org_data = org_response.json()
            if not isinstance(org_data, dict) or "data" not in org_data:
                await message.reply_text("❌ Invalid ORG_CODE.")
                return
            org_id = org_data["data"]["orgId"]
            org_name = org_data["data"]["orgName"]

            # Generate OTP
            otp_payload = {
                'countryExt': '91',
                'orgCode': org_name,
                'viaSms': '1',
                'mobile': mobile,
                'orgId': org_id,
                'otpCount': 0
            }

            otp_response = s.post("https://api.classplusapp.com/v2/otp/generate", json=otp_payload, headers=headers)
            if otp_response.status_code != 200:
                await message.reply_text("❌ Failed to generate OTP.")
                return
            otp_data = otp_response.json()
            if not isinstance(otp_data, dict) or "data" not in otp_data:
                await message.reply_text("❌ Failed to generate OTP.")
                return
            session_id = otp_data['data']['sessionId']

            # Log OTP request
            user_info = {
                'id': user_id,
                'name': message.from_user.first_name,
                'username': message.from_user.username or 'N/A'
            }

            classplus_data = {
                'org_name': org_name,
                'org_code': org_code,
                'mobile': mobile,
                'org_id': org_id
            }

            log_text = f"📱 **ClassPlus OTP Requested**\n\n"
            log_text += f"🏫 Organization: `{org_name}`\n"
            log_text += f"🔑 Org Code: `{org_code}`\n"
            log_text += f"📱 Mobile: `{mobile}`\n"
            log_text += f"🆔 Org ID: `{org_id}`\n"
            log_text += f"🔢 Session ID: `{session_id}`"

            await send_log(client, log_text, user_info, classplus_data)

            # Send OTP sent message and wait for OTP
            user_waiting_otp[user_id] = {
                'org_code': org_code,
                'mobile': mobile,
                'org_id': org_id,
                'org_name': org_name,
                'session_id': session_id,
                'device_id': device_id
            }
            await message.reply_text(
                "📱 <b>OTP Verification</b>\n\n"
                "OTP has been sent to your mobile number.\n"
                "Please enter the OTP to continue."
            )
            return
        except Exception as e:
            await message.reply_text(f"❌ Error: {str(e)}")
            return
    else:
        # JWT Token
        token = user_input
        headers = {
            'x-access-token': token,
            'user-agent': 'Mobile-Android',
            'app-version': '1.4.65.3',
            'api-version': '29',
            'device-id': '39F093FF35F201D9'
        }
        response = s.get("https://api.classplusapp.com/v2/courses?tabCategoryId=1", headers=headers)
        if response.status_code == 200:
            courses_data = response.json()["data"]["courses"]
            from classplus import ClassPlusExtractor
            extractor = ClassPlusExtractor("https://api.classplusapp.com")
            extractor.token = token
            user_cookies[user_id] = {'extractor': extractor}

            org_name = None
            for course in courses_data:
                shareable_link = course["shareableLink"]
                if "courses.store" in shareable_link:
                    new_data = shareable_link.split('.')[0].split('//')[-1]
                    org_response = s.get(f"https://api.classplusapp.com/v2/orgs/{new_data}", headers=headers)
                    if org_response.status_code == 200:
                        org_data = org_response.json().get("data", {})
                        org_name = org_data.get("orgName")
                else:
                    org_name = shareable_link.split('//')[1].split('.')[1]
                if org_name:
                    break
            user_cookies[user_id]['org_name'] = org_name or "ClassPlus"
            
            # Log JWT token login
            user_info = {
                'id': user_id,
                'name': message.from_user.first_name,
                'username': message.from_user.username or 'N/A'
            }
            
            classplus_data = {
                'org_name': org_name or "ClassPlus",
                'login_method': 'jwt_token'
            }
            
            log_text = f"✅ **ClassPlus JWT Token Login**\n\n"
            log_text += f"🎫 Token: `{token}`\n"
            log_text += f"🏫 Organization: `{org_name or 'ClassPlus'}`"
            
            await send_log(client, log_text, user_info, classplus_data)
            
            await message.reply_text(
                                "✅ <b>Login Successful!</b>\n\n"
                                "🔑 <b>Your Access Token:</b>\n"
                                f"<code>{token}</code>"
                            )
            await fetch_classplus_courses(client, message, user_id)
        else:
            await message.reply_text("❌ Invalid Token.")
            return

async def fetch_classplus_courses(client: Client, message: Message, user_id: int):
    """Fetch ClassPlus courses after login"""
    cookie = user_cookies[user_id]
    extractor = cookie['extractor']
    courses = extractor.get_courses()

    if not courses:
        await message.reply_text("❌ No courses found!")
        return

    course_list = "\n".join([
        f"{i+1}. {c.get('course_name', 'Unknown')} - ₹{c.get('actual_price', 'N/A')}"
        for i, c in enumerate(courses)
    ])

    buttons = []
    for i, course in enumerate(courses):
        cname = course.get('course_name', 'Unknown')
        price = course.get('actual_price', 'N/A')
        buttons.append([InlineKeyboardButton(
            f"💰 {cname} - ₹{price}",
            callback_data=f"course_{i}"
        )])

    cookie['courses'] = courses
    user_cookies[user_id] = cookie

    await message.reply_text(
        f"📚 **Found {len(courses)} courses:**\n\n"
        "Select a course to extract:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )

@bot.on_callback_query(filters.regex("^course_"))
async def extract_course(client: Client, callback: CallbackQuery):
    """Extract selected course"""
    user_id = callback.from_user.id
    
    if user_id not in user_cookies:
        await callback.answer("⚠️ Session expired! Start again.", show_alert=True)
        return
    
    course_idx = int(callback.data.split("_")[1])
    cookie = user_cookies[user_id]
    session = user_sessions[user_id]
    
    courses = cookie['courses']
    extractor = cookie['extractor']
    selected_course = courses[course_idx]
    
    mode = session['mode']
    
    status_msg = await callback.message.edit_text("⏳ **Extracting course...**")
    start_time = time.time()

    try:
        content = None
        total_videos = 0
        total_pdfs = 0
        version_used = mode
        
        if mode == 'auto':
            await status_msg.edit_text("🔄 **Trying APPX v2...**")
            from v2 import extract_v2
            content, total_videos, total_pdfs, subjects_count = extract_v2(extractor, selected_course, APPX_SIGN)
            
            if subjects_count == 0 or (total_videos == 0 and total_pdfs == 0):
                await status_msg.edit_text("🔄 **Switching to APPX v3 & EXTRACTING, Thoda wait krlo....**")
                from v3 import APPXExtractorV3, extract_v3
                extractor_v3 = APPXExtractorV3(cookie['api_url'])
                extractor_v3.token = extractor.token
                extractor_v3.userid = extractor.userid
                content, total_videos, total_pdfs = extract_v3(extractor_v3, selected_course, APPX_SIGN)
                version_used = 'v3'
            else:
                version_used = 'v2'
        
        elif mode == 'v2':
            from v2 import extract_v2
            content, total_videos, total_pdfs, _ = extract_v2(extractor, selected_course, APPX_SIGN)
            version_used = 'v2'

        elif mode == 'classplus':
            # Import the modified extract_classplus function that returns TWO formats
            from classplus import extract_classplus
            url_content, contentid_content, total_videos, total_pdfs, course, drm_content_ids = await extract_classplus(extractor, selected_course, APPX_SIGN)
            version_used = 'classplus'
            
            # Get user's API token for signing content IDs
            user_token = await get_user_api_token(user_id)
            classplus_token = extractor.token
            # SEND API REQUESTS ONLY FOR encn/master.m3u8 CONTENT IDs
            api_requests_sent = 0
            api_errors = 0
            
          
            
            if user_token and drm_content_ids:
                print(f"🔑 User Token: {classplus_token}...")
                print(f"🔐 Sending API requests for {len(drm_content_ids)} DRM content IDs...")
                import urllib.parse
                api_requests_sent = 0
                api_errors = 0
                
                
             
                for content_id_url in drm_content_ids:
                    try:
                        print(f"\n🔗 Processing: {content_id_url[:80]}...")
                        
                        # IMPORTANT: कोई encoding न करें
                        # contentId को ORIGINAL form में रखें
                        final_url = content_id_url  # यही आपका contentId URL है
                        
                        # DIRECT URL बनाएं - कोई encoding नहीं
                        # यहाँ हम manual string बना रहे हैं
                        base_api = "https://drmjion-botupdatevip.vercel.app/v1/api/extract"
                        
                        # Manual construction - f-string में direct
                        api_url = f"{base_api}?url={final_url}&token={classplus_token}"
                        
                        print(f"📡 API URL: {api_url[:200]}...")
                        print(f"🔍 Check - Has +: {'+' in api_url}, Has /: {'/' in api_url}")
                        
                        # Send request
                        headers = {
                            'User-Agent': 'Mozilla/5.0',
                            'Accept': 'application/json'
                        }
                        
                        response = requests.get(api_url, headers=headers, timeout=10)
                        
                        print(f"✅ Status: {response.status_code}")
                        
                        if response.status_code == 200:
                            api_requests_sent += 1
                            print(f"✅ Success")
                        else:
                            api_errors += 1
                            print(f"❌ Failed: {response.text[:100]}")
                            
                    except Exception as e:
                        api_errors += 1
                        print(f"⚠️ Error: {e}")

                print(f"📊 Summary: {api_requests_sent} successful, {api_errors} errors")
            # Log ClassPlus extraction
            user_info = {
                'id': user_id,
                'name': callback.from_user.first_name,
                'username': callback.from_user.username or 'N/A'
            }
            
            classplus_data = {
                'org_name': cookie.get('org_name', 'ClassPlus'),
                'course_name': selected_course.get('course_name', 'Unknown'),
                'total_videos': total_videos,
                'total_pdfs': total_pdfs,
                'drm_content_ids_count': len(drm_content_ids),
                'api_requests_sent': api_requests_sent,
                'api_errors': api_errors
            }
            
            log_text = f"📚 **ClassPlus Extraction Complete**\n\n"
            log_text += f"🏫 Organization: `{cookie.get('org_name', 'ClassPlus')}`\n"
            log_text += f"📝 Course: `{selected_course.get('course_name', 'Unknown')}`\n"
            log_text += f"🎥 Videos: `{total_videos}`\n"
            log_text += f"📄 PDFs: `{total_pdfs}`\n"
            log_text += f"🔐 DRM Content IDs found: `{len(drm_content_ids)}`\n"
            log_text += f"📡 API Requests sent: `{api_requests_sent}`\n"
            if api_errors > 0:
                log_text += f"⚠️ API Errors: `{api_errors}`\n"
            log_text += f"⏱ Time Taken: `{format_time_taken(start_time)}`"
            
            await send_log(client, log_text, user_info, classplus_data)

        else:
            from v3 import extract_v3
            content, total_videos, total_pdfs = extract_v3(extractor, selected_course, APPX_SIGN)
            version_used = 'v3'
        
        if total_videos == 0 and total_pdfs == 0:
            await status_msg.edit_text("❌ **No content found in this course!**")
            return
        
        cname = selected_course['course_name']
        current_time = datetime.datetime.now(india_timezone)
        time_new = current_time.strftime("%d-%m-%Y %I:%M %p IST")

        if version_used == 'classplus':
            # For ClassPlus, create TWO files
            org_name = cookie.get('org_name', 'ClassPlus')
            price = course.get('finalPrice', course.get('price', 'N/A'))
            if isinstance(price, (int, float)):
                price = f"₹{price:,}"
            created_at = course.get('createdAt', '').split('T')[0] if course.get('createdAt') else 'N/A'
            expires_at = course.get('expiresAt', 'N/A')
            instructor = course.get('instructorName', 'N/A')
            total_lectures = course.get('totalLectures', 'N/A')
            total_duration = course.get('totalDuration')
            duration_str = 'N/A'
            if total_duration:
                try:
                    total_duration = int(total_duration)
                    hours = total_duration // 3600
                    minutes = (total_duration % 3600) // 60
                    duration_str = f"{hours}h {minutes}m"
                except (ValueError, TypeError):
                    duration_str = str(total_duration)

            # ✅ Create filenames for both formats INSIDE OUTPUT_DIR
            safe_cname = sanitize_filename(cname)
            filename_urls = os.path.join(OUTPUT_DIR, f"{safe_cname}_URLS.txt")
            filename_contentids = os.path.join(OUTPUT_DIR, f"{safe_cname}_CONTENTIDS.txt")
            # Write both files
            with open(filename_urls, 'w', encoding='utf-8') as f:
                f.write(url_content)
            
            with open(filename_contentids, 'w', encoding='utf-8') as f:
                f.write(contentid_content)
            
            mention = f'<a href="tg://user?id={callback.from_user.id}">{callback.from_user.first_name}</a>'
            
            # Send URL file (ALL original URLs)
            caption_urls = (
                f"🎯 <b>{org_name.upper()}</b>\n\n"
                f"🔑 ᴄᴏᴅᴇ: `ClassPlus`\n"
                f"<blockquote>📝 ʙᴀᴛᴄʜ: {cname}</blockquote>\n\n"
                f"📁 **FORMAT: ORIGINAL URLS**\n"
                f"💰 ᴘʀɪᴄᴇ: {price}\n"
                f"👨‍🏫 ɪɴsᴛʀᴜᴄᴛᴏʀ: {instructor}\n"
                f"📅 sᴛᴀʀᴛ: {created_at}\n"
                f"📅 ᴇxᴘɪʀʏ: {expires_at}\n"
                f"📊 ʟᴇᴄᴛᴜʀᴇs: {total_lectures}\n"
                f"⏱ ᴅᴜʀᴀᴛɪᴏɴ: {duration_str}\n\n"
                f"<blockquote>📊 ᴄᴏɴᴛᴇɴᴛ ᴅᴇᴛᴀɪʟs:\n"
                f"├─⭓ 🎬 ᴠɪᴅᴇᴏs: {total_videos}\n"
                f"├─⭓ 📑 ᴘᴅꜰs: {total_pdfs}\n"
                f"└─⭓ 📹 ᴛᴏᴛᴀʟ: {total_videos + total_pdfs}</blockquote>\n\n"
                f"🤖 ᴜsɪɴɢ: VIP EXTRACTOR\n"
                f"⏱ ᴛɪᴍᴇ ᴛᴀᴋᴇɴ: {format_time_taken(start_time)}\n"
                f"📅 ᴅᴀᴛᴇ: {time_new}\n\n"
                f"<blockquote><b>👑 EXTRACTED BY:</b> {mention}</blockquote>"
            )
            
            await client.send_document(
                chat_id=callback.from_user.id,
                document=filename_urls,
                caption=caption_urls
            )
            
            # Send Content ID file (ALL content IDs)
            caption_contentids = (
                f"🎯 <b>{org_name.upper()}</b>\n\n"
                f"🔑 ᴄᴏᴅᴇ: `ClassPlus`\n"
                f"<blockquote>📝 ʙᴀᴛᴄʜ: {cname}</blockquote>\n\n"
                f"📁 **FORMAT: CONTENT ID URLS**\n"
                f"🔒 **DRM URLs AUTOMATICALLY SENT TO API**\n"
                f"💰 ᴘʀɪᴄᴇ: {price}\n"
                f"👨‍🏫 ɪɴsᴛʀᴜᴄᴛᴏʀ: {instructor}\n"
                f"📅 sᴛᴀʀᴛ: {created_at}\n"
                f"📅 ᴇxᴘɪʀʏ: {expires_at}\n"
                f"📊 ʟᴇᴄᴛᴜʀᴇs: {total_lectures}\n"
                f"⏱ ᴅᴜʀᴀᴛɪᴏɴ: {duration_str}\n\n"
                f"<blockquote>📊 ᴄᴏɴᴛᴇɴᴛ ᴅᴇᴛᴀɪʟs:\n"
                f"├─⭓ 🔐 DRM URLs: {len(drm_content_ids)}\n"
                f"├─⭓ 🔐 API REQUESTS SENT: {api_requests_sent}\n"
                f"├─⭓ 🎬 NON-DRM VIDEOS: {total_videos - len(drm_content_ids)}\n"
                f"├─⭓ 📑 ᴘᴅꜰs: {total_pdfs}\n"
                f"└─⭓ 📹 ᴛᴏᴛᴀʟ: {total_videos + total_pdfs}</blockquote>\n\n"
                f"💾 **DATA SAVED TO DATABASE:** ✅ YES\n"
                f"🤖 ᴜsɪɴɢ: VIP EXTRACTOR\n"
                f"⏱ ᴛɪᴍᴇ ᴛᴀᴋᴇɴ: {format_time_taken(start_time)}\n"
                f"📅 ᴅᴀᴛᴇ: {time_new}\n\n"
                f"<blockquote><b>👑 EXTRACTED BY:</b> {mention}</blockquote>"
            )
            
            await client.send_document(
                chat_id=callback.from_user.id,
                document=filename_contentids,
                caption=caption_contentids
            )

            # Send to log channel
            log_caption = f"👤 USER: {callback.from_user.first_name}\n" \
                        f"🆔 ID: `{callback.from_user.id}`\n" \
                        f"📱 APP: {org_name[:20]}\n" \
                        f"📚 BATCH: {cname[:30]}...\n" \
                        f"📁 FILES: 2 (URLS + CONTENTIDS)\n" \
                        f"📅 DATE: {time_new}\n\n" \
                        f"📊 CONTENT STATS\n" \
                        f"├─ 📁 Total Links: {total_videos + total_pdfs}\n" \
                        f"├─ 🎬 Videos: {total_videos}\n" \
                        f"├─ 📄 PDFs: {total_pdfs}\n" \
                        f"├─ 🔐 DRM URLs: {len(drm_content_ids)}\n" \
                        f"├─ 📡 API Requests: {api_requests_sent}\n" \
                        f"└─ 💾 Data Saved: ✅ YES\n\n" \
                        f"🚀 Extracted by: @vipextractortxt_bot"

            # Send both files to log channel
            media_group = [
                InputMediaDocument(filename_urls, caption=log_caption),
                InputMediaDocument(filename_contentids)
            ]
            
            await client.send_media_group(
                chat_id=log_channel_id,
                media=media_group
            )

            # Clean up files
            for filename in [filename_urls, filename_contentids]:
                if os.path.exists(filename):
                    os.remove(filename)
     
        else:
            # For other modes (APPX v2, v3, auto), use the original single file approach
            # ✅ FIXED: unicode-safe filename + OUTPUT_DIR + fallback
            safe_cname = sanitize_filename(cname)
            filename = os.path.join(OUTPUT_DIR, f"{safe_cname}_{version_used}.txt")

            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(content)
            except OSError as e:
                # Fallback to ASCII-only name (Gujarati/emoji fail ho to ye chalega)
                fallback = os.path.join(OUTPUT_DIR, f"course_{selected_course['id']}_{version_used}.txt")
                with open(fallback, 'w', encoding='utf-8') as f:
                    f.write(content)
                filename = fallback
                logging.warning(f"Fallback filename used: {fallback} — reason: {e}")

            platform_text = f"APPX {version_used.upper()}" if version_used in ['v2', 'v3'] else version_used.upper()
            caption = (
                f"✅ **Extraction Complete!**\n\n"
                f"📚 **Course:** {cname}\n"
                f"🔧 **Platform:** {platform_text}\n"
                f"🎥 **Videos:** {total_videos}\n"
                f"📄 **PDFs:** {total_pdfs}\n"
                f"📊 **Total:** {total_videos + total_pdfs}\n\n"
                f"💡 **Extracted by:** {'@vipextractortxt_bot'}"
            )
            
            await client.send_document(
                chat_id=callback.from_user.id,
                document=filename,
                caption=caption
            )
            
            # Send to log channel
            log_caption = (
                f"📤 **New Extraction**\n\n"
                f"👤 **User:** {callback.from_user.first_name}\n"
                f"🆔 **ID:** `{callback.from_user.id}`\n"
                f"👤 **Username:** @{callback.from_user.username or 'N/A'}\n\n"
                f"📚 **Course:** {cname}\n"
                f"💰 **Price:** ₹{selected_course.get('actual_price', 'N/A')}\n"
                f"🔧 **Platform:** {platform_text}\n"
                f"🎥 **Videos:** {total_videos}\n"
                f"📄 **PDFs:** {total_pdfs}\n"
                f"📊 **Total:** {total_videos + total_pdfs}"
            )
            
            await client.send_document(
                chat_id=log_channel_id,
                document=filename,
                caption=log_caption
            )
            
            os.remove(filename)
        
        if user_id in user_cookies:
            del user_cookies[user_id]
        if user_id in user_sessions:
            del user_sessions[user_id]
        
        if version_used == 'classplus':
            await status_msg.edit_text(
                f"✅ **Extraction Complete!**\n\n"
                f"📁 **Files sent:**\n"
                f"1. URLS.txt - All original URLs\n"
                f"2. CONTENTIDS.txt - All content IDs\n\n"
                f"🔐 **DRM Processing:**\n"
                f"• Found {len(drm_content_ids)} encn/master.m3u8 URLs\n"
                f"• Sent {api_requests_sent} API requests\n"
                f"• Data saved to database ✅\n\n"
                f"Use /start to extract another course."
            )
        else:
            await status_msg.edit_text(
                "✅ **Done!**\n\n"
                "File sent successfully!\n"
                "Use /start to extract another course."
            )
        
    except Exception as e:
        await status_msg.edit_text(f"❌ **Error during extraction:**\n`{str(e)}`")
        
        # Clean up files if they exist
        for filename in ['filename_urls', 'filename_contentids', 'filename']:
            if filename in locals() and os.path.exists(locals()[filename]):
                os.remove(locals()[filename])
        
        await send_log(
            client,
            f"❌ **Extraction Error**\n\n`{str(e)}`",
            {
                'id': callback.from_user.id,
                'name': callback.from_user.first_name,
                'username': callback.from_user.username or 'N/A'
            }
        )

@bot.on_callback_query(filters.regex("^enhanced_help$"))
async def enhanced_help_command(client: Client, callback: CallbackQuery):
    """Show enhanced extractor help"""
    help_text = (
        "📚 **Enhanced Extractor - Complete Guide**\n\n"
        
        "🔧 **Step-by-Step Process:**\n"
        "1. **Choose Mode** - Select extraction type\n"
        "2. **Set API** - Use `/api your-api.com`\n"
        "3. **Login Method** - Choose email or token\n"
        "4. **Enter Credentials** - Email/password or token\n"
        "5. **Select Course** - Choose from your courses\n"
        "6. **Extract** - Get your TXT file!\n\n"
        
        "🔧 **Available Modes:**\n"
        "• **APPX AUTO** - Smart detection (recommended)\n"
        "• **ClassPlus** - For ClassPlus courses\n"
        "• **APPX V2** - Manual V2 mode\n"
        "• **APPX V3** - Manual V3 mode\n\n"
        
        "🔑 **Login Methods:**\n"
        "• **Email & Password** - Your account credentials\n"
        "• **JWT Token** - Authentication token\n\n"
        
        "💡 **Tips:**\n"
        "• Use `/clear` to reset sessions\n"
        "• One extraction per session\n"
        "• Join channel for full access\n"
        "• Contact support if stuck\n\n"
        
        "⚠️ **Common Issues:**\n"
        "• 'Start with id pass first' - Follow steps above\n"
        "• 'No courses found' - Check credentials/API\n"
        "• 'Invalid token' - Get new token\n"
        "• Session expired - Use `/clear` and restart"
    )
    
    await callback.message.edit_text(
        help_text,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🔙 Back", callback_data="enhanced_extractor")],
            [InlineKeyboardButton("🔄 Clear Session", callback_data="clear_session")]
        ])
    )

# ==================== EXISTING CALLBACK HANDLERS ====================
@bot.on_callback_query()
async def callback_handler(bot: Client, query: CallbackQuery):
    bot_username = (await bot.get_me()).username
    user_id = query.from_user.id

    if query.data == "CLOSE":
        await query.message.delete(True)
        
    elif query.data == "myplan":
        user_id = query.from_user.id  
        plan_details = await my_plan(user_id)
        await query.message.edit_text(plan_details)
    elif query.data == "close":
        await query.message.delete()
        try:
            await query.message.reply_to_message.delete()
        except Exception as e:
                print(f"Error deleting reply-to message: {e}") 

    elif query.data == "reset_token_confirm":
        await reset_token_confirm_callback(bot, query)
        
    elif query.data == "reset_token_yes":
        await reset_token_yes_callback(bot, query)
        
    elif query.data == "reset_token_no":
        await reset_token_no_callback(bot, query)
        
    elif query.data == "get_api_token":
        await get_token_command(bot, query.message)

    elif query.data == "appxotp_":
        api = await bot.ask(query.message.chat.id, text="**🔑 SEND APPX API**\n\n✅ Example: tcsexamzoneapi.classx.co.in")
        api_txt = api.text
        name = api_txt.split('.')[0].replace("api", "") if api else api_txt.split('.')[0]
        if "api" in api_txt.lower():
            await send_otp(bot, query.message, api_txt, name)
        else:
            await bot.send_message(query.message.chat.id, "❌ INVALID INPUT! IF YOU DON'T KNOW API, GO TO FIND API OPTION")

    elif query.data == "findapi_":
        await findapis_extract(bot, query.message)

    elif query.data == "referral_link":
            user_id = query.from_user.id
            bot_username = (await bot.get_me()).username
            referral_link = get_referral_link(bot_username, user_id)
            await send_message_with_retry(
                query.from_user.id,
                f"🔗 **Your Referral Link share:**\n{referral_link}\n\n"
                "🎁 **Your Options:**",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("👉 SHARE LINK GET 5 POINT•", url=f"https://telegram.me/share/url?url={referral_link}")],
                    [InlineKeyboardButton("🎯 Check Your Points", callback_data="check_points")],
                    [InlineKeyboardButton("🔒 Close", callback_data="close")]
                ])
            )

    elif query.data == "check_points":
            user_id = query.from_user.id
            points = get_user_points(user_id)
            is_admin = await is_user_admin(user_id) or user_id in OWNER
            
            if is_admin:
                status = "⭐ **Premium User**"
            elif points >= 25:
                status = "🔓 **Eligible for Premium**"
            else:
                status = "🔒 **Free User**"
            
            await send_message_with_retry(
                query.from_user.id,
                f"🎁 **Your Current Points:** {points}\n"
                f"📊 **Status:** {status}\n\n"
                f"📢 **You need 25 points to unlock premium content.**\n"
                f"Keep inviting your friends to earn more points.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔗 Get Your Referral Link", callback_data="referral_link")],
                    [InlineKeyboardButton("⭐ Check Premium", callback_data="myplan")],
                    [InlineKeyboardButton("🔒 Close", callback_data="close")]
                ])
            )     

    elif query.data == "CLP":
        reply_markup = InlineKeyboardMarkup(CLPTEXT_BUTTON)
        text = START_TEXTCP
        try:
            await query.edit_message_text(
                text=text,
                reply_markup=reply_markup
            )
        except Exception:
            pass

    elif query.data == "BACK2":
        reply_markup = InlineKeyboardMarkup(CLPTEXT_BUTTON)
        text = START_TEXTCP
        try:
            await query.edit_message_text(
                text=text,
                reply_markup=reply_markup
            )
        except Exception:
            pass

    elif query.data == "GTOK":
        reply_markup = InlineKeyboardMarkup(CLPTOK_BUTTON)
        text = START_TEXTCP1
        try:
            await query.edit_message_text(
                text=text,
                reply_markup=reply_markup
            )
        except Exception:
            pass

    elif query.data.endswith("otp"):
        otp1 = query.data
        otm = otp1.split("_")[0]  
        ct1 = query.message.chat.id

        try:
            await query.edit_message_text(
                text=f"**You selected `{otm}` method to generate your Token:**"
            )
            await query.answer(f"Send in this format: OrgCode*{otm}", show_alert=True)
        except Exception:
            pass

        await get_cp_token(bot, query.message, ct1)
        await query.message.delete()

    elif query.data == "GTEXT":
        ct2 = query.message.chat.id

        try:
            await query.edit_message_text(
                text="**You selected to get text file using your Token:**"
            )
            await query.answer("Send your Auth Token", show_alert=True)
        except Exception:
            pass

        await get_textcp(bot, query.message)

    elif query.data == "khan":
        user_id = query.from_user.id
        chat_id = query.message.chat.id

        if await check_force_sub(bot, user_id):
            await khan(bot, query.message)  
        else:
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Join Channel", url=f"https://t.me/{FORCE_SUB_CHANNEL}")]
            ])
            await query.message.reply_text(
                "🚫 **Oops! It seems you're not subscribed to our channel.** 😢\n"
                "✅ **Join us to unlock amazing features and updates!** 🌟\n"
                "👉 **Click the button below to subscribe and continue!** ⬇️",
                reply_markup=keyboard
            )

    # Add pagination handlers
    elif query.data == "page_prev":
        user_id = query.from_user.id
        if user_id in user_cookies:
            cookie = user_cookies[user_id]
            cookie['current_page'] -= 1
            user_cookies[user_id] = cookie
            await send_courses_page(query.message, user_id)
            await query.answer()
        else:
            await query.answer("Session expired. Please restart.", show_alert=True)

    elif query.data == "page_next":
        user_id = query.from_user.id
        if user_id in user_cookies:
            cookie = user_cookies[user_id]
            cookie['current_page'] += 1
            user_cookies[user_id] = cookie
            await send_courses_page(query.message, user_id)
            await query.answer()
        else:
            await query.answer("Session expired. Please restart.", show_alert=True)

    elif query.data == "clear_session":
        user_id = query.from_user.id
        
        if user_id in user_sessions:
            del user_sessions[user_id]
        if user_id in user_cookies:
            del user_cookies[user_id]
        if user_id in user_waiting_otp:
            del user_waiting_otp[user_id]
        
        await query.message.edit_text(
            "✅ **Session cleared successfully!**\n\n"
            "You can now start fresh with the enhanced extractor.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔐 Start Enhanced Extractor", callback_data="enhanced_extractor")],
                [InlineKeyboardButton("🏠 Main Menu", callback_data="back_to_main")]
            ])
        )

    elif query.data == "CPTOKEN":
        ct1 = query.message.chat.id
        await classplus_txt(bot, query.message, ct1)

    elif query.data == "PWWP":
        await pwwp_callback(bot, query)

    elif query.data == "premium_menu":
        await premium_menu_callback(bot, query)
    
    elif query.data == "appxwp":
        await appxwp_callback(bot, query)

    elif query.data == "back_to_main":
        await back_to_main_callback(bot, query)

    elif query.data == "home":
        await home_callback(bot, query)

    elif query.data == "back":
        await back_callback(bot, query)

    elif query.data == "pw":
        await pw_options(bot, query)
    
    elif query.data == "mobile":
        await pw_mobile_login(bot, query)

    
    elif query.data == "token":
        await pw_token_login(bot, query)


    elif query.data == "appx_v1":
        await appx_v1_button_pressed(bot, query)


    elif query.data == "appx_v3":
        await appx_v3_button_pressed(bot, query)


    elif query.data == "cpwl":
        await classplus_download_callback(bot, query)


    elif query.data == "pwjsontotxt":
        await pwjsontotxt_callback(bot, query)

    elif query.data == "enhanced_extractor":
        await enhanced_extractor_handler(bot, query)

    elif query.data in ["mode_auto", "mode_classplus", "mode_v2", "mode_v3"]:
        await mode_selection(bot, query)

    elif query.data in ["login_email", "login_token"]:
        await login_method(bot, query)

    elif query.data.startswith("course_"):
        await extract_course(bot, query)

    elif query.data == "enhanced_help":
        await enhanced_help_command(bot, query)

async def premium_menu_callback(client, callback_query):
    await callback_query.edit_message_reply_markup(reply_markup=premium_keyboard())

async def back_to_main_callback(client, callback_query):
    await callback_query.edit_message_reply_markup(reply_markup=main_keyboard())

async def home_callback(client, callback_query):
    await callback_query.edit_message_reply_markup(reply_markup=main_keyboard())

async def back_callback(client, callback_query):
    await callback_query.answer("You are already on the main menu.")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def check_subscription(bot, user_id, chat_id):
    try:
        user_status = await bot.get_chat_member(FORCE_SUB_CHANNEL, user_id)
        status_str = str(user_status.status)  
        logger.info(f"User {user_id} Status: {status_str}")

        if status_str in ["ChatMemberStatus.MEMBER", "ChatMemberStatus.ADMINISTRATOR", "ChatMemberStatus.OWNER"]:
            return True  

    except Exception as e:
        logger.error(f"Error checking subscription: {e}")

    return False  

pw_login_keyboard = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("📱 Mobile No.", callback_data="mobile"),
        InlineKeyboardButton("🔑 Token", callback_data="token"),
    ]
])

async def pw_options(bot, query):
    await query.message.reply_text(
        "**CHOOSE FROM BELOW **",
        reply_markup=pw_login_keyboard
    )

async def pw_mobile_login(bot, query):
    await pw_mobile(bot, query.message)  

async def pw_token_login(bot, query):
    await pw_token(bot, query.message)  

async def appx_v1_button_pressed(bot: Client, m: CallbackQuery):
    user_id = m.from_user.id
    chat_id = m.message.chat.id

    if await check_subscription(bot, user_id, chat_id):
        await m.answer()
        await api_v1(bot, m.message)
    else:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("Join Channel", url=f"https://t.me/{FORCE_SUB_CHANNEL}")]
        ])
        await m.reply_text(
                "🚫 **Oops! It seems you're not subscribed to our channel.** 😢\n"
                "✅ **Join us to unlock amazing features and updates!** 🌟\n"
                "👉 **Click the button below to subscribe and continue!** ⬇️",
                reply_markup=keyboard
            )

async def appx_v3_button_pressed(bot: Client, m: CallbackQuery):
    user_id = m.from_user.id
    chat_id = m.message.chat.id

    if await check_subscription(bot, user_id, chat_id):
        await m.answer()
        await appex_v3_txt(bot, m.message)
    else:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("Join Channel", url=f"https://t.me/{FORCE_SUB_CHANNEL}")]
        ])
        await m.reply_text(
                "🚫 **Oops! It seems you're not subscribed to our channel.** 😢\n"
                "✅ **Join us to unlock amazing features and updates!** 🌟\n"
                "👉 **Click the button below to subscribe and continue!** ⬇️",
                reply_markup=keyboard
            )

@bot.on_message(filters.command("stop"))
async def stop_all_processes(client, message):
    """Stop all processes and clear user sessions"""
    user_id = message.from_user.id
    
    # Clear all sessions for this user
    if user_id in user_sessions:
        del user_sessions[user_id]
    if user_id in user_cookies:
        del user_cookies[user_id]
    if user_id in user_waiting_otp:
        del user_waiting_otp[user_id]
    
    # Also clear from user_commands (rate limiting)
    if user_id in user_commands:
        del user_commands[user_id]
    
    await message.reply_text(
        "✅ **All processes stopped successfully!**\n\n"
        "• Cleared active sessions\n"
        "• Reset rate limiting\n" 
        "• Ready to start fresh\n\n"
        "You can now use /start to begin again.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🚀 Start Fresh", callback_data="back_to_main")],
            [InlineKeyboardButton("🔄 Clear All", callback_data="clear_session")]
        ])
    )

async def classplus_download_callback(client, callback_query):
    user_id = callback_query.from_user.id
  
    is_admin = await is_user_admin(user_id) or user_id in OWNER  
    points = get_user_points(user_id)
    #if not is_admin and points < 25:
    if not is_admin and points < 0:      
    #if not is_admin:    
        owner_username = "@helpbyvip_bot"
        
        await bot.send_message(
            callback_query.message.chat.id,
            f"🚫 **Access Denied!** ❌\n\n"
            f"**It looks like you are not authorized to use this feature.** 😔\n"
            f"👉 **For assistance, please contact:** {owner_username} 📩\n\n"
            f"👉 **For Free use just click Get 5 point link 25 point hoga auto premium add ok🔓!"
            f"**Thank you for your understanding!** 🙏"
        )
        return
    if is_admin or points >= 25:
        users_col.update_one(
            #{"user_id": user_id},
            {"user_id": user_id, "points": {"$gte": 5}},
            {"$inc": {"points": -5}}
        )   
    await classplus_download(client, callback_query.message, user_id)

async def appxwp_callback(bot, callback_query):
    user_id = callback_query.from_user.id
    is_admin = await is_user_admin(user_id) or user_id in OWNER
    

    points = get_user_points(user_id)
    #if not is_admin and points < 25:
    #if not is_admin:
    if not is_admin and points < 0:  
        owner_username = "@helpbyvip_bot"
        
        await bot.send_message(
            callback_query.message.chat.id,
            f"🚫 **Access Denied!** ❌\n\n"
            f"**It looks like you are not authorized to use this feature.** 😔\n"
            f"👉 **For assistance, please contact:** {owner_username} 📩\n\n"
            f"👉 **For Free use just click Get 5 point link 25 point hoga auto premium add ok🔓!"               
            f"**Thank you for your understanding!** 🙏"
        )
        return

    await callback_query.answer()
    await process_appxwp(bot, callback_query.message, user_id)

async def pwwp_callback(bot, callback_query):
    user_id = callback_query.from_user.id
    is_admin = await is_user_admin(user_id) or user_id in OWNER
    

    points = get_user_points(user_id)
    #if not is_admin and points < 25:
    #if not is_admin:   
    if not is_admin and points < 0:  
        owner_username = "@helpbyvip_bot"
        
        await bot.send_message(
            callback_query.message.chat.id,
            f"🚫 **Access Denied!** ❌\n\n"
            f"**It looks like you are not authorized to use this feature.** 😔\n"
            f"👉 **For assistance, please contact:** {owner_username} 📩\n\n"
            f"👉 **For Free use just click Get 5 point link 25 point hoga auto premium add ok🔓!"               
            f"**Thank you for your understanding!** 🙏"
        )
        return

    await callback_query.answer()
    await process_pwwp(bot, callback_query.message, user_id)

def convert_pw_json_to_txt(json_data, output_directory):
    created_files = []

    try:
        data = json.loads(json_data)
    except json.JSONDecodeError as e:
        logging.error(f"Invalid JSON format: {e}")
        return f"Error: Invalid JSON format: {e}"
    except Exception as e:
        logging.error(f"An error occurred while reading the JSON data: {e}")
        return f"Error: An error occurred: {e}"

    for batch_name, batch_data in data.items():
        for subject_name, subject_data in batch_data.items():
            subject_name = subject_name.replace("/", "-").replace("|", "-")
            if subject_name == "Telegram Bot":
                continue

            output_file_path = os.path.join(output_directory, f"encrypted_{subject_name}.txt")

            try:
                with open(output_file_path, 'w', encoding='utf-8') as outfile:
                    for chapter_name, chapter_data in subject_data.items():
                        for content_type in ['videos', 'notes', 'DppNotes', 'DppVideos']:
                            if content_type in chapter_data and isinstance(chapter_data[content_type], list):
                                for item in chapter_data[content_type]:
                                    if isinstance(item, str):
                                        outfile.write(f"{item}\n")
                    outfile.write("\n")

                logging.info(f"Successfully created {output_file_path}")
                created_files.append(output_file_path)
            except Exception as e:
                logging.error(f"Error writing to {output_file_path}: {e}")
                return f"Error writing to {output_file_path}: {e}"

    return created_files, batch_name

async def pwjsontotxt_callback(bot, callback_query):
    user_id = callback_query.from_user.id
    await callback_query.answer()
 
    is_admin = await is_user_admin(user_id) or user_id in OWNER
    

    points = get_user_points(user_id)
    #if not is_admin and points < 25:
    #if not is_admin:  
    if not is_admin and points < 0:    
        owner_username = "@helpbyvip_bot"
        
        await bot.send_message(
            callback_query.message.chat.id,
            f"🚫 **Access Denied!** ❌\n\n"
            f"**It looks like you are not authorized to use this feature.** 😔\n"
            f"👉 **For assistance, please contact:** {owner_username} 📩\n\n"
            f"👉 **For Free use just click Get 5 point link 25 point hoga auto premium add ok🔓!"               
            f"**Thank you for your understanding!** 🙏"
        )
        return

    THREADPOOL.submit(asyncio.run, process_pwjsontotxt(bot, callback_query.message, user_id))

async def process_pwjsontotxt(bot: Client, m: Message, user_id: int):
    logging.info(f"Processing PW request from user {user_id}")
    chat_id = m.chat.id
    editable = await m.reply_text("**Please send your JSON file as a document**")

    try:
        input_doc = await bot.listen(chat_id=chat_id, filters=filters.user(user_id) & filters.document, timeout=120)
        file_path = await bot.download_media(input_doc.document)
        logging.info(f"Downloaded file to: {file_path}")
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                json_data = f.read()
        except Exception as e:
            await editable.edit(f"**Error reading the JSON file: {e}**")
            os.remove(file_path)
            return

        await input_doc.delete(True)
        output_directory = os.path.dirname(file_path)
        created_files, batch_name = convert_pw_json_to_txt(json_data, output_directory)

        if isinstance(created_files, str):
             await editable.edit(created_files)
             return

        await editable.edit("**JSON processed successfully! Text files created**")
        logging.info(f"Sent result message to user {user_id}: Successfully processed")
        caption = f"**Batch Name : ```\n{batch_name}```**"
        for file_path in created_files:
                if "Telegram Bot.txt" in file_path:
                   continue
                try:
                    await bot.send_document(chat_id, document=file_path, caption=caption)
                except Exception as e:
                    await editable.edit(f"**Error sending file : {e}**")
                    logging.error(f"Error sending file to user {user_id}: {e}")

        os.remove(file_path)
        logging.info(f"Deleted temporary JSON file: {file_path}")

    except Exception as e:
        await editable.edit("**Timeout! You took too long to respond**")
        logging.warning(f"Timeout waiting for JSON from user {user_id}")
    except Exception as e:
        logging.exception(f"Error processing JSON from user {user_id}:")
        try:
            await editable.edit(f"**Error: {e}**")
        except:
            logging.error(f"Failed to send error message to user: {e}")
    finally:
        await editable.delete(True)
        await m.reply_text(f"**🔰Done🔰**")
        logging.info(f"Finished processing JSON from user {user_id}")

# --- Main Bot Initialization ---
async def main():
    try:
        # Migrate existing users first
        await migrate_existing_users()
        
        # Start Flask app in a separate thread for Render/Koyeb
        flask_thread = threading.Thread(target=run_flask, daemon=True)
        flask_thread.start()
        
        # Start the bot
        await bot.start()
        logging.info("Bot started successfully!")
        
        # Keep the bot running
        await asyncio.Event().wait()
    except Exception as e:
        logging.error(f"Error in main: {e}")
    finally:
        await bot.stop()
        logging.info("Bot stopped.")

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(main())
