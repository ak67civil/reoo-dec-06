from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, CallbackQuery
from concurrent.futures import ThreadPoolExecutor
import asyncio
import logging
from mmoonngg import *
from thefinalcode import *
from pw import *
from pw_ll import *
from appx_v1 import api_v1
from appx_v3 import *
from appxw import *
from config import *
from pyrogram.errors import FloodWait
import time 
from datetime import datetime
from khan import *
from classplus import *
from pyrogram.errors import UserNotParticipant
from datetime import datetime
import datetime
from pymongo import MongoClient
import threading
from flask import Flask





MONGO_URI = "mongodb+srv://power:powervip@cluster0.ncgr0eh.mongodb.net/?retryWrites=true&w=majority&appName=extractvip2" 

mongo_client = MongoClient(MONGO_URI)
db = mongo_client["secure_html_bot"]
users_col = db["users"]

DEFAULT_THUMBNAIL = "https://te.legra.ph/file/11366447de3410810a383-d29ae883f7add39f2a.jpg"
DEFAULT_THUMBNAIL2 = "https://i.postimg.cc/4N69wBLt/hat-hacker.webp"
SECRET_KEY = "hgygjugxchjhn"
CHANNEL_IDI = "@botupdatevip"
CHANNEL_ID = "@botupdatevip"
OWNER = [1112773045,7675411180]
ADMIN_IDS = [1112773045,7675411180]
log_channel_id = -1002739811467

ADMIN_IDS = [1112773045,7675411180]



FORCE_SUB_CHANNEL = FORCE_CHANNEL





ALL_USERS = set()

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


OWNER_ID = OWNER

image_list = [
    "logo.jpg",
    "logo1.jpg",
    "logo2.jpg"
]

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

        existing_admin = admins_col.find_one({"user_id": user_id})

        if existing_admin:
            admins_col.update_one({"user_id": user_id}, {"$set": {"expiry": expiry_time}})
            action = "Updated"
        else:
            admins_col.insert_one({"user_id": user_id, "expiry": expiry_time})
            action = "Added"

        user = await bot.get_users(user_id)

        success_msg = f"""✅ **ᴘʀᴇᴍɪᴜᴍ {action} ꜱᴜᴄᴄᴇꜱꜱꜰᴜʟʟʏ!**  

👤 **ᴜꜱᴇʀ:** {user.mention}  
⚡ **ᴜꜱᴇʀ ɪᴅ:** `{user_id}`  
⏰ **ᴘʀᴇᴍɪᴜᴍ ᴀᴄᴄᴇꜱꜱ:** `{time_value} {time_unit}`  

⏳ **ᴊᴏɪɴɪɴɢ ᴅᴀᴛᴇ:** `{current_time.strftime('%Y-%m-%d %H:%M:%S UTC')}`  
⌛ **ᴇxᴘɪʀʏ ᴅᴀᴛᴇ:** `{expiry_str}`  

__**Powered by ★·.·★ @botupdatevip ★·.·★**__"""

        await message.reply_text(success_msg, disable_web_page_preview=True)

        await bot.send_message(
            chat_id=user_id,
            text=f"👋 **ʜᴇʏ {user.mention},**\nᴛʜᴀɴᴋ ʏᴏᴜ ꜰᴏʀ ᴘᴜʀᴄʜᴀꜱɪɴɢ ᴘʀᴇᴍɪᴜᴍ.\n\n⏰ **ᴘʀᴇᴍɪᴜᴍ ᴀᴄᴄᴇꜱꜱ:** `{time_value} {time_unit}`\n⏳ **ᴊᴏɪɴɪɴɢ ᴅᴀᴛᴇ:** `{current_time.strftime('%Y-%m-%d %H:%M:%S UTC')}`\n⌛ **ᴇxᴘɪʀʏ ᴅᴀᴛᴇ:** `{expiry_str}`",
            disable_web_page_preview=True
        )

    except ValueError:
        await message.reply_text("❌ Invalid format! Please use: `/add <user_id> <time>`\n\n**Example:** `/add 123456789 1 day`")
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

__**Powered by ★·.·★ @botupdatevip ★·.·★**__"""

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

"""@bot.on_message(filters.command("getfree") & filters.private)
async def getfree_command(_, message):
    user_id = message.from_user.id
    current_time = datetime.datetime.utcnow()
    existing_admin = admins_col.find_one({"user_id": user_id, "expiry": {"$gt": current_time}})
    
    if existing_admin:
        await message.reply_text("You already have premium access.")
    else:
        await message.reply_text(
            "Click the button below to get 30 days of free premium access!",
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("Get Free Premium", callback_data="get_free_premium")]]
            )
        )

@bot.on_callback_query()
async def handle_callback_query(_, query):
    if query.data == "get_free_premium":
        user_id = query.from_user.id
        current_time = datetime.datetime.utcnow()
        expiry_time = current_time + datetime.timedelta(days=30)
        
        admins_col.update_one(
            {"user_id": user_id},
            {"$set": {"expiry": expiry_time}},
            upsert=True
        )
        
        await query.answer("Premium access granted!")
        await query.edit_message_text("You have claimed your free premium access!")
        
        user = await bot.get_users(user_id)
        await bot.send_message(
            chat_id=user_id,
            text=(
                f"👋 **Hey {user.mention},**\n"
                "You have been granted 30 days of free premium access.\n\n"
                f"⏳ **Joining date:** `{current_time.strftime('%Y-%m-%d %H:%M:%S UTC')}`\n"
                f"⌛ **Expiry date:** `{expiry_time.strftime('%Y-%m-%d %H:%M:%S UTC')}`"
            ),
            disable_web_page_preview=True
        )"""

@bot.on_message(filters.command("admins") & filters.user(OWNER))
async def admins_command(_, message):
    requester = message.from_user.id  
    admins_text = await fetch_admins(requester, bot)  
    await message.reply(admins_text)

@bot.on_message(filters.command("myplan"))
async def my_plan_command(_, message):
    user_id = message.from_user.id  
    plan_details = await my_plan(user_id)  
    await message.reply(plan_details)  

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



def main_keyboard():
    keyboard = [
        [InlineKeyboardButton("⚡📖 CLASSPLUS EXTRACTOR", callback_data="cpwl")],
        [InlineKeyboardButton("📱 APPX EXTRACTOR", callback_data="appxwp")],
        
        [
            InlineKeyboardButton("🔐 WITH ID PASSWORD", callback_data="premium_menu"),
            InlineKeyboardButton("📖 𝐊𝐡𝐚𝐧 𝐒𝐢𝐫 - 𝐅𝐮𝐥𝐥 𝐀𝐜𝐜𝐞𝐬𝐬 🎓", callback_data="khan"),
        ],
        
         [
            InlineKeyboardButton("🚀 TXT TO HTML", callback_data="htmllink"),
            InlineKeyboardButton("🔐 TXT TO HTML2 VIP", callback_data="htmllink2"),
        ],       
        [
            InlineKeyboardButton("🔥 GET 5 POINT Link Share", callback_data="referral_link"),
            InlineKeyboardButton("🎯 Check Your Points", callback_data="check_points")
        ], 
        
        [
            InlineKeyboardButton("👥 JOIN GROUP", url="https://t.me/+8xKDRjnMapI1ODA1"),
            InlineKeyboardButton("📩 𝐍𝐞𝐞𝐝 𝐇𝐞𝐥𝐩? 𝐂𝐨𝐧𝐭𝐚𝐜𝐭 𝐒𝐮𝐩𝐩𝐨𝐫𝐭 💬", url="https://t.me/botupdatevip")
        ] ,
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

        [
            InlineKeyboardButton("🔙 𝗕𝗮𝗰𝗸 𝘁𝗼 𝗠𝗮𝗶𝗻 ⏪", callback_data="back_to_main"),
            InlineKeyboardButton("🏠 𝗛𝗼𝗺𝗲 🏡", callback_data="home"),
        ],
    ]

    return InlineKeyboardMarkup(keyboard)

async def send_message_with_retry(chat_id, text, **kwargs):
    try:
        await bot.send_message(chat_id, text, **kwargs)
    except FloodWait as e:
        print(f"FloodWait triggered: Waiting for {e.value} seconds before retrying.")
        await asyncio.sleep(e.value)
        await bot.send_message(chat_id, text, **kwargs)

def add_user(user_id, referred_by=None):
    if not users_col.find_one({"user_id": user_id}):
        user_data = {
            "user_id": user_id,
            "points": 0,
            "referred_by": referred_by,
        }
        users_col.insert_one(user_data)
        if referred_by:
            users_col.update_one(
                {"user_id": referred_by},
                {"$inc": {"points": 5}}  # Referral reward is 2 points
            )
            # Notify the referrer
            asyncio.create_task(
                send_message_with_retry(
                    referred_by,
                    f"🎉 **Someone joined using your referral link!**\n\n"
                    "You earned **5 points**! Keep sharing your link to earn more points."
                )
            )

def get_user_points(user_id):
    user = users_col.find_one({"user_id": user_id})
    return user["points"] if user else 0

def get_referral_link(bot_username, user_id):
    return f"https://t.me/{bot_username}?start={user_id}"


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
    chat_id = m.chat.id  

    user_id = m.from_user.id
    username = m.from_user.username or "Unknown"
    #logging.info(f"Start command received from User ID: {user_id}, Username: @{username}")

    user = m.from_user
    users_col.update_one({"_id": user.id}, {"$set": {
        "first_name": user.first_name,
        "last_name": user.last_name,
        "username": user.username,
        "date": datetime.datetime.now()
    }}, upsert=True)
    
    bot_username = (await bot.get_me()).username
    user_id = m.from_user.id
    referred_by = None

    if len(m.text.split()) > 1:
        try:
            referred_by = int(m.text.split()[1])
        except ValueError:
            pass

    add_user(user_id, referred_by)

    mention = m.from_user.mention
    user_id = m.from_user.id
    username = m.from_user.username if m.from_user.username else "No Username"
    points = get_user_points(user_id)

    user_id = m.from_user.id
    id = int(m.from_user.id)
    #limited, wait_time = is_rate_limited(user_id)
    limited, wait_time = is_rate_limited(user_id)
    if limited and user_id not in AUTH_USERS and id not in OWNER_IDS :
        #is_rate_limited(user_id)
        await m.reply(f"⌛ Please Wait {wait_time} seconds before requesting another command"
                     f"📗Book reads kar itne time mera kitna use karega ")
        return 


    if await check_subscription(bot, user_id, chat_id) or points >= 25:
        await m.reply_photo(
            photo=random_image_url,
            caption=(
                "📌 **Select a Service to Begin:**\n\n"
                "╭─── 📂 **Available Services:**\n"
                "├➤ 📚 **Physics Wallah** – Access notes, videos, PDFs\n"
                "├➤ 🎬 **Classplus** – Unlock premium videos\n"
                "├➤ 📲 **AppX V2, V3** – Latest updates & resources\n"
                "├➤ 🎓 **Khan Sir** – Study materials & more\n"
                "╰➤ 🔗 **Other Resources** – Extra content\n\n"
                "🎯 **How to Use?**\n"
                "🔹 *Simply tap on a button below to get started!*\n\n"
                "📢 **Need Assistance?**\n"
                "💬 **DM Support:** [Click Here](https://t.me/botsupdatesbynaruto)\n\n"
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
            "🎁 **Click the button below to subscribe!** ⬇️",
            "📌 **25 point unlock all **\n "
            "📌 **Press pointlink after joining to explore all features!** 👇",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

@bot.on_callback_query()
async def callback_handler(bot: Client, query: CallbackQuery):
    bot_username = (await bot.get_me()).username
    user_id = query.from_user.id

    if query.data == "CLOSE":
        await query.message.delete(True)

    elif query.data == "close":
        await query.message.delete()
        try:
            await query.message.reply_to_message.delete()
        except Exception as e:
                print(f"Error deleting reply-to message: {e}") 

    elif query.data == "htmllink":
        pass
            #await htmllink(bot, query.message)      
    elif query.data == "htmllink2":
        pass
            #await htmllink2(bot, query.message) 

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
            bot_username = (await bot.get_me()).username            
            points = get_user_points(user_id)
            await send_message_with_retry(
                query.from_user.id,
                f"🎁 **Your Current Points:** {points}\n\n"
                "📢 **You need 25 points to unlock premium content.** Keep inviting your friends to earn more points.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔗 Get Your Referral Link", callback_data="referral_link")],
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
        except MessageNotModified:
            pass

    elif query.data == "BACK2":
        reply_markup = InlineKeyboardMarkup(CLPTEXT_BUTTON)
        text = START_TEXTCP
        try:
            await query.edit_message_text(
                text=text,
                reply_markup=reply_markup
            )
        except MessageNotModified:
            pass

    elif query.data == "GTOK":
        reply_markup = InlineKeyboardMarkup(CLPTOK_BUTTON)
        text = START_TEXTCP1
        try:
            await query.edit_message_text(
                text=text,
                reply_markup=reply_markup
            )
        except MessageNotModified:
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
        except MessageNotModified:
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
        except MessageNotModified:
            pass

        await get_textcp(bot, query.message)

    elif query.data == "khan":
        user_id = query.from_user.id
        chat_id = query.message.chat.id

        if await check_subscription(bot, user_id, chat_id):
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

    elif query.data == "CPTOKEN":
        ct1 = query.message.chat.id
        await classplus_txt(bot, query.message, ct1)

    elif query.data == "PWWP":
        await pwwp_callback(bot, query)

    elif query.data == "premium_menu":
        await premium_menu_callback(client, query)
    
    elif query.data == "appxwp":
        await appxwp_callback(bot, query)

    elif query.data == "back_to_main":
        await back_to_main_callback(client, query)

    elif query.data == "home":
        await home_callback(client, query)

    elif query.data == "back":
        await back_callback(client, query)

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
    global user_states
    user_states.clear()  
    await message.reply_text("❌ **All processes have been stopped!**")  

async def classplus_download_callback(client, callback_query):
    user_id = callback_query.from_user.id
    admin_ids = get_admins()
    admin_ids.append(OWNER)
    print("Admins from DB:", admin_ids)  
    points = get_user_points(user_id)
    if user_id not in admin_ids  or points <= 25:
      if user_id  in admin_ids  or points >= 25:
        pass
      else:
           try:
            user = await bot.get_users(OWNER)  
            owner_username = f"@{user.username}" if user.username else "@helpbyvip_bot"
           except Exception:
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

    await classplus_download(client, callback_query.message, user_id)

async def appxwp_callback(bot, callback_query):
    user_id = callback_query.from_user.id

    admin_ids = get_admins()
    admin_ids.append(OWNER)
    print("Admins from DB:", admin_ids)  

    points = get_user_points(user_id)
    if user_id not in admin_ids  or points <= 25:
      if user_id  in admin_ids  or points >= 25:
        pass
      else:
           try:
            user = await bot.get_users(OWNER)  
            owner_username = f"@{user.username}" if user.username else "@helpbyvip_bot"
           except Exception:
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

    admin_ids = get_admins()
    admin_ids.append(OWNER)
    print("Admins from DB:", admin_ids)  

    points = get_user_points(user_id)
    if user_id not in admin_ids  or points <= 25:
      if user_id  in admin_ids  or points >= 25:
        pass
      else:
           try:
            user = await bot.get_users(OWNER)  
            owner_username = f"@{user.username}" if user.username else "@helpbyvip_bot"
           except Exception:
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
    admin_ids = get_admins()
    admin_ids.append(OWNER)

    points = get_user_points(user_id)
    if user_id not in admin_ids  or points <= 25:
      if user_id  in admin_ids  or points >= 25:
        pass
      else:
           try:
            user = await bot.get_users(OWNER)  
            owner_username = f"@{user.username}" if user.username else "@helpbyvip_bot"
           except Exception:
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

    except ListenerTimeout:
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

bot.run()
# --- Main Bot Initialization ---
async def main():
    try:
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

