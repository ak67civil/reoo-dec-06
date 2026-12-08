import os
from pyrogram.errors.exceptions.bad_request_400 import StickerEmojiInvalid
import requests, json, subprocess, re, sys, string, random, time, datetime, logging
from subprocess import getstatusoutput
from pyrogram import Client, filters
from pyrogram.types.messages_and_media import message
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.errors import ApiCallError, FloodWait, MessageNotModified
from pyromod import listen
from pyrogram.types import User, Message
import tgcrypto
import down
from urllib import request
import glob, aiohttp, asyncio, aiofiles, shutil
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from base64 import b64encode, b64decode
from random import randint, randrange
from config import *
import uuid
import cloudscraper
import concurrent.futures
import re
import asyncio
import io
import aiohttp
import requests
import json
import random
import uuid
import time


import requests
import json
import random
import uuid
import time
import asyncio
import io
import aiohttp
import cloudscraper
import concurrent.futures
import re
from aiohttp import ClientTimeout
from asyncio import Semaphore
import backoff
import logging
from typing import List, Dict, Tuple, Any
from concurrent.futures import ThreadPoolExecutor
import subprocess
import gc
from datetime import  timedelta

import pytz
apiurl = "https://api.classplusapp.com"
s = cloudscraper.create_scraper()
india_timezone = pytz.timezone('Asia/Kolkata')

# Add these at the top level of the file
REQUEST_SEMAPHORE = Semaphore(5)
TIMEOUT = ClientTimeout(total=15)

# Format time taken
def format_time_taken(start_time: float) -> str:
    end_time = time.time()
    time_taken = end_time - start_time
    formatted_time = str(timedelta(seconds=int(time_taken)))
    return formatted_time

@backoff.on_exception(backoff.expo,
                     (aiohttp.ClientError, asyncio.TimeoutError),
                     max_tries=3,
                     max_time=30)
async def make_api_request(session, url, headers):
    async with REQUEST_SEMAPHORE:
        try:
            async with session.get(url, headers=headers, timeout=TIMEOUT) as resp:
                # Check content type before trying to parse JSON
                content_type = resp.headers.get('Content-Type', '')
                if 'application/json' not in content_type:
                    # If not JSON, return None or empty dict instead of trying to parse
                    print(f"Warning: URL {url} returned non-JSON content: {content_type}")
                    return None
                return await resp.json()
        except aiohttp.ContentTypeError as e:
            print(f"ContentTypeError for {url}: {str(e)}")
            return None
        except Exception as e:
            print(f"Error making request to {url}: {str(e)}")
            return None

class ClassPlusExtractor:
    def __init__(self, api_url):
        self.api_url = api_url
        self.token = None
        self.userid = None
        self.scraper = cloudscraper.create_scraper()

    def login(self, email, password):
        # For ClassPlus, treat email as token
        self.token = email
        return True, self.token

    def get_courses(self):
        headers = {
            'x-access-token': self.token,
            'user-agent': 'Mobile-Android',
            'app-version': '1.4.65.3',
            'api-version': '29',
            'device-id': '39F093FF35F201D9'
        }
        response = self.scraper.get(f"{self.api_url}/v2/courses?tabCategoryId=1", headers=headers)
        if response.status_code == 200:
            courses = response.json()["data"]["courses"]
            return [{'course_name': c['name'], 'id': c['id'], 'actual_price': c.get('price', 'N/A')} for c in courses]
        return []

async def process_course_contents(course_id, headers, folder_id=0, folder_path="", is_subfolder=False, format_type="normal"):
    """Fetch and process course content recursively."""
    result = []

    url = f'{apiurl}/v2/course/content/get?courseId={course_id}&folderId={folder_id}'

    try:
        async with aiohttp.ClientSession() as session:
            course_data = await make_api_request(session, url, headers)
            if not course_data or not course_data.get("data", {}).get("courseContent"):
                return result
            course_data = course_data["data"]["courseContent"]

        # Process current folder contents
        contents = [item for item in course_data if str(item['contentType']) in ("2", "3")]
        folders = [item for item in course_data if str(item['contentType']) == "1"]

        # Process contents with folder path prefix
        if contents:
            for item in contents:
                content_type = str(item['contentType'])
                sub_name = item['name'].strip()
                content_hash_id = item.get("contentHashId", "")
                url = item.get("url", "")
                
                # Skip if name is empty
                if not sub_name:
                    continue
                
                # ALWAYS use normal URL format
                final_url = ""
                skip_content = False
                
                if content_type == "2":  # Video content
                    # Always use direct URL if available
                    if url:
                        final_url = url
                    elif content_hash_id:
                        # Fallback to contentHashId if no direct URL
                        final_url = f"https://media-cdn.classplusapp.com/contentId={content_hash_id}.m3u8"
                    else:
                        skip_content = True
                        
                elif content_type == "3":  # PDF content
                    # For PDFs, get PDF URL
                    pdf_url = await get_pdf_url(item, headers)
                    if pdf_url:
                        final_url = pdf_url
                    elif url:
                        final_url = url
                    elif content_hash_id:
                        # Try to construct PDF URL from contentHashId
                        final_url = f"https://cdn.classplusapp.com/{content_hash_id}.pdf"
                    else:
                        skip_content = True
                
                if skip_content or not final_url:
                    # Skip this content if no URL found
                    print(f"Skipping content '{sub_name}' - no URL found")
                    continue
                
                # Clean folder path
                if folder_path:
                    folder_path = folder_path.replace("//", "/").replace("  ", " ").strip()
                    result.append(f"[ {folder_path} ] {sub_name}: {final_url}\n")
                else:
                    result.append(f"{sub_name}: {final_url}\n")

        # Process subfolders recursively
        if folders:
            tasks = []
            for folder in folders:
                sub_id = folder['id']
                sub_name = folder['name'].strip()
                
                # Skip if folder name is empty
                if not sub_name:
                    continue
                
                new_folder_path = f"{folder_path}/{sub_name}" if folder_path else sub_name
                tasks.append(process_course_contents(
                    course_id, headers, sub_id, new_folder_path, is_subfolder=True, format_type=format_type
                ))

            try:
                folder_results = await asyncio.gather(*tasks, return_exceptions=True)
                for sub_content in folder_results:
                    if isinstance(sub_content, list) and sub_content:
                        result.extend(sub_content)
            except Exception as e:
                print(f"Error processing folders: {str(e)}")

    except Exception as e:
        print(f"Error processing folder {folder_path}: {str(e)}")
    
    return result
    
async def get_pdf_url(item, headers):
    """Get PDF URL from item data with error handling."""
    try:
        # First, check if URL is directly available in the item
        if item.get('url'):
            url = item['url']
            if url.startswith('http'):
                return url
            elif url.startswith('//'):
                return f"https:{url}"
            else:
                return f"https://cdn.classplusapp.com/{url}" if not url.startswith('/') else f"https://cdn.classplusapp.com{url}"
        
        # Check other common fields
        possible_url_fields = ['fileUrl', 'downloadUrl', 'contentUrl', 'pdfUrl']
        for field in possible_url_fields:
            if field in item and item[field]:
                url = item[field]
                if url.startswith('http'):
                    return url
                elif url.startswith('//'):
                    return f"https:{url}"
                else:
                    return f"https://cdn.classplusapp.com/{url}" if not url.startswith('/') else f"https://cdn.classplusapp.com{url}"
        
        # If we have contentHashId, try to construct URL
        if item.get('contentHashId'):
            content_hash_id = item['contentHashId']
            # Try different URL patterns for PDFs
            possible_patterns = [
                f"https://cdn.classplusapp.com/{content_hash_id}.pdf",
                f"https://media-cdn.classplusapp.com/contentId={content_hash_id}.pdf",
                f"https://api.classplusapp.com/v2/course/content/download/{content_hash_id}"
            ]
            
            for url_pattern in possible_patterns:
                try:
                    # Quick check if URL might be valid
                    if "cdn.classplusapp.com" in url_pattern or "media-cdn.classplusapp.com" in url_pattern:
                        return url_pattern
                except:
                    continue
        
        # If nothing works, try to get content details directly
        if item.get('id'):
            content_id = item['id']
            # Try to get content details from the main course content endpoint
            try:
                async with aiohttp.ClientSession() as session:
                    # Use the main course content endpoint with proper headers
                    url = f"{apiurl}/v2/course/content/get"
                    params = {'courseId': '0', 'folderId': '0'}  # These might need to be actual values
                    
                    # First try without content-specific endpoint
                    return None  # If we can't get a specific URL, return None
                    
            except Exception as e:
                print(f"Error getting PDF details for content {content_id}: {str(e)}")
                return None
        
        return None
        
    except Exception as e:
        print(f"Error in get_pdf_url: {str(e)}")
        return None
    
async def fetch_live_videos(course_id, headers):
    """Fetch live videos from the API."""
    outputs = []

    try:
        async with aiohttp.ClientSession() as session:
            url = f"{apiurl}/v2/course/live/list/videos?type=2&entityId={course_id}&limit=9999&offset=0"
            j = await make_api_request(session, url, headers)

            if "data" in j and "list" in j["data"] and j["data"]["list"]:
                outputs.append("\n[[ LIVE CLASSES ]]\n")
                for video in j["data"]["list"]:
                    name = video.get("name", "Unknown Video")
                    video_url = video.get("url", "")
                    
                    # If URL is available, use it directly
                    if video_url:
                        outputs.append(f"{name}: {video_url}\n")
                    # If no URL but has contentHashId, use the contentId format
                    elif video.get("contentHashId"):
                        content_hash_id = video["contentHashId"]
                        formatted_url = f"https://media-cdn.classplusapp.com/contentId={content_hash_id}.m3u8"
                        outputs.append(f"{name}: {formatted_url}\n")
                    else:
                        # Try other possible URL fields
                        possible_url_fields = ['videoUrl', 'contentUrl', 'streamUrl', 'playbackUrl']
                        for field in possible_url_fields:
                            if field in video and video[field]:
                                url = video[field]
                                outputs.append(f"{name}: {url}\n")
                                break
                outputs.append("\n")
    except Exception as e:
        print(f"Error fetching live videos: {str(e)}")

    return outputs

async def extract_classplus(extractor, selected_course, sign):
    course_id = selected_course['id']
    course_name = selected_course['course_name']

    headers = {
        'x-access-token': extractor.token,
        'user-agent': 'Mobile-Android',
        'app-version': '1.4.65.3',
        'api-version': '29',
        'device-id': '39F093FF35F201D9'
    }

    # Get course details
    async with aiohttp.ClientSession() as session:
        course_url = f"{apiurl}/v2/course/details/{course_id}"
        try:
            async with session.get(course_url, headers=headers) as response:
                if response.status == 200:
                    course_data = await response.json()
                    course = course_data.get('data', {})
                else:
                    course = {}
        except Exception as e:
            print(f"Error getting course details: {e}")
            course = {}

    # Extract content
    extracted_data, live_videos = await asyncio.gather(
        process_course_contents(course_id, headers),
        fetch_live_videos(course_id, headers)
    )

    # Combine all content
    extracted_data.extend(live_videos)

    # Count different types of content
    drm_count = sum(1 for line in extracted_data if "playlist.m3u8" in line)
    non_drm_count = sum(1 for line in extracted_data if ".m3u8" in line and "playlist.m3u8" not in line)
    pdf_count = sum(1 for line in extracted_data if line.lower().endswith('.pdf\n'))
    image_count = sum(1 for line in extracted_data if any(line.lower().endswith(ext) for ext in ['.jpg\n', '.jpeg\n', '.png\n', '.gif\n']))
    total_videos = drm_count + non_drm_count
    total_pdfs = pdf_count

    # Create content with header
    content = f"COURSE: {course_name}\n\n"
    for line in extracted_data:
        content += line

    # Return only ONE format (normal URLs only)
    return content, total_videos, total_pdfs, course

channel_id = LOGS_CHANNEL                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 #_sCAmmer*$^
PREMIUM_LOGS = LOGS_CHANNEL 

device_id = str(uuid.uuid4()).replace('-', '')
headerscpnot = {
    "Accept": "application/json, text/plain, */*",
    "region": "IN",
    "accept-language": "en",
    "Content-Type": "application/json;charset=utf-8",
    "Api-Version": "51",
    "device-id": device_id
            }
headerscp = {
           'api-version':'18',
           'app-version':'1.4.73.2',
           'build-number':'35',
           'connection':'Keep-Alive',
           'content-type':'application/json',
           'device-details':'Xiaomi_Redmi 7_SDK-32',
           'host':'api.classplusapp.com',
           'device-id': 'c28d3cb16bbdac01',
           'region': 'IN',
           'user-agent': 'Mobile-Android',
           'x-chrome-version':'112.0.5615.136',
           'x-webview-version':'112.0.5615.136', }            

def parsename(name: str):
    name_r = name.replace("||", "_").replace("/", "_").replace(":", "-").replace("|", "_").replace('"', '_').replace(';', '_').strip()
    return name_r

apiurl = "https://api.classplusapp.com"
s = cloudscraper.create_scraper() 


async def get_cp_token(bot: Client, message, ct1):
    # Step 1: Ask for details
    details = await bot.ask(message.chat.id, "<blockquote>**Send Login Token or Send ORG_CODE & Mobile like this : \n ORG_CODE*Mobile**</blockquote>")
    raw_text = details.text
    user_input = details.text.strip()


    if "*" in user_input:
        try:
            org_code, mobile = user_input.split("*")
            
            device_id = str(uuid.uuid4()).replace('-', '')
            headers = {
    "Accept": "application/json, text/plain, */*",
    "region": "IN",
    "accept-language": "en",
    "Content-Type": "application/json;charset=utf-8",
    "Api-Version": "51",
    "device-id": device_id
            }
            
            # Step 2: Fetch Organization Details
            org_response = s.get(f"{apiurl}/v2/orgs/{org_code}", headers=headers).json()
            org_id = org_response["data"]["orgId"]
            org_name = org_response["data"]["orgName"]

            # Step 3: Generate OTP
            otp_payload = {
                'countryExt': '91',
                'orgCode': org_name,
                'viaSms': '1',
                'mobile': mobile,
                'orgId': org_id,
                'otpCount': 0
            }
             
            otp_response = s.post(f"{apiurl}/v2/otp/generate", json=otp_payload, headers=headers)
            print(otp_response)

            if otp_response.status_code == 200:
                otp_data = otp_response.json()
                session_id = otp_data['data']['sessionId']
                print(session_id)

                # Step 4: Ask for OTP
                user_otp = await bot.ask(message.chat.id, "<blockquote> OTP sent to your mobile. Please reply with the OTP </blockquote>", timeout=300)

                if user_otp.text.isdigit():
                    otp = user_otp.text.strip()
                    print(otp)

                    # Step 5: Verify OTP
                    fingerprint_id = str(uuid.uuid4()).replace('-', '')
                    verify_payload = {
                        "otp": otp,
                        "countryExt": "91",
                        "sessionId": session_id,
                        "orgId": org_id,
                        "fingerprintId": fingerprint_id,
                        "mobile": mobile
                    }
                    
                    verify_response = s.post(f"{apiurl}/v2/users/verify", json=verify_payload, headers=headers)
                    

                    if verify_response.status_code == 200:
                        verify_data = verify_response.json()

                        if verify_data['status'] == 'success':
                            # OTP Verified - Proceed with Login
                            token = verify_data['data']['token']
                            s.headers['x-access-token'] = token
                            await message.reply_text(f"<blockquote> Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            await bot.send_message(PREMIUM_LOGS, f"<blockquote>Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            

                            headers = {
                                 'x-access-token': token,
                                 'user-agent': 'Mobile-Android',
                                 'app-version': '1.4.65.3',
                                 'api-version': '29',
                                 'device-id': '39F093FF35F201D9'
                             }
                            response = s.get(f"{apiurl}/v2/courses?tabCategoryId=1", headers=headers)  # Corrected indentation here
                            if response.status_code == 200:
                                courses = response.json()["data"]["courses"]
                                s.session_data = {"token": token, "courses": {course["id"]: course["name"] for course in courses}}
                                await fetch_batches(bot, message, org_name)
                            else:
                                await message.reply("NO BATCH FOUND ")


                    elif verify_response.status_code == 201:
                        email = str(uuid.uuid4()).replace('-', '') + "@gmail.com"
                        abcdefg_payload = {
                            "contact": {
                                "email": email,
                                "countryExt": "91",
                                "mobile": mobile
                            },
                            "fingerprintId": fingerprint_id,
                            "name": "name",
                            "orgId": org_id,
                            "orgName": org_name,
                            "otp": otp,
                            "sessionId": session_id,
                            "type": 1,
                            "viaEmail": 0,
                            "viaSms": 1
                        }
    
                        abcdefg_response = s.post("https://api.classplusapp.com/v2/users/register", json=abcdefg_payload, headers=headers)
                        

                        if abcdefg_response.status_code == 200:
                            abcdefg_data = abcdefg_response.json()
                            token = abcdefg_data['data']['token']
                            s.headers['x-access-token'] = token
                        
                            await message.reply_text(f"<blockquote> Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            await bot.send_message(PREMIUM_LOGS, f"<blockquote>Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                    
                    elif verify_response.status_code == 409:

                        email = str(uuid.uuid4()).replace('-', '') + "@gmail.com"
                        abcdefg_payload = {
                            "contact": {
                                "email": email,
                                "countryExt": "91",
                                "mobile": mobile
                            },
                            "fingerprintId": fingerprint_id,
                            "name": "name",
                            "orgId": org_id,
                            "orgName": org_name,
                            "otp": otp,
                            "sessionId": session_id,
                            "type": 1,
                            "viaEmail": 0,
                            "viaSms": 1
                        }
    
                        abcdefg_response = s.post("https://api.classplusapp.com/v2/users/register", json=abcdefg_payload, headers=headers)
                        
                        

                        if abcdefg_response.status_code == 200:
                            abcdefg_data = abcdefg_response.json()
                            token = abcdefg_data['data']['token']
                            s.headers['x-access-token'] = token
                        
                            await message.reply_text(f"<blockquote> Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            await bot.send_message(PREMIUM_LOGS, f"<blockquote>Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            

                            headers = {
                                 'x-access-token': token,
                                 'user-agent': 'Mobile-Android',
                                 'app-version': '1.4.65.3',
                                 'api-version': '29',
                                 'device-id': '39F093FF35F201D9'
                             }
                            response = s.get(f"{apiurl}/v2/courses?tabCategoryId=1", headers=headers)  # Corrected indentation here
                            if response.status_code == 200:
                                courses = response.json()["data"]["courses"]
                                s.session_data = {"token": token, "courses": {course["id"]: course["name"] for course in courses}}
                                await fetch_batches(bot, message, org_name)
                            
                            else:
                                await message.reply("Failed to verify OTP. Please try again.")
                        else:
                            await message.reply("NO BATCH FOUND OR ENTERED OTP IS NOT CORRECT .")
                    else:
                        email = str(uuid.uuid4()).replace('-', '') + "@gmail.com"
                        abcdefg_payload = {
                            "contact": {
                                "email": email,
                                "countryExt": "91",
                                "mobile": mobile
                            },
                            "fingerprintId": fingerprint_id,
                            "name": "name",
                            "orgId": org_id,
                            "orgName": org_name,
                            "otp": otp,
                            "sessionId": session_id,
                            "type": 1,
                            "viaEmail": 0,
                            "viaSms": 1
                        }
    
                        abcdefg_response = s.post("https://api.classplusapp.com/v2/users/register", json=abcdefg_payload, headers=headers)
                        
                        

                        if abcdefg_response.status_code == 200:
                            abcdefg_data = abcdefg_response.json()
                            token = abcdefg_data['data']['token']
                            s.headers['x-access-token'] = token
                        
                            await message.reply_text(f"<blockquote> Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            await bot.send_message(PREMIUM_LOGS, f"<blockquote>Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            

                            headers = {
                                 'x-access-token': token,
                                 'user-agent': 'Mobile-Android',
                                 'app-version': '1.4.65.3',
                                 'api-version': '29',
                                 'device-id': '39F093FF35F201D9'
                             }
                            response = s.get(f"{apiurl}/v2/courses?tabCategoryId=1", headers=headers)  # Corrected indentation here
                            if response.status_code == 200:
                                courses = response.json()["data"]["courses"]
                                s.session_data = {"token": token, "courses": {course["id"]: course["name"] for course in courses}}
                                await fetch_batches(bot, message, org_name)
                            else:
                                await message.reply("NO BATCH FOUND ")
                        else:
                            await message.reply("wrong OTP ")
                else:
                    await message.reply("Failed to generate OTP. Please check your details and try again.")

        except Exception as e:
            await message.reply(f"Error: {str(e)}")

    elif len(user_input) > 20:
        a = f"CLASSPLUS LOGIN SUCCESSFUL FOR\n\n<blockquote>`{user_input}`</blockquote>"
        await bot.send_message(PREMIUM_LOGS,text=f"**user: tg://openmessage?user_id={ct1}\n{raw_text}\n ✅**\n**Token :-**\n{a}")
        #await bot.send_message(PREMIUM_LOGS, a)
 






#@app.on_message(filters.command(["cp"]))
#async def get_cp_token(bot: Client, m: Message, otm, ct1):
async def classplus_txt(bot: Client, message, ct1):
    # Step 1: Ask for details
    details = await bot.ask(message.chat.id, "<blockquote>**Send Login Token or Send ORG_CODE & Mobile like this : \n ORG_CODE*Mobile**</blockquote>")
    raw_text = details.text 
    user_input = details.text.strip()


    if "*" in user_input:
        try:
            org_code, mobile = user_input.split("*")
            
            device_id = str(uuid.uuid4()).replace('-', '')
            headers = {
    "Accept": "application/json, text/plain, */*",
    "region": "IN",
    "accept-language": "en",
    "Content-Type": "application/json;charset=utf-8",
    "Api-Version": "51",
    "device-id": device_id
            }
            
            # Step 2: Fetch Organization Details
            org_response = s.get(f"{apiurl}/v2/orgs/{org_code}", headers=headers).json()
            org_id = org_response["data"]["orgId"]
            org_name = org_response["data"]["orgName"]

            # Step 3: Generate OTP
            otp_payload = {
                'countryExt': '91',
                'orgCode': org_name,
                'viaSms': '1',
                'mobile': mobile,
                'orgId': org_id,
                'otpCount': 0
            }
             
            otp_response = s.post(f"{apiurl}/v2/otp/generate", json=otp_payload, headers=headers)
            print(otp_response)

            if otp_response.status_code == 200:
                otp_data = otp_response.json()
                session_id = otp_data['data']['sessionId']
                print(session_id)

                # Step 4: Ask for OTP
                user_otp = await bot.ask(message.chat.id, "<blockquote> OTP sent to your mobile. Please reply with the OTP </blockquote>", timeout=300)

                if user_otp.text.isdigit():
                    otp = user_otp.text.strip()
                    print(otp)

                    # Step 5: Verify OTP
                    fingerprint_id = str(uuid.uuid4()).replace('-', '')
                    verify_payload = {
                        "otp": otp,
                        "countryExt": "91",
                        "sessionId": session_id,
                        "orgId": org_id,
                        "fingerprintId": fingerprint_id,
                        "mobile": mobile
                    }
                    
                    verify_response = s.post(f"{apiurl}/v2/users/verify", json=verify_payload, headers=headers)
                    

                    if verify_response.status_code == 200:
                        verify_data = verify_response.json()

                        if verify_data['status'] == 'success':
                            # OTP Verified - Proceed with Login
                            token = verify_data['data']['token']
                            s.headers['x-access-token'] = token
                            await message.reply_text(f"<blockquote> Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            await bot.send_message(PREMIUM_LOGS, f"<blockquote>Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            

                            headers = {
                                 'x-access-token': token,
                                 'user-agent': 'Mobile-Android',
                                 'app-version': '1.4.65.3',
                                 'api-version': '29',
                                 'device-id': '39F093FF35F201D9'
                             }
                            response = s.get(f"{apiurl}/v2/courses?tabCategoryId=1", headers=headers)  # Corrected indentation here
                            if response.status_code == 200:
                                courses = response.json()["data"]["courses"]
                                s.session_data = {"token": token, "courses": {course["id"]: course["name"] for course in courses}}
                                await fetch_batches(bot, message, org_name)
                            else:
                                await message.reply("NO BATCH FOUND ")


                    elif verify_response.status_code == 201:
                        email = str(uuid.uuid4()).replace('-', '') + "@gmail.com"
                        abcdefg_payload = {
                            "contact": {
                                "email": email,
                                "countryExt": "91",
                                "mobile": mobile
                            },
                            "fingerprintId": fingerprint_id,
                            "name": "name",
                            "orgId": org_id,
                            "orgName": org_name,
                            "otp": otp,
                            "sessionId": session_id,
                            "type": 1,
                            "viaEmail": 0,
                            "viaSms": 1
                        }
    
                        abcdefg_response = s.post("https://api.classplusapp.com/v2/users/register", json=abcdefg_payload, headers=headers)
                        

                        if abcdefg_response.status_code == 200:
                            abcdefg_data = abcdefg_response.json()
                            token = abcdefg_data['data']['token']
                            s.headers['x-access-token'] = token
                        
                            await message.reply_text(f"<blockquote> Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            await bot.send_message(PREMIUM_LOGS, f"<blockquote>Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                    
                    elif verify_response.status_code == 409:

                        email = str(uuid.uuid4()).replace('-', '') + "@gmail.com"
                        abcdefg_payload = {
                            "contact": {
                                "email": email,
                                "countryExt": "91",
                                "mobile": mobile
                            },
                            "fingerprintId": fingerprint_id,
                            "name": "name",
                            "orgId": org_id,
                            "orgName": org_name,
                            "otp": otp,
                            "sessionId": session_id,
                            "type": 1,
                            "viaEmail": 0,
                            "viaSms": 1
                        }
    
                        abcdefg_response = s.post("https://api.classplusapp.com/v2/users/register", json=abcdefg_payload, headers=headers)
                        
                        

                        if abcdefg_response.status_code == 200:
                            abcdefg_data = abcdefg_response.json()
                            token = abcdefg_data['data']['token']
                            s.headers['x-access-token'] = token
                        
                            await message.reply_text(f"<blockquote> Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            await bot.send_message(PREMIUM_LOGS, f"<blockquote>Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            

                            headers = {
                                 'x-access-token': token,
                                 'user-agent': 'Mobile-Android',
                                 'app-version': '1.4.65.3',
                                 'api-version': '29',
                                 'device-id': '39F093FF35F201D9'
                             }
                            response = s.get(f"{apiurl}/v2/courses?tabCategoryId=1", headers=headers)  # Corrected indentation here
                            if response.status_code == 200:
                                courses = response.json()["data"]["courses"]
                                s.session_data = {"token": token, "courses": {course["id"]: course["name"] for course in courses}}
                                await fetch_batches(bot, message, org_name)
                            
                            else:
                                await message.reply("Failed to verify OTP. Please try again.")
                        else:
                            await message.reply("NO BATCH FOUND OR ENTERED OTP IS NOT CORRECT .")
                    else:
                        email = str(uuid.uuid4()).replace('-', '') + "@gmail.com"
                        abcdefg_payload = {
                            "contact": {
                                "email": email,
                                "countryExt": "91",
                                "mobile": mobile
                            },
                            "fingerprintId": fingerprint_id,
                            "name": "name",
                            "orgId": org_id,
                            "orgName": org_name,
                            "otp": otp,
                            "sessionId": session_id,
                            "type": 1,
                            "viaEmail": 0,
                            "viaSms": 1
                        }
    
                        abcdefg_response = s.post("https://api.classplusapp.com/v2/users/register", json=abcdefg_payload, headers=headers)
                        
                        

                        if abcdefg_response.status_code == 200:
                            abcdefg_data = abcdefg_response.json()
                            token = abcdefg_data['data']['token']
                            s.headers['x-access-token'] = token
                        
                            await message.reply_text(f"<blockquote> Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            await bot.send_message(PREMIUM_LOGS, f"<blockquote>Login successful! Your access token for future use:\n\n`{token}` </blockquote>")
                            

                            headers = {
                                 'x-access-token': token,
                                 'user-agent': 'Mobile-Android',
                                 'app-version': '1.4.65.3',
                                 'api-version': '29',
                                 'device-id': '39F093FF35F201D9'
                             }
                            response = s.get(f"{apiurl}/v2/courses?tabCategoryId=1", headers=headers)  # Corrected indentation here
                            if response.status_code == 200:
                                courses = response.json()["data"]["courses"]
                                s.session_data = {"token": token, "courses": {course["id"]: course["name"] for course in courses}}
                                await fetch_batches(bot, message, org_name)
                            else:
                                await message.reply("NO BATCH FOUND ")
                        else:
                            await message.reply("wrong OTP ")
                else:
                    await message.reply("Failed to generate OTP. Please check your details and try again.")

        except Exception as e:
            await message.reply(f"Error: {str(e)}")

    elif len(user_input) > 20:

        a = f"CLASSPLUS LOGIN SUCCESSFUL FOR\n\n<blockquote>`{user_input}`</blockquote>"
        await bot.send_message(PREMIUM_LOGS,text=f"**user: tg://openmessage?user_id={ct1}\n{raw_text}\n ✅**\n**Token :-**\n{a}")
        #await bot.send_message(PREMIUM_LOGS, a)

        headers = {
            'x-access-token': user_input,
            'user-agent': 'Mobile-Android',
            'app-version': '1.4.65.3',
            'api-version': '29',
            'device-id': '39F093FF35F201D9'
        }
        response = s.get(f"{apiurl}/v2/courses?tabCategoryId=1", headers=headers)
        if response.status_code == 200:
            courses = response.json()["data"]["courses"]
    
            s.session_data = {
                "token": user_input,
                "courses": {course["id"]: course["name"] for course in courses}
            }

            org_name = None

            for course in courses:
                shareable_link = course["shareableLink"]
    
                if "courses.store" in shareable_link:
  
                    new_data = shareable_link.split('.')[0].split('//')[-1]
                    org_response = s.get(f"https://api.classplusapp.com/v2/orgs/{new_data}", headers=headers)
        
                    if org_response.status_code == 200:
                        org_data = org_response.json().get("data", {})
                        org_id = org_data.get("orgId")
                        org_name = org_data.get("orgName")
                else:
                    org_name = shareable_link.split('//')[1].split('.')[1]

                print(f"Org Name: {org_name}")

            await fetch_batches(bot, message, org_name)
        else:
            await message.reply("Invalid token. Please try again.")
    else:
        await message.reply("Invalid input. Please send details in the correct format.")



async def fetch_batches(bot, message, org_name):
    session_data = s.session_data
    
    if "courses" in session_data:
        courses = session_data["courses"]
        
        
      
        text = "Available batches:\n\n"
        course_list = []
        for idx, (course_id, course_name) in enumerate(courses.items(), start=1):
            text += f"{idx}. {course_name}\n"
            course_list.append((idx, course_id, course_name))
        
        mo = (f"<blockquote>{text}</blockquote>") 
        await bot.send_message(PREMIUM_LOGS, mo)
        selected_index = await bot.ask(message.chat.id, f"<blockquote>{text}\nReply with the index number of the batch to extract.</blockquote>", timeout=180)
        
        
        if selected_index.text.isdigit():
            selected_idx = int(selected_index.text.strip())
            
            if 1 <= selected_idx <= len(course_list):
                selected_course_id = course_list[selected_idx - 1][1]
                selected_course_name = course_list[selected_idx - 1][2]
                
                await bot.send_message(message.chat.id, f"<blockquote>Extracting batch: {selected_course_name} (ID: {selected_course_id})...</blockquote>")
                await extract_batch(app, message, org_name, selected_course_id)
            else:
                await bot.send_message(message.chat.id, "Invalid index number. Please try again.")
                  
        else:
            await bot.send_message(message.chat.id, "Invalid input. Please reply with a valid index number.")
              
    else:
        await bot.send_message(message.chat.id, "No batches available. Please check your credentials.")


async def extract_batch(bot, message, org_name, batch_id):
    session_data = s.session_data
    
    if "token" in session_data:
        batch_name = session_data["courses"][batch_id]
        headers = {
            'x-access-token': session_data["token"],
            'user-agent': 'Mobile-Android',
            'app-version': '1.4.65.3',
            'api-version': '29',
            'device-id': '39F093FF35F201D9'
        }

# inside your extract_batch function, only replacing process_course_contents

        async def process_course_contents(course_id, folder_id=0, folder_path=""):
            """Fetch and process course content recursively."""
            result = []
            url = f'{apiurl}/v2/course/content/get?courseId={course_id}&folderId={folder_id}'

            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers) as resp:
                    course_data = await resp.json()
                    course_data = course_data["data"]["courseContent"]
                    
            tasks = []
            for item in course_data:
                content_type = str(item['contentType'])
                sub_id = item['id']
                sub_name = item['name']

                if content_type in ("2", "3"):  # Video or PDF
                    url = item["url"]
                    full_name = f"{folder_path}{sub_name}: {url}\n"
                    result.append(full_name)
                elif content_type == "1":  # Folder
                 new_folder_path = f"{folder_path}{sub_name} - "
                 tasks.append(process_course_contents(course_id, sub_id, new_folder_path))

            sub_contents = await asyncio.gather(*tasks)
            for sub_content in sub_contents:
                result.extend(sub_content)

            return result

        async def fetch_live_videos(course_id):
            """Fetch live videos from the API."""
            outputs = []
            async with aiohttp.ClientSession() as session:
                try:
                    url = f"{apiurl}/v2/course/live/list/videos?type=2&entityId={course_id}&limit=9999&offset=0"
                    async with session.get(url, headers=headers) as response:
                        j = await response.json()
                        if "data" in j and "list" in j["data"]:
                            for video in j["data"]["list"]:
                                name = video.get("name", "Unknown Video")
                                video_url = video.get("url", "")
                                if video_url:
                                    outputs.append(f"{name}: {video_url}\n")
                except Exception as e:
                    print(f"Error fetching live videos: {e}")

            return outputs

        async def write_to_file(extracted_data):
            """Write data to a text file asynchronously."""
            # Define characters to remove and replace
            invalid_chars = '\t:/+#|@*.'
            # Create a clean filename by removing invalid characters and replacing underscore with space
            clean_name = ''.join(char for char in batch_name if char not in invalid_chars)
            clean_name = clean_name.replace('_', ' ')
            file_path = f"{clean_name}.txt"
            
            with open(file_path, "w", encoding='utf-8') as file:
                file.write(''.join(extracted_data))  
            return file_path

        extracted_data, live_videos = await asyncio.gather(
            process_course_contents(batch_id),
            fetch_live_videos(batch_id)
        )

        extracted_data.extend(live_videos)

        file_path = await write_to_file(extracted_data)

        
        c_text = f"App Name : {org_name}\n\nBATCH NAME : {batch_name}"

        await bot.send_document(message.chat.id, file_path, caption=c_text)
        await bot.send_document(PREMIUM_LOGS, file_path, caption=c_text)

        os.remove(file_path)


async def get_textcp(bot: Client, m: Message, ct2):
    editable = await bot.send_message(ct2,f"Now, Send **Token**")
    input: Message = await bot.listen(editable.chat.id) 
    raw_text2 = input.text
    tokk = raw_text2
    print(tokk)
    await input.delete(True)
    headers = {"X-Access-Token": f"{tokk}",
            "User-Agent": "Mobile-Android",
            "Api-Version": "51"}
    try:
       bat = down.get_batch(tokk)
       print(bat)
       if '✳️' in bat:
          FFF = "**CourseID ✳️ CourseName**"
          editable1 = await editable.edit(f"**Your Purchased Courses :-\n{FFF}\n\n**{bat}**\n\n**Send CourseId : **")
       elif len(bat)<5:
          await editable.edit(f"`No Courses Found` ❌")
          return
       else:
          await editable.edit(f"Error ❌\n**Reason : **`{bat}`")
          return
       try:
          input2: Message = await bot.listen(editable.chat.id)
          batchids = input2.text
          await input2.delete(True)
          xv = batchids.split(',')
          for y in range(0, len(xv)):
              cid = xv[y]
              rt = requests.get(f"https://api.classplusapp.com/v2/course/{cid}", headers=headers).json()
              mdh = rt['message']
              if rt['status'] == 'success':
                 rtt = rt['data']['course']
                 bname, thumb = rtt['details']['name'], rtt['details']['imageUrl']
                 resources = rtt['resources']
                 files, videos = resources['files'], resources['videos']
                 await editable.edit(f"**Geneterating Txt For :\n\nBatch : `{cid}` - {bname}\n\nFiles : `{files}` 📂  |  Videos : `{videos}` 🎬\n\nThumbnail :** `{thumb}`")
              else:
                 await editable.edit(f"Error ❌\n**Reason : **`{mdh}`")
                 return
              try:
                 bnm = bname.replace(":","-").replace("/","_")
                 filename = f"{cid} - {bnm}.txt"
                 capt = f"Batch ID - {cid}"
                 params = {'courseId': cid,'folderId': '0'}                 
                 resa = requests.get('https://api.classplusapp.com/v2/course/content/get', params=params, headers=headers).json()
                 rmsg = resa['message']
                 if resa['status'] == 'success':
                    try:
                       rc = resa['data']['courseContent']
                       df = ""
                       for rc in rc:
                           ct = rc['contentType']
                           nm = str(rc['name']).replace("/","-").replace(":","-")
                           if ct == 1:
                              try:
                                 lnk2, ccid2 = str(rc['id']), str(rc['contentCourseId'])
                                 df += down.get_folder_content(tokk,ccid2,cid,lnk2)
                              except Exception as e:
                                 continue
                           else:
                              try:
                                 ln = str(rc['url'])
                                 nn = f"{nm}:{ln}\n"
                                 df += nn
                              except Exception as e:
                                 continue
                    except Exception as e:
                      continue
                 else:
                    await editable.edit(f"Error ❌\n**Reason : **`{rmsg}`")
                    return
                 try:
                    if len(df)>0:
                        with open(f"{filename}",'wt') as f:
                            f.write(df)
                        time.sleep(1)
                        caption = (
                              f"📌 Batch Details:\n"
                              f"┌───📚 Batch: {bname}\n"
                              f"└──────────────────────────\n\n"
                              f"📂 Batch Info:\n"
                              f"┌───📲 Application: CLass Plus\n"
                              f"└──────────────────────────\n\n"
                              f"📂 Content Overview:\n"
                              f"┌───🔗 Total Links: {videos + files}\n"
                              f"│    ├ 🎥 Videos: {videos} 📹\n"
                              f"│    └ 📄 PDFs: {files} ❌\n"
                              f"└──────────────────────────\n\n"
                              f"🔒 Security Notice:\n"
                              f"┌───🔹 All URLs are encrypted. 🔑\n"
                              f"│    🔹 Use our bot to upload. 🤖\n"
                              f"└──────────────────────────"
                           )
                        caption2 = (
                              f"📌 Batch Details:\n"
                              f"┌───📚 Batch: {bname}\n"
                              f"└──────────────────────────\n\n"
                              f"📂 Batch Info:\n"
                              f"┌───📲 Application: CLass Plus\n"
                              f"└──────────────────────────\n\n"
                              f"📂 Content Overview:\n"
                              f"┌───🔗 Total Links: {videos + files}\n"
                              f"│    ├ 🎥 Videos: {videos} 📹\n"
                              f"│    └ 📄 PDFs: {files} ❌\n"
                              f"└──────────────────────────\n\n"
                              f"🔒 Security Notice:\n"
                              f"┌───🔹 All URLs are encrypted. 🔑\n"
                              f"│    🔹 Use our bot to upload. 🤖\n"
                              f"└──────────────────────────"
                           )
                        await bot.send_document(ct2,filename,caption=caption)
                        await bot.send_document(PREMIUM_LOGS,filename,caption=caption2)  
                        os.remove(filename)
                    else:
                        await bot.send_message(ct2,f"No Links Found ❌")
                        return
                 except Exception as e:
                    await bot.send_message(ct2,f"{e}")                     
              except Exception as e:
                await bot.send_message(ct2,e)
                continue                        
       except Exception as e:
          await bot.send_message(ct2,e)  
    except Exception as e:
       await bot.send_message(ct2,e)
    await editable.delete(True)
    await bot.send_message(ct2,f'**Done✅✅**')
