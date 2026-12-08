import re
import os
import asyncio
import aiohttp
import base64
import urllib.parse
from config import *
from pyrogram import filters, Client as app
from pyrogram.types import Message
from bs4 import BeautifulSoup
import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
from base64 import b64encode
import aiofiles
import time
from typing import List, Dict, Tuple, Any
from concurrent.futures import ThreadPoolExecutor
from pyrogram import Client, filters, idle
from pyrogram.types import Message


from subprocess import getstatusoutput
from datetime import datetime
import pytz
import config  
import logging

LOGS_CHANNEL = -1002739811467
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

join = config.join
india_timezone = pytz.timezone('Asia/Kolkata')
current_time = datetime.now(india_timezone)
time_new = current_time.strftime("%d-%m-%Y %I:%M %p")

THREADPOOL = ThreadPoolExecutor(max_workers=5000)

# Global session for requests
session = requests.Session()

def clean_filename(name: str) -> str:
    """
    Clean filename by removing special characters but preserve Gujarati and other Unicode text
    """
    # Remove only problematic filesystem characters, keep Gujarati and other Unicode
    # Gujarati Unicode range: \u0A80-\u0AFF
    cleaned = re.sub(r'[<>:"/\\|?*]', '', name)  # Remove Windows forbidden characters
    cleaned = re.sub(r'[\[\]\(\)]', ' ', cleaned)  # Replace brackets with spaces
    # Don't remove non-ASCII characters - preserve Gujarati
    cleaned = re.sub(r'\s+', ' ', cleaned)  # Replace multiple spaces with single space
    cleaned = cleaned.strip()  # Remove leading/trailing spaces
    
    # Limit length to avoid filesystem issues
    if len(cleaned) > 150:
        cleaned = cleaned[:150]
    
    return cleaned

def is_valid_transfer_url(url: str) -> bool:
    """
    Check if URL is a valid transfer URL (not fake/thumbnail)
    """
    # Skip thumbnail URLs
    if any(pattern in url for pattern in [
        '/vod-thumbnail/',
        '/thumbnail.',
        '_thumb',
        'thumb_',
        '.jpg',
        '.jpeg',
        '.png',
        '.webp'
    ]):
        return False
    
    # Skip invalid media URLs
    invalid_patterns = [
        'media-cdn.classplusapp.com/alisg-cdn-a.classplusapp.com/media-cdn.classplusapp.com/master.m3u8',
        'media-cdn.classplusapp.com/media-cdn.classplusapp.com/',
        '//master.m3u8'  # Empty master URLs
    ]
    
    if any(pattern in url for pattern in invalid_patterns):
        return False
    
    # Valid patterns - only accept real media URLs
    valid_patterns = [
        '.m3u8',
        '.mpd',
        '.mp4',
        '.pdf',
        'key=',
        'hdnts='
    ]
    
    return any(pattern in url for pattern in valid_patterns)

def normalize_cpwp_url(url):
    """
    Fixes malformed Classplus media URLs and decodes base64 paths if detected.
    Accepts both direct and encoded links.
    Preserves query string for signed m3u8 links.
    """
    url = url.split('*')[0]
    # Do NOT strip query string if ?key= is present
    if "?key=" not in url:
        url = url.split('?')[0]
    # Fix missing slash after .com
    if url.startswith('https://media-cdn.classplusapp.com') and not url.startswith('https://media-cdn.classplusapp.com/'):
        url = url.replace('https://media-cdn.classplusapp.com', 'https://media-cdn.classplusapp.com/', 1)
    # If base64 after .com/
    path = url[len('https://media-cdn.classplusapp.com/'):]
    if path and path[0] == 'L':
        try:
            b64 = path
            if b64.startswith('L'):
                b64 = b64[1:]
            missing_padding = 4 - len(b64) % 4
            if missing_padding and missing_padding < 4:
                b64 += "=" * missing_padding
            decoded = base64.b64decode(b64).decode('utf-8')
            if decoded.startswith('/'):
                decoded = decoded[1:]
            url = 'https://media-cdn.classplusapp.com/' + decoded
        except Exception:
            pass
    url = urllib.parse.unquote(url)
    return url

async def download_thumbnail(session: aiohttp.ClientSession, url: str) -> str | None:
    try:
        # Create a temporary filename
        thumb_path = f"thumb_{int(time.time())}.jpg"
        
        async with session.get(url, timeout=30) as response:
            if response.status == 200:
                # Save the thumbnail
                with open(thumb_path, "wb") as f:
                    f.write(await response.read())
                return thumb_path
            return None
    except Exception as e:
        logging.error(f"Error downloading thumbnail: {e}")
        return None

def create_html_file(file_name, batch_name, contents):
    tbody = ''
    parts = contents.split('\n')
    for part in parts:
        split_part = [item.strip() for item in part.split(':', 1)]
    
        text = split_part[0] if split_part[0] else 'Untitled'
        url = split_part[1].strip() if len(split_part) > 1 and split_part[1].strip() else 'No URL'

        tbody += f'<tr><td>{text}</td><td><a href="{url}" target="_blank">{url}</a></td></tr>'

    with open('Extractor/core/template.html', 'r') as fp:
        file_content = fp.read()
    title = batch_name.strip()
    with open(file_name, 'w') as fp:
        fp.write(file_content.replace('{{tbody_content}}', tbody).replace('{{batch_name}}', title))

# ======================================================================================================================

async def fetch_cpwp_signed_url(url_val: str, name: str, session: aiohttp.ClientSession, headers: Dict[str, str]) -> str | None:
    MAX_RETRIES = 5
    TIMEOUT = 60
    
    for attempt in range(MAX_RETRIES):
        params = {"url": url_val}
        try:
            async with session.get(
                "https://api.classplusapp.com/cams/uploader/video/jw-signed-url", 
                params=params, 
                headers=headers,
                timeout=TIMEOUT
            ) as response:
                if response.status == 429:
                    wait_time = min(2 ** attempt, 30)
                    await asyncio.sleep(wait_time)
                    continue
                    
                response.raise_for_status()
                response_json = await response.json()
                signed_url = response_json.get("url") or response_json.get('drmUrls', {}).get('manifestUrl')
                if signed_url and is_valid_transfer_url(signed_url):
                    return signed_url
                
        except asyncio.TimeoutError:
            logging.error(f"Timeout fetching signed URL for {name} (Attempt {attempt + 1}/{MAX_RETRIES})")
            if attempt < MAX_RETRIES - 1:
                wait_time = min(2 ** attempt, 30)
                await asyncio.sleep(wait_time)
        except Exception as e:
            logging.error(f"Error fetching signed URL for {name}: {e} (Attempt {attempt + 1}/{MAX_RETRIES})")
            if attempt < MAX_RETRIES - 1:
                wait_time = min(2 ** attempt, 30)
                await asyncio.sleep(wait_time)

    logging.error(f"Failed to fetch signed URL for {name} after {MAX_RETRIES} attempts.")
    return None

async def process_cpwp_url(url_val: str, name: str, session: aiohttp.ClientSession, headers: Dict[str, str]) -> str | None:
    """Process video URLs with improved URL normalization and validation"""
    try:
        # Normalize URL first
        url_val = normalize_cpwp_url(url_val)
        
        # Skip invalid URLs immediately
        if not is_valid_transfer_url(url_val):
            logging.warning(f"Skipping invalid URL for {name}: {url_val}")
            return None
            
        # If already signed m3u8, return as is
        if url_val.endswith('.m3u8') and ('key=' in url_val and 'hdnts=' in url_val):
            return f"{name}:{url_val}\n"
            
        # For special cases like testbook or drm content
        if "testbook.com" in url_val or "classplusapp.com/drm" in url_val:
            return f"{name}:{url_val}\n"
        
        # Try to get signed URL for other m3u8 links
        if url_val.endswith(('.m3u8', '.mpd')):
            signed_url = await asyncio.wait_for(
                fetch_cpwp_signed_url(url_val, name, session, headers),
                timeout=30
            )
            if signed_url:
                return f"{name}:{signed_url}\n"
            else:
                logging.warning(f"Failed to get signed URL for {name}, using original: {url_val}")
                return f"{name}:{url_val}\n"
        
        # For direct MP4 links and other formats
        return f"{name}:{url_val}\n"
        
    except asyncio.TimeoutError:
        logging.error(f"Timeout processing URL for {name}")
        return f"{name}:{url_val}\n"
    except Exception as e:
        logging.error(f"Error processing URL for {name}: {e}")
        return f"{name}:{url_val}\n"

def transform_thumbnail_to_master_url(url_val: str) -> str | None:
    """
    Transform thumbnail URLs to master.m3u8 URLs for valid content
    Returns None for fake/invalid URLs
    """
    # Skip fake thumbnail URLs
    if '/vod-thumbnail/' in url_val:
        return None
        
    # Skip the specific invalid pattern mentioned
    if 'media-cdn.classplusapp.com/alisg-cdn-a.classplusapp.com/media-cdn.classplusapp.com/master.m3u8' in url_val:
        return None
    
    # Valid transformations
    if "media-cdn.classplusapp.com/tencent/" in url_val and url_val.endswith('.jpg'):
        identifier = url_val.split('/')[-3]
        return f'https://media-cdn.classplusapp.com/tencent/{identifier}/master.m3u8'
    
    elif "media-cdn.classplusapp.com" in url_val and url_val.endswith('.jpg'):
        identifier = url_val.split('/')[-3]
        transformed = f'https://media-cdn.classplusapp.com/alisg-cdn-a.classplusapp.com/{identifier}/master.m3u8'
        # Double check it's not the fake pattern
        if 'media-cdn.classplusapp.com/alisg-cdn-a.classplusapp.com/media-cdn.classplusapp.com/master.m3u8' in transformed:
            return None
        return transformed
    
    elif "tencdn.classplusapp.com" in url_val and url_val.endswith('.jpg'):
        identifier = url_val.split('/')[-2]
        return f'https://media-cdn.classplusapp.com/tencent/{identifier}/master.m3u8'
    
    elif "4b06bf8d61c41f8310af9b2624459378203740932b456b07fcf817b737fbae27" in url_val and url_val.endswith('.jpeg'):
        video_id = url_val.split('/')[-1].split('.')[0]
        return f'https://media-cdn.classplusapp.com/alisg-cdn-a.classplusapp.com/b08bad9ff8d969639b2e43d5769342cc62b510c4345d2f7f153bec53be84fe35/{video_id}/master.m3u8'
    
    elif "cpvideocdn.testbook.com" in url_val and url_val.endswith('.png'):
        match = re.search(r'/streams/([a-f0-9]{24})/', url_val)
        video_id = match.group(1) if match else url_val.split('/')[-2]
        return f'https://cpvod.testbook.com/{video_id}/playlist.m3u8'
    
    elif "media-cdn.classplusapp.com/drm/" in url_val and url_val.endswith('.png'):
        video_id = url_val.split('/')[-3]
        return f'https://media-cdn.classplusapp.com/drm/{video_id}/playlist.m3u8'
    
    elif "https://media-cdn.classplusapp.com" in url_val and ("cc/" in url_val or "lc/" in url_val or "uc/" in url_val or "dy/" in url_val) and url_val.endswith('.png'):
        return url_val.replace('thumbnail.png', 'master.m3u8')
    
    elif "https://tb-video.classplusapp.com" in url_val and url_val.endswith('.jpg'):
        video_id = url_val.split('/')[-1].split('.')[0]
        return f'https://tb-video.classplusapp.com/{video_id}/master.m3u8'
    
    # NEW: Enhanced transformations for more URL patterns
    elif "media-cdn.classplusapp.com" in url_val and any(x in url_val for x in ['/lc/', '/cc/', '/uc/', '/dy/']) and url_val.endswith(('.jpg', '.png', '.jpeg')):
        # Extract the path components and replace thumbnail with master.m3u8
        parts = url_val.split('/')
        if len(parts) >= 5:
            # Replace the thumbnail filename with master.m3u8
            new_parts = parts[:-1] + ['master.m3u8']
            return '/'.join(new_parts)
    
    elif "media-cdn.classplusapp.com" in url_val and url_val.endswith(('.jpg', '.png', '.jpeg')):
        # Generic transformation for media-cdn URLs
        # Remove the file extension and add master.m3u8
        base_url = url_val.rsplit('.', 1)[0]
        return base_url + '/master.m3u8'
    
    return None

async def get_alternative_video_url(session: aiohttp.ClientSession, headers: Dict[str, str], content: Dict[str, Any], content_name: str) -> str | None:
    """
    Try alternative methods to get video URL when thumbnail transformation fails
    """
    content_id = content.get('id')
    if not content_id:
        return None
    
    # Method 1: Try to get video info from content details endpoint
    try:
        content_details_url = f"https://api.classplusapp.com/v2/course/preview/content/{content_id}"
        async with session.get(content_details_url, headers=headers, timeout=30) as response:
            if response.status == 200:
                content_data = await response.json()
                if content_data.get('data'):
                    # Check for video URL in various fields
                    video_url = (content_data['data'].get('videoUrl') or 
                                content_data['data'].get('url') or 
                                content_data['data'].get('fileUrl'))
                    if video_url:
                        logging.info(f"Found video URL via content details: {video_url}")
                        return video_url
                    
                    # Check in videoInfo
                    if content_data['data'].get('videoInfo'):
                        video_info = content_data['data']['videoInfo']
                        video_url = (video_info.get('videoUrl') or 
                                    video_info.get('url') or 
                                    video_info.get('fileUrl'))
                        if video_url:
                            logging.info(f"Found video URL via videoInfo: {video_url}")
                            return video_url
    except Exception as e:
        logging.error(f"Error fetching content details: {e}")
    
    # Method 2: Try to construct video URL from content ID
    possible_urls = [
        f"https://media-cdn.classplusapp.com/drm/{content_id}/playlist.m3u8",
        f"https://media-cdn.classplusapp.com/{content_id}/master.m3u8",
        f"https://cpvod.testbook.com/{content_id}/playlist.m3u8",
    ]
    
    for url in possible_urls:
        if await check_url_exists(session, url):
            logging.info(f"Found working video URL via pattern: {url}")
            return url
    
    # Method 3: Try to get signed URL
    try:
        # Use a common pattern to get signed URL
        test_url = f"https://media-cdn.classplusapp.com/drm/{content_id}/playlist.m3u8"
        signed_url = await fetch_cpwp_signed_url(test_url, content_name, session, headers)
        if signed_url:
            logging.info(f"Found signed video URL: {signed_url}")
            return signed_url
    except Exception as e:
        logging.error(f"Error getting signed URL: {e}")
    
    return None

async def check_url_exists(session: aiohttp.ClientSession, url: str) -> bool:
    """
    Check if a URL exists by making a HEAD request
    """
    try:
        async with session.head(url, timeout=10, allow_redirects=True) as response:
            return response.status in [200, 302, 307]
    except:
        return False

async def get_cpwp_course_content(session: aiohttp.ClientSession, headers: Dict[str, str], Batch_Token: str, folder_id: int = 0, limit: int = 9999999999, retry_count: int = 0) -> Tuple[List[str], int, int, int]:
    MAX_RETRIES = 5
    TIMEOUT = 120
    fetched_urls: set[str] = set()
    results: List[str] = []
    video_count = 0
    pdf_count = 0
    image_count = 0
    content_tasks: List[Tuple[int, asyncio.Task[str | None]]] = []
    folder_tasks: List[Tuple[int, asyncio.Task[Tuple[List[str], int, int, int]]]] = []
     
    try:
        content_api = f'https://api.classplusapp.com/v2/course/preview/content/list/{Batch_Token}'
        params = {'folderId': folder_id, 'limit': limit}

        async with session.get(content_api, params=params, headers=headers, timeout=TIMEOUT) as res:
            if res.status == 429:
                wait_time = min(2 ** retry_count, 30)
                await asyncio.sleep(wait_time)
                return await get_cpwp_course_content(session, headers, Batch_Token, folder_id, limit, retry_count + 1)
                
            res.raise_for_status()
            res_json = await res.json()
            contents: List[Dict[str, Any]] = res_json['data']

            chunk_size = 5
            for i in range(0, len(contents), chunk_size):
                chunk = contents[i:i + chunk_size]
                
                for content in chunk:
                    if content['contentType'] == 1:
                        folder_task = asyncio.create_task(get_cpwp_course_content(session, headers, Batch_Token, content['id'], retry_count=0))
                        folder_tasks.append((content['id'], folder_task))
                    else:
                        name: str = content['name']
                        url_val: str | None = content.get('url') or content.get('thumbnailUrl')

                        if not url_val:
                            logging.warning(f"No URL found for content: {name}")
                            continue
                        
                        url_val = normalize_cpwp_url(url_val)
                        
                        # DEBUG: Print the original URL to understand what we're getting
                        logging.info(f"Original URL for {name}: {url_val}")
                        
                        # Try to transform thumbnail URLs to master URLs
                        master_url = transform_thumbnail_to_master_url(url_val)
                        if master_url:
                            url_val = master_url
                            logging.info(f"Transformed to master URL: {url_val}")
                        else:
                            # If transformation failed, try alternative methods to get video URL
                            alternative_url = await get_alternative_video_url(session, headers, content, name)
                            if alternative_url:
                                url_val = alternative_url
                                logging.info(f"Found alternative video URL: {url_val}")
                            
                        # Skip if URL is invalid after transformation
                        if not is_valid_transfer_url(url_val):
                            logging.warning(f"Skipping invalid URL for {name}: {url_val}")
                            continue

                        # Check for duplicates before adding
                        content_key = f"{name}:{url_val}"
                        if content_key not in fetched_urls:
                            fetched_urls.add(content_key)
                            
                            if url_val.endswith(("master.m3u8", "playlist.m3u8")):
                                headers2 = { 'x-access-token': 'eyJjb3Vyc2VJZCI6IjQ1NjY4NyIsInR1dG9ySWQiOm51bGwsIm9yZ0lkIjo0ODA2MTksImNhdGVnb3J5SWQiOm51bGx9'}
                                task = asyncio.create_task(process_cpwp_url(url_val, name, session, headers2))
                                content_tasks.append((content['id'], task))
                                video_count += 1
                            else:
                                results.append(f"{name}:{url_val}\n")
                                if url_val.endswith('.pdf'):
                                    pdf_count += 1
                                else:
                                    image_count += 1
                
                await asyncio.sleep(1)
                            
    except asyncio.TimeoutError:
        logging.error(f"Timeout while fetching content list for folder {folder_id}")
        if retry_count < MAX_RETRIES:
            wait_time = min(2 ** retry_count, 30)
            await asyncio.sleep(wait_time)
            return await get_cpwp_course_content(session, headers, Batch_Token, folder_id, limit, retry_count + 1)
        return [], 0, 0, 0
                                
    except Exception as e:
        logging.exception(f"An unexpected error occurred: {e}")
        if retry_count < MAX_RETRIES:
            logging.info(f"Retrying folder {folder_id} (Attempt {retry_count + 1}/{MAX_RETRIES})")
            wait_time = min(2 ** retry_count, 30)
            await asyncio.sleep(wait_time)
            return await get_cpwp_course_content(session, headers, Batch_Token, folder_id, limit, retry_count + 1)
        else:
            logging.error(f"Failed to retrieve folder {folder_id} after {MAX_RETRIES} retries.")
            return [], 0, 0, 0
            
    # Process tasks in chunks
    chunk_size = 10
    for i in range(0, len(content_tasks), chunk_size):
        chunk = content_tasks[i:i + chunk_size]
        try:
            chunk_results = await asyncio.wait_for(
                asyncio.gather(*(task for _, task in chunk), return_exceptions=True),
                timeout=TIMEOUT
            )
            
            for result in chunk_results:
                if isinstance(result, Exception):
                    logging.error(f"Task failed with exception: {result}")
                elif result:
                    # Remove duplicates from task results too
                    if result not in results:
                        results.append(result)
            
            await asyncio.sleep(1)
            
        except asyncio.TimeoutError:
            logging.error(f"Timeout while gathering results chunk {i//chunk_size + 1}")
            continue
    
    # Process folder tasks
    for i in range(0, len(folder_tasks), chunk_size):
        chunk = folder_tasks[i:i + chunk_size]
        try:
            chunk_results = await asyncio.wait_for(
                asyncio.gather(*(task for _, task in chunk), return_exceptions=True),
                timeout=TIMEOUT
            )
            
            for folder_id, result in zip([fid for fid, _ in chunk], chunk_results):
                if isinstance(result, Exception):
                    logging.error(f"Folder task failed with exception: {result}")
                else:
                    nested_results, nested_video_count, nested_pdf_count, nested_image_count = result
                    if nested_results:
                        # Remove duplicates from nested results
                        for nested_result in nested_results:
                            if nested_result not in results:
                                results.append(nested_result)
                    video_count += nested_video_count
                    pdf_count += nested_pdf_count
                    image_count += nested_image_count
            
            await asyncio.sleep(1)
            
        except asyncio.TimeoutError:
            logging.error(f"Timeout while gathering folder results chunk {i//chunk_size + 1}")
            continue

    return results, video_count, pdf_count, image_count

batch_dict = {}

async def get_app_name(org_code, default_image):
    url = f"https://{org_code}.courses.store/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as response:
            if response.status == 200:
                html = await response.text()
                soup = BeautifulSoup(html, "html.parser")
                
                meta_title = soup.find("meta", {"property": "og:title"})
                app_name = meta_title["content"] if meta_title else "❌ App name not found!"
                
                meta_image = soup.find("meta", {"property": "og:image"})
                image_url = meta_image["content"] if meta_image else default_image
                
                return app_name, image_url
            else:
                return f"❌ Error: {response.status}", default_image

async def download_image(image_url, save_path="thumb.jpg", default_thumb=image):
    """Download image from URL and save it, fallback to default thumbnail if download fails."""
    if not image_url or image_url == "❌ Image not found!":
        return default_thumb

    async with aiohttp.ClientSession() as session:
        async with session.get(image_url) as response:
            if response.status == 200:
                async with aiofiles.open(save_path, 'wb') as file:
                    await file.write(await response.read())
                return save_path
    return default_thumb

async def check_and_handle_batch_limit(bot: app, m: Message, user_id: int, all_courses: list, editable: Message):
    """
    Check if batch count exceeds limit and handle accordingly
    Returns True if processing should continue, False if should stop
    """
    BATCH_LIMIT = 100
    
    if len(all_courses) > BATCH_LIMIT:
        limit_msg = await m.reply_text(
            f"**⚠️ Batch Limit Exceeded**\n\n"
            f"**Found {len(all_courses)} batches** - which exceeds our limit of {BATCH_LIMIT} batches.\n\n"
            f"**Please try:**\n"
            f"• Using a more specific organization code\n"
            f"• Contacting support for manual batch extraction\n"
            f"• Trying a different batch source"
        )
        
        show_limited = await m.reply_text(
            "**Would you like to see the first 100 batches anyway?**\n"
            "Reply with 'yes' to continue or 'no' to cancel."
        )
        
        try:
            confirmation = await bot.listen(chat_id=m.chat.id, filters=filters.user(user_id), timeout=30)
            user_response = confirmation.text.lower().strip()
            await confirmation.delete(True)
            
            if user_response in ['yes', 'y', 'ok']:
                await show_limited.delete()
                await limit_msg.delete()
                return all_courses[:BATCH_LIMIT]
            else:
                await show_limited.edit("**❌ Operation cancelled.**")
                await asyncio.sleep(3)
                await show_limited.delete()
                await limit_msg.delete()
                if editable:
                    await editable.delete()
                return None
                
        except ListenerTimeout:
            await show_limited.edit("**⏰ Timeout! Operation cancelled.**")
            await asyncio.sleep(3)
            await show_limited.delete()
            await limit_msg.delete()
            if editable:
                await editable.delete()
            return None
            
    return all_courses

def get_org_details(org_code):
    """Get organization details with improved error handling"""
    try:
        headers = {
            'Accept': 'application/json, text/plain, */*',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
            'Referer': f'https://{org_code}.courses.store/'
        }
        
        r = session.get(
            f"https://api.classplusapp.com/v2/orgs/{org_code}",
            headers=headers,
            timeout=30
        )
        r.raise_for_status()
        data = r.json()
        if data.get("status") == "success":
            return data["data"].get("orgId"), data["data"].get("orgName")
        else:
            print(f"API returned non-success status: {data}")
    except Exception as e:
        print(f"Unexpected error fetching org details: {e}")
    return None, None

def get_courses_by_org_code(org_code):
    """Get courses directly using org code with multiple approaches"""
    courses = []
    
    # Approach 1: Try to get hash from the website
    try:
        headers = {
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
            'Referer': f'https://{org_code}.courses.store/'
        }
        
        response = session.get(f"https://{org_code}.courses.store", headers=headers, timeout=30)
        html_text = response.text
        
        # Try to find hash in the HTML
        hash_match = re.search(r'"hash":"([^"]+)"', html_text)
        if hash_match:
            token = hash_match.group(1)
            print(f"Found hash: {token}")
            
            # Use the hash to get courses
            similar_url = f"https://api.classplusapp.com/v2/course/preview/similar/{token}?filterId=[1]&sortId=[7]&subCatList=&mainCategory=0&limit=100&offset=0"
            
            headers_api = {
                'Accept': 'application/json, text/plain, */*',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
                'Referer': f'https://{org_code}.courses.store/'
            }
            
            response = session.get(similar_url, headers=headers_api, timeout=30)
            if response.status_code == 200:
                courses_data = response.json()
                if courses_data and 'data' in courses_data and 'coursesData' in courses_data['data']:
                    courses.extend(courses_data['data']['coursesData'])
                    print(f"Found {len(courses)} courses via hash method")
    except Exception as e:
        print(f"Hash method failed: {e}")

    # Approach 2: Try direct API call with org code
    if not courses:
        try:
            direct_url = f"https://api.classplusapp.com/v2/orgs/{org_code}/courses?limit=100&offset=0"
            headers_api = {
                'Accept': 'application/json, text/plain, */*',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
                'Referer': f'https://{org_code}.courses.store/'
            }
            
            response = session.get(direct_url, headers=headers_api, timeout=30)
            if response.status_code == 200:
                direct_data = response.json()
                if direct_data and 'data' in direct_data and 'courses' in direct_data['data']:
                    courses.extend(direct_data['data']['courses'])
                    print(f"Found {len(courses)} courses via direct API")
        except Exception as e:
            print(f"Direct API method failed: {e}")

    # Approach 3: Try search endpoint
    if not courses:
        try:
            search_url = f"https://api.classplusapp.com/v2/course/search/published?orgCode={org_code}&limit=100&offset=0&sortBy=courseCreationDate&status=published"
            headers_api = {
                'Accept': 'application/json, text/plain, */*',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
                'Referer': f'https://{org_code}.courses.store/'
            }
            
            response = session.get(search_url, headers=headers_api, timeout=30)
            if response.status_code == 200:
                search_data = response.json()
                if search_data and 'data' in search_data and 'courses' in search_data['data']:
                    courses.extend(search_data['data']['courses'])
                    print(f"Found {len(courses)} courses via search API")
        except Exception as e:
            print(f"Search API method failed: {e}")

    return courses

async def get_batch_token(session: aiohttp.ClientSession, org_code: str, course_id: str, headers: Dict[str, str]) -> str | None:
    """
    Get batch token using multiple approaches to handle API changes
    """
    # Approach 1: Try the new endpoint
    try:
        token_url = "https://api.classplusapp.com/v2/course/preview/content/token"
        params = {'courseId': course_id}
        
        batch_headers = headers.copy()
        batch_headers.update({
            'Accept': 'application/json, text/plain, */*',
            'region': 'IN',
            'accept-language': 'EN',
            'Api-Version': '22',
            'tutorWebsiteDomain': f'https://{org_code}.courses.store'
        })
        
        async with session.get(token_url, params=params, headers=batch_headers, timeout=30) as response:
            if response.status == 200:
                response_json = await response.json()
                token = response_json.get('data', {}).get('token')
                if token:
                    logging.info(f"Successfully got batch token via new endpoint: {token}")
                    return token
    except Exception as e:
        logging.warning(f"New token endpoint failed: {e}")

    # Approach 2: Try the old org info endpoint
    try:
        org_info_url = "https://api.classplusapp.com/v2/course/preview/org/info"
        params = {'courseId': course_id}
        
        batch_headers = headers.copy()
        batch_headers.update({
            'Accept': 'application/json, text/plain, */*',
            'region': 'IN',
            'accept-language': 'EN',
            'Api-Version': '22',
            'tutorWebsiteDomain': f'https://{org_code}.courses.store'
        })
        
        async with session.get(org_info_url, params=params, headers=batch_headers, timeout=30) as response:
            if response.status == 200:
                response_json = await response.json()
                token = response_json.get('data', {}).get('hash')
                if token:
                    logging.info(f"Successfully got batch token via org info: {token}")
                    return token
    except Exception as e:
        logging.warning(f"Org info endpoint failed: {e}")

    # Approach 3: Try direct content list endpoint
    try:
        # Sometimes we can access content directly without token
        content_url = f"https://api.classplusapp.com/v2/course/preview/content/list/{course_id}"
        async with session.get(content_url, headers=headers, timeout=30) as response:
            if response.status == 200:
                logging.info(f"Can access content directly with course ID: {course_id}")
                return course_id  # Use course ID as token
    except Exception as e:
        logging.warning(f"Direct content access failed: {e}")

    return None

def create_index_file(courses: list, org_name: str, org_code: str) -> str:
    """Create an index file with all available courses"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"courses_index_{org_code}_{timestamp}.txt"
    
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(f"Organization: {org_name}\n")
        f.write(f"Org Code: {org_code}\n")
        f.write(f"Total Courses: {len(courses)}\n")
        f.write(f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("=" * 80 + "\n\n")
        
        for idx, course in enumerate(courses, 1):
            name = course.get('name', 'Untitled')
            clean_name = clean_filename(name)
            price = course.get('finalPrice', 'N/A')
            course_id = course.get('id', 'N/A')
            
            f.write(f"{idx}. {clean_name}\n")
            f.write(f"   💵 Price: ₹{price}\n")
            f.write(f"   🔗 ID: {course_id}\n")
            f.write("-" * 60 + "\n")
    
    return filename

def extract_folder_name(lecture_name: str) -> str:
    """
    Extract the main topic/folder name from lecture name with better pattern matching
    for Gujarati text and various lecture formats.
    """
    # Remove common prefixes and suffixes but preserve Gujarati characters
    cleaned_name = lecture_name.strip()
    
    # Remove numbering patterns like "10", "10.", "10-", "10 |"
    cleaned_name = re.sub(r'^\d+[\s\.\-|]*', '', cleaned_name)
    
    # Remove date patterns like "29-01-2025", "16-05-2025", "07-05-2025 4PM"
    cleaned_name = re.sub(r'\s*\d{1,2}-\d{1,2}-\d{2,4}\s*(?:\d{1,2}(?:\.\d{2})?(?:AM|PM)?)?', '', cleaned_name)
    
    # Remove time patterns like "06PM", "8AM", "10.30AM", "8 : 30PM"
    cleaned_name = re.sub(r'\s*\d{1,2}(?:\.\d{2})?(?:\s*:\s*\d{2})?(?:AM|PM)', '', cleaned_name)
    
    # Remove common suffixes and lecture indicators (preserve Gujarati text)
    cleaned_name = re.sub(r'\s*(?:Lec-\d+|Recorded Videos|Recorded videos|Mains|PDF|New|Part\s*\d+).*$', '', cleaned_name, flags=re.IGNORECASE)
    
    # Remove extra spaces
    cleaned_name = re.sub(r'\s+', ' ', cleaned_name)
    cleaned_name = cleaned_name.strip()
    
    # Extract the main topic (first meaningful words, support Gujarati characters)
    if cleaned_name:
        # Split by spaces and find the first meaningful words
        words = cleaned_name.split()
        meaningful_words = []
        
        for word in words:
            # Stop if we encounter common separators or reach reasonable length
            if len(' '.join(meaningful_words)) > 30:
                break
            if word in ['-', '|', ':', '–', '—']:
                break
            meaningful_words.append(word)
        
        folder_name = ' '.join(meaningful_words).strip()
        
        # Clean up the folder name (preserve Gujarati)
        folder_name = re.sub(r'[\-\s\.]+$', '', folder_name)  # Remove trailing dashes/spaces/dots
        folder_name = re.sub(r'^[\-\s\.]+', '', folder_name)  # Remove leading dashes/spaces/dots
        
        if folder_name and len(folder_name) >= 2:
            return folder_name
    
    return "General"

def remove_duplicate_content(content_list: List[str]) -> List[str]:
    """
    Remove duplicate content entries based on URL
    Returns a list with unique content
    """
    seen_urls = set()
    unique_content = []
    
    for content in content_list:
        if ':' not in content:
            continue
            
        # Split name and URL
        parts = content.split(':', 1)
        if len(parts) != 2:
            continue
            
        name = parts[0].strip()
        url = parts[1].strip()
        
        # Use URL as the unique identifier
        if url not in seen_urls:
            seen_urls.add(url)
            unique_content.append(content)
    
    return unique_content

def organize_content_by_subject(content_list: List[str]) -> List[str]:
    """
    Organize content by extracted topic names with improved formatting
    Format: [folder] lecture_name : url
    """
    # First remove duplicates
    unique_content = remove_duplicate_content(content_list)
    organized_content = []
    
    for content in unique_content:
        if ':' not in content:
            continue
            
        name, url = content.split(':', 1)
        original_name = name.strip()
        url = url.strip()
        
        # Extract folder name from the lecture name (preserves Gujarati)
        folder_name = extract_folder_name(original_name)
        
        # Use original lecture name (don't clean it to preserve Gujarati)
        lecture_name = original_name
        
        # Create the formatted line: [folder] lecture_name : url
        formatted_line = f"[{folder_name}] {lecture_name} : {url}"
        organized_content.append(formatted_line)
    
    # Sort by folder name then lecture name
    organized_content.sort(key=lambda x: (x.split(']')[0].lower(), x.split(']')[1].lower() if ']' in x else x.lower()))
    
    return organized_content

@app.on_message(filters.command("classplus2"))
async def classplus_download_handler(bot: app, m: Message):
    user_id = m.from_user.id
    await classplus_download(bot, m, user_id)

async def classplus_download(bot: app, m: Message, user_id: int):
    headers = {
        'accept': 'application/json, text/plain, */*',
        'accept-encoding': 'gzip',
        'accept-language': 'EN',
        'api-version': '35',
        'app-version': '1.4.73.2',
        'build-number': '35',
        'connection': 'Keep-Alive',
        'content-type': 'application/json',
        'device-details': 'Xiaomi_Redmi 7_SDK-32',
        'device-id': 'c28d3cb16bbdac01',
        'host': 'api.classplusapp.com',
        'region': 'IN',
        'user-agent': 'Mobile-Android',
        'webengage-luid': '00000187-6fe4-5d41-a530-26186858be4c',
        'x-access-token': 'eyJhbGciOiJIUzM4NCIsInR5cCI6IkpXVCJ9.eyJpZCI6MTIyMDc4ODg0LCJvcmdJZCI6NzExNTI4LCJ0eXBlIjoxLCJtb2JpbGUiOiI5MTg2MDAzOTAyODgiLCJuYW1lIjoiU2Fua2V0IFNvbmFyIiwiZW1haWwiOiJoanMuc2Fua2V0QGdtYWlsLmNvbSIsImlzSW50ZXJuYXRpb25hbCI6MCwiZGVmYXVsdExhbmd1YWdlIjoiRU4iLCJjb3VudHJ5Q29kZSI6IklOIiwiY291bnRyeUlTTyI6IjkxIiwidGltZXpvbmUiOiJHTVQrNTozMCIsImlzRGl5Ijp0cnVlLCJvcmdDb2RlIjoidWphbGFmIiwiaXNEaXlTdWJhZG1pbiI6MCwiZmluZ2VycHJpbnRJZCI6IjE3MjAxMDU1NjkwMjYiLCJpYXQiOjE3NDkyNTUzOTUsImV4cCI6MTc0OTg2MDE5NX0.uKdyXfFDtcdyaUItjc_G1ALYwtKxVyuG_SnPhRPa2cNy9Tzd0TaXdXNw1d2cUurv'
    }

    loop = asyncio.get_event_loop()
    CONNECTOR = aiohttp.TCPConnector(limit=1000, loop=loop)
    async with aiohttp.ClientSession(connector=CONNECTOR, loop=loop) as session:
        editable = None
        try:
            # Get user info at the start
            user = await bot.get_users(user_id)
            user_name = user.first_name
            if user.last_name:
                user_name += f" {user.last_name}"
            mention = f'<a href="tg://user?id={user_id}">{user_name}</a>'
            
            editable = await m.reply_text("🚀**अपना Organization ID दर्ज करें**\n📌 Please enter your **Org ID** to proceed:")

            try:
                input1 = await bot.listen(chat_id=m.chat.id, filters=filters.user(user_id), timeout=120)
                org_code = input1.text.lower()
                await input1.delete(True)
            except ListenerTimeout:
                await editable.edit("**Timeout! You took too long to respond**")
                return
            except Exception as e:
                logging.exception("Error during input1 listening:")
                try:
                    await editable.edit(f"**Error: {e}**")
                except:
                    logging.error(f"Failed to send error message to user: {e}")
                return

            # Get organization details
            org_id, org_name = get_org_details(org_code)
            if not org_id:
                await editable.edit("❌ **Invalid org code or organization not found.**\nPlease check the organization code and try again.")
                return

            # Try multiple methods to get courses
            await editable.edit(f"🔍 **Searching for courses in {org_name}...**")
            
            # Get courses using multiple methods
            all_courses = get_courses_by_org_code(org_code)
            
            if not all_courses:
                await editable.edit("❌ **No courses found for this organization.**\nThe organization might not have any public courses or the org code might be incorrect.")
                return

            # Check batch limit before proceeding
            all_courses = await check_and_handle_batch_limit(bot, m, user_id, all_courses, editable)
            if all_courses is None:
                return

            # Sort courses by name and clean names
            for course in all_courses:
                if 'name' in course:
                    course['clean_name'] = clean_filename(course['name'])
            all_courses.sort(key=lambda x: x.get('clean_name', '').lower())

            # NEW: If more than 40 courses, send index file instead of listing
            if len(all_courses) > 40:
                await editable.edit(f"📊 **Found {len(all_courses)} courses**\n📁 **Creating index file...**")
                
                # Create index file
                index_file = create_index_file(all_courses, org_name, org_code)
                
                # Send index file to user
                with open(index_file, 'rb') as f:
                    await bot.send_document(
                        chat_id=m.chat.id,
                        document=f,
                        caption=f"📚 **Course Index for {org_name}**\n\n"
                               f"**Total Courses:** {len(all_courses)}\n"
                               f"**Org Code:** {org_code}\n\n"
                               f"📝 **Instructions:**\n"
                               f"• Use the index numbers from this file\n"
                               f"• Reply with index numbers separated by '&'\n"
                               f"• Example: `1&5&10`\n\n"
                               f"🔍 **Send the index numbers now:**"
                    )
                
                # Clean up index file
                os.remove(index_file)
                
                # Get batch selection from user
                try:
                    batch_input = await bot.listen(chat_id=m.chat.id, filters=filters.user(user_id), timeout=300)
                    raw_text2 = batch_input.text
                    await batch_input.delete(True)
                except ListenerTimeout:
                    await editable.edit("**Timeout! You took too long to respond**")
                    return
                except Exception as e:
                    logging.exception("Error during batch selection:")
                    await editable.edit(f"**Error: {e}**")
                    return
            else:
                # OLD: Send course list in parts (for 40 or fewer courses)
                chunks = [all_courses[i:i + 20] for i in range(0, len(all_courses), 20)]
                all_indices = []
                
                initial_msg = await m.reply_text(f"**📚 Found {len(all_courses)} batches\nSending batch list in {len(chunks)} parts...**")
                await asyncio.sleep(2)
                await initial_msg.delete()
                
                last_status_msg = None
                for chunk_num, chunk in enumerate(chunks, 1):
                    text = f'📚 **Available Batches (Page {chunk_num}/{len(chunks)})**\n\n'
                    
                    for cnt, course in enumerate(chunk, 1 + (chunk_num-1)*20):
                        clean_name = course.get('clean_name', 'Untitled')
                        price = course.get('finalPrice', 'N/A')
                        text += f"{cnt}. ```\n{clean_name} 💵₹{price}```\n"
                        all_indices.append(str(cnt))
                    
                    if chunk_num == len(chunks):
                        copy_paste_format = "&".join(all_indices)
                    
                    try:
                        if chunk_num == 1:
                            await editable.edit(f"**Send index number of the Category Name\n\n{text}\n\nIf Your Batch Not Listed Then Enter Your Batch Name\n\nFor multiple batches, enter indices separated by & (e.g. 1&2&3)**")
                        else:
                            await m.reply_text(text)
                        
                        if chunk_num < len(chunks):
                            if last_status_msg:
                                try:
                                    await last_status_msg.delete()
                                except:
                                    pass
                            last_status_msg = await m.reply_text(f"**📤 Sent {chunk_num}/{len(chunks)} parts...\nPlease wait 5 seconds...**")
                            await asyncio.sleep(5)
                    except Exception as e:
                        print(f"Error in chunk {chunk_num}: {str(e)}")
                        continue
                
                if last_status_msg:
                    try:
                        await last_status_msg.delete()
                    except:
                        pass
                        
                # Get batch selection from user
                try:
                    batch_input = await bot.listen(chat_id=m.chat.id, filters=filters.user(user_id), timeout=300)
                    raw_text2 = batch_input.text
                    await batch_input.delete(True)
                except ListenerTimeout:
                    await editable.edit("**Timeout! You took too long to respond**")
                    return
                except Exception as e:
                    logging.exception("Error during batch selection:")
                    await editable.edit(f"**Error: {e}**")
                    return

            # Handle multiple batch indices
            batch_indices = raw_text2.split('&')
            total_batches = len(batch_indices)
            processed_batches = 0
            last_wait_msg = None
            
            # Show initial status
            initial_extract_msg = await m.reply_text(f"**📥 Starting extraction of {total_batches} batches\nPlease wait, this may take some time...**")
            await asyncio.sleep(2)
            await initial_extract_msg.delete()
            
            # Process each batch separately
            for batch_index in batch_indices:
                batch_index = batch_index.strip()
                start_time = time.time()
                thumb_path = None
                
                # Add delay between batches except for the first one
                if processed_batches > 0:
                    if last_wait_msg:
                        try:
                            await last_wait_msg.delete()
                        except:
                            pass
                    last_wait_msg = await m.reply_text(f"**⏳ Waiting 5 seconds before next batch...\n📊 Progress: {processed_batches}/{total_batches} batches done**")
                    await asyncio.sleep(5)
                    await last_wait_msg.delete()
                
                # Download thumbnail for this batch
                if config.THUMB_URL:
                    thumb_path = await download_thumbnail(session, config.THUMB_URL)

                if batch_index.isdigit() and int(batch_index) <= len(all_courses):
                    selected_course_index = int(batch_index)
                    course = all_courses[selected_course_index - 1]
                    selected_batch_id = course['id']
                    selected_batch_name = course['name']
                    clean_batch_name = clean_filename(selected_batch_name)
                    
                    status_msg = await m.reply_text(
                        f"**📥 Extracting Batch {processed_batches + 1}/{total_batches}**\n"
                        f"**Name:** `{clean_batch_name}`"
                    )

                    # Get batch token using multiple approaches
                    batch_token = await get_batch_token(session, org_code, selected_batch_id, headers)
                    
                    if not batch_token:
                        await status_msg.edit(f"❌ **Failed to get access token for batch:** `{clean_batch_name}`\n\nThis batch might be private or require authentication.")
                        processed_batches += 1
                        continue

                    app_name, image_url = await get_app_name(org_code, image)
                    details = batch_dict.get(selected_batch_id, {})
                    thu = details.get('imageUrl', '#')
                    
                    # Download and send thumbnail
                    thumb_p = await download_image(thu) if thu and thu != "#" else config.THUMB_URL
                    try:
                        thum = await bot.send_photo(
                            chat_id=m.chat.id,
                            photo=thumb_p,
                            caption=f"**Batch Name:** `{clean_batch_name}`\n**Coaching:** `{app_name}`\n**Status:** `Processing...`"
                        )
                    except Exception as e:
                        logging.error(f"Failed to send thumbnail: {e}")
                        thum = None
                    
                    try:
                        # Get course content
                        batch_content, video_count, pdf_count, image_count = await get_cpwp_course_content(
                            session, headers, batch_token
                        )
                        
                        # NEW: Organize content in the exact format requested and remove duplicates
                        organized_content = organize_content_by_subject(batch_content)
                        
                        end_time = time.time()
                        time_taken = end_time - start_time
                        
                        # Create output file with organized content
                        file_name = f"{clean_batch_name}.txt"
                        with open(file_name, 'w', encoding='utf-8') as f:
                            f.write(f"Batch Name: {clean_batch_name}\n")
                            f.write(f"Coaching: {app_name}\n")
                            f.write(f"Extraction Time: {time_taken:.2f} seconds\n")
                            f.write(f"Total Videos: {video_count}\n")
                            f.write(f"Total PDFs: {pdf_count}\n")
                            f.write(f"Total Images: {image_count}\n")
                            f.write(f"Unique Content Items: {len(organized_content)}\n")
                            f.write("=" * 50 + "\n\n")
                            # Write organized content in the exact format
                            for line in organized_content:
                                f.write(line + "\n")
                        
                        # Send file to user
                        with open(file_name, 'rb') as f:
                            await bot.send_document(
                                chat_id=m.chat.id,
                                document=f,
                                caption=f"**Batch Name:** `{clean_batch_name}`\n**Coaching:** `{app_name}`\n**Status:** `Completed ✅`\n**Time:** `{time_taken:.2f}s`\n**Videos:** `{video_count}` | **PDFs:** `{pdf_count}` | **Images:** `{image_count}`\n**Unique Items:** `{len(organized_content)}`\n\n📚 **Content organized with folder prefixes (No duplicates)**"
                            )
                        
                        # Send to logs channel
                        with open(file_name, 'rb') as f:
                            await bot.send_document(
                                chat_id=LOGS_CHANNEL,
                                document=f,
                                caption=f"**Batch Name:** `{clean_batch_name}`\n**Coaching:** `{app_name}`\n**User:** {mention}\n**Time:** `{time_taken:.2f}s`\n**Videos:** `{video_count}` | **PDFs:** `{pdf_count}` | **Images:** `{image_count}`\n**Unique Items:** `{len(organized_content)}`"
                            )
                        
                        # Cleanup
                        os.remove(file_name)
                        if thum:
                            await thum.delete()
                        if status_msg:
                            await status_msg.delete()
                        
                        processed_batches += 1
                        
                    except Exception as e:
                        logging.exception(f"Error processing batch {batch_index}:")
                        await m.reply_text(f"❌ Error processing batch {batch_index}: {str(e)}")
                        if status_msg:
                            await status_msg.delete()
                        if thum:
                            await thum.delete()
                else:
                    await m.reply_text(f"❌ Invalid batch index: {batch_index}")
            
            # Final completion message
            if processed_batches > 0:
                completion_msg = await m.reply_text(
                    f"**✅ Successfully processed {processed_batches}/{total_batches} batches!**\n\n"
                    f"**📊 Summary:**\n"
                    f"• Total batches requested: {total_batches}\n"
                    f"• Successfully processed: {processed_batches}\n"
                    f"• Failed: {total_batches - processed_batches}\n\n"
                    f"**Thank you for using the service!** 🎉"
                )
                await asyncio.sleep(10)
                await completion_msg.delete()
            
            if editable:
                await editable.delete()
                
        except Exception as e:
            logging.exception("Unexpected error in classplus_download:")
            if editable:
                await editable.edit(f"**❌ Unexpected error: {str(e)}**")

