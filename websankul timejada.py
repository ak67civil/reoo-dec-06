import aiohttp
import asyncio
import logging
from datetime import datetime
import aiofiles
import json
import re
import os
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

current_time = datetime.now()
formatted_time = current_time.strftime("%Y-%m-%d_%H-%M-%S")

class WebSankul:
    def __init__(self):
        self.base_url = "https://api.websankul.com/production/api"
        self.headers = {
            'User-Agent': "okhttp/4.9.2",
            'Accept': "application/json",
            'Accept-Encoding': "gzip",
            'cache-control': "no-cache",
            'pragma': "no-cache",
            'expires': "0"
        }
        self.packages = []
        self.user_packages = []
        self.token = None
        self.phone_number = None
        self.timeout_settings = aiohttp.ClientTimeout(
            total=120,
            connect=30,
            sock_read=45
        )
        self.semaphore = asyncio.Semaphore(3)
        self.request_counter = 0
        self.progress_callback = None

    async def log_request(self, endpoint, status="REQUEST", details=""):
        """Log request details to console"""
        self.request_counter += 1
        current_time = datetime.now().strftime("%H:%M:%S")
        log_message = f"[{current_time}] Request #{self.request_counter}: {endpoint} - {status}"
        if details:
            log_message += f" - {details}"
        
        print(f"📡 {log_message}")
        
        # Update progress if callback exists
        if self.progress_callback:
            await self.progress_callback(f"📡 Request #{self.request_counter}: {endpoint}")

    def sanitize_filename(self, filename):
        """Remove invalid characters from filename"""
        return re.sub(r'[<>:"/\\|?*]', '_', filename)

    async def get_user_dashboard(self, session):
        """Get user's dashboard to see subscribed packages"""
        try:
            endpoint = "v2/dashboard"
            await self.log_request(endpoint, "STARTED")
            response = await self.get_with_retry(session, endpoint)
            
            user_packages = []
            
            if response and 'dashboard' in response:
                for section in response['dashboard']:
                    if section['title'] == "My Subscription":
                        for item in section.get('data', []):
                            if 'id' in item and 'name' in item:
                                user_packages.append((str(item['id']), item['name']))
            
            await self.log_request(endpoint, "COMPLETED", f"Found {len(user_packages)} packages")
            return user_packages
            
        except Exception as e:
            logger.error(f"Error getting user dashboard: {e}")
            await self.log_request(endpoint, "ERROR", str(e)[:50])
            return []

    async def get_all_packages_by_type(self, session, package_type):
        """Get all packages of a specific type (1-5) - NOW REQUIRES LOGIN"""
        endpoint = f"v2/package/type/{package_type}"
        await self.log_request(endpoint, "STARTED")
        response = await self.get_with_retry(session, endpoint)
        
        if response and 'packages' in response:
            packages = [(n['id'], n['name']) for n in response['packages']]
            await self.log_request(endpoint, "COMPLETED", f"Found {len(packages)} packages")
            return packages
        else:
            await self.log_request(endpoint, "COMPLETED", "No packages")
            return []

    async def display_packages_by_type(self, packages, package_type, page=1, per_page=10):
        """Display packages of a specific type with pagination"""
        if not packages:
            return f"❌ No packages found for Type {package_type}"
        
        total = len(packages)
        total_pages = (total + per_page - 1) // per_page
        start_idx = (page - 1) * per_page
        end_idx = min(start_idx + per_page, total)
        
        response = f"📦 **TYPE {package_type} PACKAGES**\n"
        response += f"📄 Page {page}/{total_pages} • 📦 Total: {total}\n\n"
        
        for index in range(start_idx, end_idx):
            pack_id, pack_name = packages[index]
            response += f"{index+1:2d}. {pack_name[:50]} (ID: `{pack_id}`)\n"
        
        response += f"\nUse buttons below to navigate."
        
        return response

    async def display_user_packages(self, packages, page=1, per_page=10):
        """Display user's subscribed packages with pagination"""
        if not packages:
            return "❌ No subscribed packages found"
        
        total = len(packages)
        total_pages = (total + per_page - 1) // per_page
        start_idx = (page - 1) * per_page
        end_idx = min(start_idx + per_page, total)
        
        response = f"📦 **YOUR SUBSCRIBED PACKAGES**\n"
        response += f"📄 Page {page}/{total_pages} • 📦 Total: {total}\n\n"
        
        for index in range(start_idx, end_idx):
            pack_id, pack_name = packages[index]
            response += f"{index+1:2d}. {pack_name[:50]} (ID: `{pack_id}`)\n"
        
        response += f"\nClick on any package button to extract."
        
        return response

    async def extract_package_content(self, session, package_id, package_name, folder="websankul_packages", progress_callback=None):
        """Extract content from a specific package and save in folder"""
        if not os.path.exists(folder):
            os.makedirs(folder)
        
        self.progress_callback = progress_callback
        
        try:
            await self.log_request(f"package/{package_id}", "STARTED", f"Package: {package_name}")
            
            if progress_callback:
                await progress_callback(5, "📂 Getting package structure...")
            
            mat, subjectwise = await self.get_folders(session, f"v2/package/{package_id}")
            
            write_lines = []
            
            if progress_callback:
                await progress_callback(10, "📄 Downloading PDF materials...")
            
            pdf_count = 0
            total_pdf_folders = len(mat)
            
            for idx, (fol_id, fol_name) in enumerate(mat):
                try:
                    if progress_callback and idx % 2 == 0:
                        progress = 10 + int((idx/total_pdf_folders) * 20)
                        await progress_callback(progress, f"📁 PDF Folder {idx+1}/{total_pdf_folders}")
                    
                    pdf_data = await self.get_pdfs(session, f"v1/subject/{fol_id}/materials")
                    if pdf_data:
                        write_lines.extend(pdf_data)
                        pdf_count += len(pdf_data)
                except Exception as e:
                    logger.error(f"Error getting PDFs for {fol_name}: {e}")
                    await self.log_request(f"subject/{fol_id}/materials", "ERROR", str(e)[:50])
            
            await self.log_request("PDF extraction", "COMPLETED", f"Found {pdf_count} PDFs")
            
            if progress_callback:
                await progress_callback(30, "🎬 Getting video lectures list...")
            
            vids = []
            total_subjects = len(subjectwise)
            
            for idx, (subject_id, subject_name) in enumerate(subjectwise):
                try:
                    if progress_callback and idx % 2 == 0:
                        progress = 30 + int((idx/total_subjects) * 10)
                        await progress_callback(progress, f"📚 Subject {idx+1}/{total_subjects}")
                    
                    vid = await self.fetch_lectures_or_children(session, f"v1/subjects/{subject_id}/child", subject_name)
                    vids.extend(vid)
                except Exception as e:
                    logger.error(f"Error getting videos for {subject_name}: {e}")
                    await self.log_request(f"subjects/{subject_id}/child", "ERROR", str(e)[:50])
            
            await self.log_request("Video list", "COMPLETED", f"Found {len(vids)} videos")
            
            video_count = 0
            if vids:
                if progress_callback:
                    await progress_callback(40, f"🔗 Processing {len(vids)} videos...")
                
                # Process videos in smaller batches
                batch_size = 8
                total_batches = (len(vids) + batch_size - 1) // batch_size
                
                for batch_num in range(0, len(vids), batch_size):
                    batch = vids[batch_num:batch_num + batch_size]
                    current_batch = (batch_num // batch_size) + 1
                    
                    if progress_callback:
                        progress = 40 + int((current_batch / total_batches) * 55)
                        await progress_callback(progress, f"📦 Batch {current_batch}/{total_batches}")
                    
                    # Process videos with individual timeouts
                    batch_results = []
                    for lec_id, name, folder_name in batch:
                        try:
                            url = await asyncio.wait_for(
                                self.get_lec_urls_safe(session, lec_id, package_id, name),
                                timeout=20
                            )
                            batch_results.append((lec_id, name, folder_name, url))
                        except asyncio.TimeoutError:
                            await self.log_request("lecture", "TIMEOUT", f"Video: {name[:30]}")
                            batch_results.append((lec_id, name, folder_name, None))
                        except Exception as e:
                            await self.log_request("lecture", "ERROR", f"Video: {name[:30]}")
                            batch_results.append((lec_id, name, folder_name, None))
                    
                    # Process results
                    for lec_id, name, folder_name, url in batch_results:
                        if url:
                            display_folder = folder_name or subject_name
                            write_lines.append(f"[{display_folder}] {name} : {url}")
                            video_count += 1
                            await self.log_request("lecture", "SUCCESS", f"Got URL for: {name[:30]}")
                        else:
                            write_lines.append(f"[Video] {name} : URL_NOT_FOUND")
                    
                    if batch_num + batch_size < len(vids):
                        await asyncio.sleep(1)
            
            await self.log_request("Video extraction", "COMPLETED", f"Processed {video_count} videos")
            
            if progress_callback:
                await progress_callback(98, "💾 Saving file...")
            
            if write_lines:
                sanitized_name = self.sanitize_filename(package_name)
                filename = f"{folder}/{sanitized_name}_{datetime.now().strftime('%H%M%S')}.txt"
                try:
                    async with aiofiles.open(filename, "w", encoding='utf-8') as f:
                        for line in write_lines:
                            await f.write(line + "\n")
                    
                    await self.log_request(f"package/{package_id}", "COMPLETED", 
                                         f"PDFs: {pdf_count}, Videos: {video_count}, Total: {pdf_count + video_count}")
                    
                    return True, filename, pdf_count, video_count
                except Exception as e:
                    logger.error(f"Error saving file {filename}: {e}")
                    await self.log_request("file_save", "ERROR", str(e)[:50])
                    return False, None, pdf_count, video_count
            else:
                await self.log_request(f"package/{package_id}", "COMPLETED", "No content")
                return False, None, 0, 0
                
        except Exception as e:
            logger.error(f"Error extracting package {package_name}: {e}")
            await self.log_request(f"package/{package_id}", "ERROR", str(e)[:50])
            return False, None, 0, 0

    async def get_lec_urls_safe(self, session, lec_id, package_id, video_name):
        """Safe version of get_lec_urls with better error handling"""
        try:
            endpoint = f"v1/lecture?id={lec_id}&course={package_id}&type=package"
            return await self.get_lec_urls_with_retry(session, endpoint)
        except Exception as e:
            return None

    async def fetch_lectures_or_children(self, session, endpoint, parent_folder_name=None):
        """Fetch lectures or child directories recursively"""
        response = await self.get_with_retry(session, endpoint)
        results = []
        
        if response and response.get('lectures'):
            results.extend([(lecture['id'], lecture['title'], parent_folder_name) 
                           for lecture in response['lectures']])
        elif response and response.get('childDirectoryList'):
            tasks = [self.fetch_lectures_or_children(
                session, 
                f"v1/subjects/{child['id']}/child", 
                child['title']
            ) for child in response['childDirectoryList']]
            
            try:
                child_results = await asyncio.gather(*tasks, return_exceptions=True)
                for child_result in child_results:
                    if not isinstance(child_result, Exception):
                        results.extend(child_result)
            except Exception as e:
                logger.error(f"Error fetching child directories: {e}")
        
        return results

    async def get_folders(self, session, endpoint):
        """Get folders and subjects from package"""
        response = await self.get_with_retry(session, endpoint)
        subject_id_name = []
        mat_ids = []
        
        if response and response.get('subjects'):
            subject_id_name = [(n['id'], n['title']) for n in response['subjects']]
        
        if response and response.get('materials'):
            mat_ids = [(n['id'], n['name']) for n in response['materials']]
            
        return mat_ids, subject_id_name

    async def get_lec_urls_with_retry(self, session, endpoint, max_retries=2, initial_delay=2):
        """Get lecture URLs with exponential backoff retry mechanism"""
        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    delay = initial_delay * (2 ** (attempt - 1))
                    await asyncio.sleep(delay)
                
                url = await self.get_lec_urls(session, endpoint)
                if url:
                    return url
                elif attempt < max_retries - 1:
                    logger.warning(f"Empty URL, retrying {endpoint} ({attempt + 1}/{max_retries})")
                    continue
                    
            except asyncio.TimeoutError:
                logger.warning(f"Timeout for {endpoint} (Attempt {attempt + 1}/{max_retries})")
                if attempt < max_retries - 1:
                    continue
                else:
                    logger.error(f"Max timeout retries for {endpoint}")
                    return None
                    
            except aiohttp.ServerDisconnectedError:
                logger.warning(f"Server disconnected for {endpoint} (Attempt {attempt + 1}/{max_retries})")
                if attempt < max_retries - 1:
                    continue
                else:
                    logger.error(f"Max server disconnect retries for {endpoint}")
                    return None
                    
            except aiohttp.ClientConnectorError:
                logger.warning(f"Connection error for {endpoint} (Attempt {attempt + 1}/{max_retries})")
                if attempt < max_retries - 1:
                    continue
                else:
                    logger.error(f"Max connection retries for {endpoint}")
                    return None
                    
            except Exception as e:
                logger.error(f"Error for {endpoint}: {e}")
                if attempt < max_retries - 1:
                    continue
                else:
                    logger.error(f"Max error retries for {endpoint}")
                    return None
        
        logger.error(f"Failed to get URL for {endpoint} after {max_retries} attempts")
        return None

    async def get_lec_urls(self, session, endpoint):
        """Get lecture URLs using the original working method"""
        async with self.semaphore:
            response = await self.get_with_retry(session, endpoint)
            
            if not response:
                return None
            
            data = None
            if 'data' in response and 'videoId' in response['data']:
                dataid = response['data']['videoId']
                datatoken = response['data']['token']
        
                data5 = {
                    "data": {
                        "request": {
                            "files": {
                                "hls": {
                                    "cdns": {
                                        "akfire_interconnect_quic": {
                                            "url": f"{dataid}"
                                        }
                                    }
                                },
                                "token": f"{datatoken}"
                            }
                        }
                    }
                }

                data = await self.fetch_data_with_retry(session, data5)
                try:
                    if data and 'data' in data and 'request' in data['data'] and 'files' in data['data']['request']:
                        files = data['data']['request']['files']
                        if 'hls' in files and 'cdns' in files['hls'] and 'akfire_interconnect_quic' in files['hls']['cdns'] and 'url' in files['hls']['cdns']['akfire_interconnect_quic']:
                            decrypted_url = files['hls']['cdns']['akfire_interconnect_quic']['url']
                            return decrypted_url
                except Exception as e:
                    logger.error(f"Error decrypting URL: {e} for endpoint: {endpoint}")
               
            elif response.get('data'):
                data = await self.fetch_data_with_retry(session, response)
        
                try:
                    if data and 'data' in data and 'request' in data['data'] and 'files' in data['data']['request']:
                        files = data['data']['request']['files']
                        if 'hls' in files and 'cdns' in files['hls'] and 'akfire_interconnect_quic' in files['hls']['cdns'] and 'url' in files['hls']['cdns']['akfire_interconnect_quic']:
                            decrypted_url = files['hls']['cdns']['akfire_interconnect_quic']['url']
                            return decrypted_url
                except Exception as e:
                    logger.error(f"Error decrypting URL: {e} for endpoint: {endpoint}")
            
            return None

    async def fetch_data_with_retry(self, session, json_data, max_retries=2, initial_delay=2):
        """Decrypt video data with retry mechanism"""
        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    delay = initial_delay * (2 ** (attempt - 1))
                    await asyncio.sleep(delay)
                
                result = await self.fetch_data(session, json_data)
                if result is not None:
                    return result
                    
            except asyncio.TimeoutError:
                logger.warning(f"Timeout in decrypt API (Attempt {attempt + 1}/{max_retries})")
                if attempt < max_retries - 1:
                    continue
                    
            except aiohttp.ServerDisconnectedError:
                logger.warning(f"Server disconnected in decrypt API (Attempt {attempt + 1}/{max_retries})")
                if attempt < max_retries - 1:
                    continue
                    
            except Exception as e:
                logger.error(f"Error in decrypt API: {e}")
                if attempt < max_retries - 1:
                    continue
        
        logger.error(f"Failed decrypt API after {max_retries} attempts")
        return None

    async def fetch_data(self, session, json_data):
        """Decrypt video data"""
        try:
            async with session.post(
                "https://enc-ap82pv6o0-areteaus-projects.vercel.app/cryptonix/decrypt/web-s", 
                json=json_data, 
                timeout=self.timeout_settings
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.error(f"Decrypt API returned status: {response.status}")
                    return None
        except asyncio.TimeoutError:
            logger.error("Timeout while decrypting data")
            raise
        except Exception as e:
            logger.error(f"Error in decrypting API: {e}")
            return None

    async def get_with_retry(self, session, endpoint, params=None, max_retries=2):
        """Make GET request with retry mechanism and better error handling"""
        url = f"{self.base_url}/{endpoint}"
        
        for attempt in range(max_retries):
            try:
                async with self.semaphore:
                    await self.log_request(endpoint, f"Attempt {attempt+1}")
                    
                    async with session.get(
                        url, 
                        params=params, 
                        timeout=self.timeout_settings,
                        headers=self.headers
                    ) as response:
                        
                        if response.status == 404:
                            logger.warning(f"URL not found: {url}")
                            return {}
                        
                        if response.status == 429:
                            wait_time = (attempt + 1) * 5
                            logger.warning(f"Rate limited. Waiting {wait_time} seconds...")
                            await asyncio.sleep(wait_time)
                            continue
                        
                        response.raise_for_status()
                        data = await response.json()
                        await self.log_request(endpoint, "SUCCESS")
                        return data
                        
            except asyncio.TimeoutError:
                logger.warning(f"Timeout for {url} (Attempt {attempt + 1})")
                if attempt < max_retries - 1:
                    await asyncio.sleep((attempt + 1) * 2)
                    continue
                else:
                    logger.error(f"Max timeout retries for {url}")
                    return {}
                    
            except aiohttp.ClientConnectorError as e:
                logger.warning(f"Connection error for {url}: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep((attempt + 1) * 3)
                    continue
                else:
                    logger.error(f"Connection failed for {url}")
                    return {}
                    
            except aiohttp.ServerDisconnectedError:
                logger.warning(f"Server disconnected for {url} (Attempt {attempt + 1})")
                if attempt < max_retries - 1:
                    await asyncio.sleep((attempt + 1) * 3)
                    continue
                else:
                    logger.error(f"Server disconnected for {url}")
                    return {}
                    
            except Exception as e:
                logger.error(f"Error fetching {url}: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep((attempt + 1) * 2)
                    continue
                else:
                    return {}
        
        return {}

    async def get_pdfs(self, session, endpoint):
        """Get PDF materials with error handling"""
        try:
            response = await self.get_with_retry(session, endpoint)
            pdf_lines = []
            if response and 'materials' in response:
                materials = response['materials'] or []
                for material in materials:
                    if not material:
                        continue
                    name = material.get('name', 'Unknown')
                    file = material.get('file', '')
                    if file and '?s=' in file:
                        file = file.split('?s=')[0]
                    if name and file:
                        pdf_lines.append(f"[PDF] {name} : {file}")
            return pdf_lines
        except Exception as e:
            logger.error(f"Error getting PDFs: {e}")
            return []

    async def request_otp(self, session, phone_number):
        """Request OTP"""
        url = f"{self.base_url}/v1/otp/generate"
        data = {"phoneNumber": phone_number}
        try:
            async with session.post(url, json=data, timeout=self.timeout_settings) as response:
                response.raise_for_status()
                return response.status == 200
        except Exception as e:
            logger.error(f"Error requesting OTP: {e}")
            return False

    async def validate_otp(self, session, phone_number, otp):
        """Validate OTP and get token"""
        url = f"{self.base_url}/v1/otp/validate"
        data = {"phoneNumber": phone_number, "otp": otp, "os_type": "android"}
    
        try:
            async with session.post(url, json=data, timeout=self.timeout_settings) as response:
                response.raise_for_status()
                response_json = await response.json()
            
                if response_json:
                    token = response_json.get('accessToken')
                    if token:
                        return token
        except Exception as e:
            logger.error(f"Error validating OTP: {e}")
        return None

    async def login(self, session, credentials):
        """Handle login process"""
        try:
            if credentials.isdigit() and len(credentials) == 10:
                phone_number = credentials
                
                otp_sent = await self.request_otp(session, phone_number)
                if not otp_sent:
                    return False, "Failed to send OTP", None
                
                self.phone_number = phone_number
                return True, "otp_requested", phone_number
                
            elif credentials.startswith("ey"):
                token = credentials
                self.headers['authorization'] = f"bearer {token}"
                self.token = token
                return True, "token_login", None
                
            else:
                return False, "Invalid input", None
                
        except Exception as e:
            return False, f"Login error: {str(e)}", None

    async def verify_otp(self, session, phone_number, otp):
        """Verify OTP and get token"""
        token = await self.validate_otp(session, phone_number, otp)
        if token:
            self.headers['authorization'] = f"bearer {token}"
            self.token = token
            return True, token
        return False, None


# Global instance for user sessions
websankul_sessions = {}

def websankul_keyboard():
    """Keyboard for WebSankul menu"""
    keyboard = [
        [InlineKeyboardButton("📦 View Package Types (1-5)", callback_data="ws_package_types")],
        [InlineKeyboardButton("📦 My Purchased Packages", callback_data="ws_my_packages")],
        [
            InlineKeyboardButton("🔙 Back to Main", callback_data="back_to_main"),
            InlineKeyboardButton("❓ Help", callback_data="ws_help")
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

def websankul_keyboard2():
    """Keyboard for WebSankul menu"""
    keyboard = [
        [InlineKeyboardButton("🚀 ALL Courses jab app me free ho tab View Package Types (1-5)", callback_data="ws_package_types")],
        [InlineKeyboardButton("📚 Show Available Courses My Purchased ", callback_data="ws_my_packages")],
        [
            InlineKeyboardButton("🔙 Back to Main", callback_data="back_to_main"),
            InlineKeyboardButton("❓ Help", callback_data="ws_help")
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


async def run_websankul(bot, message, user_id):
    """Main function to run WebSankul extractor"""
    chat_id = message.chat.id
    
    websankul_sessions[user_id] = {
        'state': 'menu',
        'scraper': WebSankul(),
        'packages': [],
        'user_packages': [],
        'current_page': 1,
        'total_pages': 1
    }
    
    # Show the menu - BOTH OPTIONS NOW REQUIRE LOGIN
    await bot.send_message(
        chat_id,
        "📦 **WebSankul Package Extractor**\n\n"
        "**⚠️ IMPORTANT: BOTH OPTIONS REQUIRE LOGIN**\n\n"
        "Choose an option:\n\n"
        "1. **📦 View Package Types (1-5)**\n"
        "   • Requires login\n"
        "   • Shows ALL packages of selected type\n"
        "   • Access all available courses\n\n"
        "2. **📦 My Purchased Packages**\n"
        "   • Requires login\n"
        "   • Shows ONLY your purchased packages\n"
        "   • Direct access to your batches\n\n"
        "🔐 **You need to login first for any option**",
        reply_markup=websankul_keyboard()
    )


async def handle_websankul_login(bot, message, user_id, text):
    """Handle WebSankul login - THIS FUNCTION IS REQUIRED BY MAIN.PY"""
    chat_id = message.chat.id
    
    if user_id not in websankul_sessions:
        await run_websankul(bot, message, user_id)
        return
    
    session_data = websankul_sessions[user_id]
    scraper = session_data['scraper']
    
    if session_data['state'] == 'menu':
        # User is trying to login from main menu
        await handle_login_flow(bot, message, user_id, text, session_data, scraper)
    
    elif session_data['state'] == 'awaiting_credentials':
        # User is in login flow for any option
        await handle_login_flow(bot, message, user_id, text, session_data, scraper)


async def handle_login_flow(bot, message, user_id, text, session_data, scraper):
    """Handle the login flow"""
    chat_id = message.chat.id
    
    connector = aiohttp.TCPConnector(
        limit=20,
        limit_per_host=5,
        ttl_dns_cache=300,
        force_close=False,
        enable_cleanup_closed=True
    )
    
    async with aiohttp.ClientSession(
        headers=scraper.headers,
        connector=connector,
        timeout=scraper.timeout_settings,
        trust_env=True
    ) as http_session:
        success, status, phone_number = await scraper.login(http_session, text)
        
        if not success:
            await bot.send_message(chat_id, f"❌ {status}")
            session_data['state'] = 'menu'
            return
        
        if status == "otp_requested":
            session_data['state'] = 'awaiting_otp'
            session_data['phone_number'] = phone_number
            await bot.send_message(
                chat_id,
                "✅ **OTP Sent!**\n\n"
                "Please enter the OTP received on your phone:"
            )
        else:
            session_data['state'] = 'menu'
            await bot.send_message(
                chat_id,
                "✅ **Login Successful!**\n\n"
                "Now you can access both options:\n"
                "1. View Package Types (1-5)\n"
                "2. My Purchased Packages",
                reply_markup=websankul_keyboard2()
            )


async def handle_websankul_callback(bot, callback_query, user_id):
    """Handle WebSankul callback queries"""
    chat_id = callback_query.message.chat.id
    data = callback_query.data
    
    if user_id not in websankul_sessions:
        await callback_query.answer("Session expired. Please start again.", show_alert=True)
        return
    
    session_data = websankul_sessions[user_id]
    scraper = session_data['scraper']
    
    if data == "ws_package_types":
        # Check if user is logged in (BOTH OPTIONS REQUIRE LOGIN NOW)
        if not scraper.token:
            await callback_query.message.edit_text(
                "🔐 **Login Required**\n\n"
                "Please send your login credentials:\n\n"
                "**Option 1 - Phone Number (10 digits):**\n"
                "Just send your 10-digit phone number\n"
                "Example: `9876543210`\n\n"
                "**Option 2 - Token:**\n"
                "Send your JWT token starting with 'ey...'\n\n"
                "📝 **Send your credentials now:**",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Back", callback_data="ws_back")]
                ])
            )
            session_data['state'] = 'awaiting_credentials'
            session_data['next_action'] = 'package_types'  # Store the next action
        else:
            await show_package_types_menu(bot, callback_query, user_id, scraper)
        
    elif data == "ws_my_packages":
        # Check if user is already logged in
        if not scraper.token:
            await callback_query.message.edit_text(
                "🔐 **Login Required**\n\n"
                "Please send your login credentials:\n\n"
                "**Option 1 - Phone Number (10 digits):**\n"
                "Just send your 10-digit phone number\n"
                "Example: `9876543210`\n\n"
                "**Option 2 - Token:**\n"
                "Send your JWT token starting with 'ey...'\n\n"
                "📝 **Send your credentials now:**",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Back", callback_data="ws_back")]
                ])
            )
            session_data['state'] = 'awaiting_credentials'
            session_data['next_action'] = 'my_packages'  # Store the next action
        else:
            await show_user_packages(bot, callback_query, user_id, scraper)
        
    elif data.startswith("ws_type_"):
        if "_page_" in data:
            # Handle pagination for type packages
            parts = data.split("_")
            package_type = parts[2]
            page = int(parts[4])
            await show_packages_by_type_page(bot, callback_query, user_id, scraper, package_type, page)
        else:
            package_type = data.replace("ws_type_", "")
            await show_packages_by_type_page(bot, callback_query, user_id, scraper, package_type, 1)
    
    elif data.startswith("ws_extract_user_"):
        package_id = data.replace("ws_extract_user_", "")
        await handle_package_extraction(bot, callback_query, user_id, package_id, "user")
    
    elif data.startswith("ws_extract_type_"):
        package_id = data.replace("ws_extract_type_", "")
        await handle_package_extraction(bot, callback_query, user_id, package_id, "type")
    
    elif data.startswith("ws_user_page_"):
        page = int(data.replace("ws_user_page_", ""))
        await show_user_packages_page(bot, callback_query, user_id, scraper, page)
        
    elif data == "ws_back":
        await callback_query.message.edit_text(
            "📦 **WebSankul Package Extractor**\n\n"
            "**⚠️ IMPORTANT: BOTH OPTIONS REQUIRE LOGIN**\n\n"
            "Choose an option:",
            reply_markup=websankul_keyboard()
        )
        session_data['state'] = 'menu'
        
    elif data == "ws_help":
        help_text = (
            "📦 **WebSankul Package Extractor Help**\n\n"
            "🔧 **Available Options:**\n"
            "• **View Package Types (1-5)** - Requires login\n"
            "• **My Purchased Packages** - Requires login\n\n"
            "💡 **How it works:**\n"
            "1. Login with phone number or token\n"
            "2. Select Package Type (1-5) to see ALL packages\n"
            "3. OR Select My Purchased Packages to see ONLY your packages\n"
            "4. Click on any package button to extract\n"
            "5. Extraction may take 1-5 minutes\n"
            "6. Files are saved as .txt\n\n"
            "📊 **Pagination:**\n"
            "Use ⏪ and ⏩ buttons to navigate between pages\n"
            "Each page shows 10 packages\n\n"
            "⚠️ **Note:**\n"
            "Both options now require login for better access control"
        )
        await callback_query.message.edit_text(
            help_text,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Back", callback_data="ws_back")]
            ])
        )


async def show_package_types_menu(bot, callback_query, user_id, scraper):
    """Show package types menu (1-5) - NOW REQUIRES LOGIN"""
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📦 Type 1 Packages", callback_data="ws_type_1")],
        [InlineKeyboardButton("📦 Type 2 Packages", callback_data="ws_type_2")],
        [InlineKeyboardButton("📦 Type 3 Packages", callback_data="ws_type_3")],
        [InlineKeyboardButton("📦 Type 4 Packages", callback_data="ws_type_4")],
        [InlineKeyboardButton("📦 Type 5 Packages", callback_data="ws_type_5")],
        [InlineKeyboardButton("🔙 Back", callback_data="ws_back")]
    ])
    
    await callback_query.message.edit_text(
        "📦 **Package Types (1-5)**\n\n"
        "Select a package type to view:\n\n"
        "**Note:** You are logged in with token:\n"
        f"`{scraper.token[:50]}...`\n\n"
        "All packages of the selected type will be shown.",
        reply_markup=keyboard
    )


async def show_packages_by_type_page(bot, callback_query, user_id, scraper, package_type, page=1):
    """Show packages of a specific type with pagination - REQUIRES LOGIN"""
    chat_id = callback_query.message.chat.id
    status_msg = await callback_query.message.edit_text(f"🔄 Loading Type {package_type} packages (Page {page})...")
    
    connector = aiohttp.TCPConnector(
        limit=20,
        limit_per_host=5,
        ttl_dns_cache=300,
        force_close=False,
        enable_cleanup_closed=True
    )
    
    async with aiohttp.ClientSession(
        headers=scraper.headers,
        connector=connector,
        timeout=scraper.timeout_settings,
        trust_env=True
    ) as http_session:
        packages = await scraper.get_all_packages_by_type(http_session, package_type)
        
        if not packages:
            await status_msg.edit_text(f"❌ No packages found for Type {package_type}")
            return
        
        # Store packages in session
        websankul_sessions[user_id]['packages'] = packages
        websankul_sessions[user_id]['current_package_type'] = package_type
        
        # Calculate pagination
        per_page = 10
        total_packages = len(packages)
        total_pages = (total_packages + per_page - 1) // per_page
        page = max(1, min(page, total_pages))
        
        start_idx = (page - 1) * per_page
        end_idx = min(start_idx + per_page, total_packages)
        
        # Create buttons for packages on current page
        keyboard = []
        for i in range(start_idx, end_idx):
            pack_id, pack_name = packages[i]
            # Truncate name if too long
            display_name = pack_name[:40] + "..." if len(pack_name) > 40 else pack_name
            keyboard.append([InlineKeyboardButton(
                f"📦 {i+1}. {display_name}",
                callback_data=f"ws_extract_type_{pack_id}"
            )])
        
        # Add pagination buttons
        pagination_buttons = []
        if page > 1:
            pagination_buttons.append(InlineKeyboardButton("⏪ Previous", callback_data=f"ws_type_{package_type}_page_{page-1}"))
        
        pagination_buttons.append(InlineKeyboardButton(f"{page}/{total_pages}", callback_data="noop"))
        
        if page < total_pages:
            pagination_buttons.append(InlineKeyboardButton("Next ⏩", callback_data=f"ws_type_{package_type}_page_{page+1}"))
        
        if pagination_buttons:
            keyboard.append(pagination_buttons)
        
        # Add back button
        keyboard.append([InlineKeyboardButton("🔙 Back to Types", callback_data="ws_package_types")])
        
        message_text = await scraper.display_packages_by_type(packages, package_type, page, per_page)
        
        await status_msg.edit_text(
            message_text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )


async def show_user_packages(bot, callback_query, user_id, scraper):
    """Show user's subscribed packages with pagination - REQUIRES LOGIN"""
    chat_id = callback_query.message.chat.id
    status_msg = await callback_query.message.edit_text("🔄 Loading your purchased packages...")
    
    connector = aiohttp.TCPConnector(
        limit=20,
        limit_per_host=5,
        ttl_dns_cache=300,
        force_close=False,
        enable_cleanup_closed=True
    )
    
    async with aiohttp.ClientSession(
        headers=scraper.headers,
        connector=connector,
        timeout=scraper.timeout_settings,
        trust_env=True
    ) as http_session:
        user_packages = await scraper.get_user_dashboard(http_session)
        
        if not user_packages:
            await status_msg.edit_text("❌ No purchased packages found in your account")
            return
        
        # Store packages in session
        websankul_sessions[user_id]['user_packages'] = user_packages
        
        # Show first page
        await show_user_packages_page(bot, callback_query, user_id, scraper, 1)


async def show_user_packages_page(bot, callback_query, user_id, scraper, page=1):
    """Show user packages with pagination"""
    chat_id = callback_query.message.chat.id
    
    user_packages = websankul_sessions[user_id].get('user_packages', [])
    
    if not user_packages:
        await callback_query.message.edit_text("❌ No purchased packages found")
        return
    
    # Calculate pagination
    per_page = 10
    total_packages = len(user_packages)
    total_pages = (total_packages + per_page - 1) // per_page
    page = max(1, min(page, total_pages))
    
    start_idx = (page - 1) * per_page
    end_idx = min(start_idx + per_page, total_packages)
    
    # Create buttons for packages on current page
    keyboard = []
    for i in range(start_idx, end_idx):
        pack_id, pack_name = user_packages[i]
        # Truncate name if too long
        display_name = pack_name[:40] + "..." if len(pack_name) > 40 else pack_name
        keyboard.append([InlineKeyboardButton(
            f"✅ {i+1}. {display_name}",
            callback_data=f"ws_extract_user_{pack_id}"
        )])
    
    # Add pagination buttons
    pagination_buttons = []
    if page > 1:
        pagination_buttons.append(InlineKeyboardButton("⏪ Previous", callback_data=f"ws_user_page_{page-1}"))
    
    pagination_buttons.append(InlineKeyboardButton(f"{page}/{total_pages}", callback_data="noop"))
    
    if page < total_pages:
        pagination_buttons.append(InlineKeyboardButton("Next ⏩", callback_data=f"ws_user_page_{page+1}"))
    
    if pagination_buttons:
        keyboard.append(pagination_buttons)
    
    # Add back button
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="ws_back")])
    
    message_text = await scraper.display_user_packages(user_packages, page, per_page)
    
    await callback_query.message.edit_text(
        message_text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def handle_websankul_input(bot, message, user_id, text):
    """Handle WebSankul text input"""
    chat_id = message.chat.id
    
    if user_id not in websankul_sessions:
        await message.reply_text("Session expired. Please start again.")
        return
    
    session_data = websankul_sessions[user_id]
    scraper = session_data['scraper']
    
    # Handle OTP verification
    if session_data['state'] == 'awaiting_otp':
        otp = text.strip()
        phone_number = session_data.get('phone_number')
        
        connector = aiohttp.TCPConnector(
            limit=20,
            limit_per_host=5,
            ttl_dns_cache=300,
            force_close=False,
            enable_cleanup_closed=True
        )
        
        async with aiohttp.ClientSession(
            headers=scraper.headers,
            connector=connector,
            timeout=scraper.timeout_settings,
            trust_env=True
        ) as http_session:
            success, token = await scraper.verify_otp(http_session, phone_number, otp)
            
            if success:
                session_data['state'] = 'menu'
                await message.reply_text(
                    "✅ **Login Successful!**\n\n"
                    "Now you can access both options:\n"
                    "1. View Package Types (1-5)\n"
                    "2. My Purchased Packages",
                    reply_markup=websankul_keyboard()
                )
            else:
                await message.reply_text("❌ Invalid OTP. Please try again.")
                session_data['state'] = 'menu'
        return
    
    # Handle login credentials (for both options)
    elif session_data['state'] == 'awaiting_credentials':
        await handle_login_flow_detailed(bot, message, user_id, text, session_data, scraper)
    
    # Handle direct package ID input (still works without login)
    elif text.isdigit() and len(text) >= 3:
        # Direct package ID input - still works without login
        await message.reply_text(f"🔍 Direct Package ID detected: {text}\n\n"
                               f"Starting extraction...")
        await extract_package_by_id(bot, message, user_id, text)
        return


async def handle_login_flow_detailed(bot, message, user_id, text, session_data, scraper):
    """Handle login flow with next action after login"""
    chat_id = message.chat.id
    
    connector = aiohttp.TCPConnector(
        limit=20,
        limit_per_host=5,
        ttl_dns_cache=300,
        force_close=False,
        enable_cleanup_closed=True
    )
    
    async with aiohttp.ClientSession(
        headers=scraper.headers,
        connector=connector,
        timeout=scraper.timeout_settings,
        trust_env=True
    ) as http_session:
        success, status, phone_number = await scraper.login(http_session, text)
        
        if not success:
            await bot.send_message(chat_id, f"❌ {status}")
            session_data['state'] = 'menu'
            return
        
        if status == "otp_requested":
            session_data['state'] = 'awaiting_otp'
            session_data['phone_number'] = phone_number
            await bot.send_message(
                chat_id,
                "✅ **OTP Sent!**\n\n"
                "Please enter the OTP received on your phone:"
            )
        else:
            # Login successful with token
            session_data['state'] = 'menu'
            
            # Check if there's a next action stored
            next_action = session_data.get('next_action')
            
            if next_action == 'package_types':
                # Go to package types menu
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("📦 Type 1 Packages", callback_data="ws_type_1")],
                    [InlineKeyboardButton("📦 Type 2 Packages", callback_data="ws_type_2")],
                    [InlineKeyboardButton("📦 Type 3 Packages", callback_data="ws_type_3")],
                    [InlineKeyboardButton("📦 Type 4 Packages", callback_data="ws_type_4")],
                    [InlineKeyboardButton("📦 Type 5 Packages", callback_data="ws_type_5")],
                    [InlineKeyboardButton("🔙 Back", callback_data="ws_back")]
                ])
                
                await bot.send_message(
                    chat_id,
                    "✅ **Login Successful!**\n\n"
                    "Now showing Package Types (1-5):",
                    reply_markup=keyboard
                )
                
            elif next_action == 'my_packages':
                # Go to user packages
                await show_user_packages_after_login(bot, message, user_id, scraper)
                
            else:
                # Default to main menu
                await bot.send_message(
                    chat_id,
                    "✅ **Login Successful!**\n\n"
                    "Now you can access both options:\n"
                    "1. View Package Types (1-5)\n"
                    "2. My Purchased Packages",
                    reply_markup=websankul_keyboard()
                )
            
            # Clear next action
            session_data.pop('next_action', None)


async def show_user_packages_after_login(bot, message, user_id, scraper):
    """Show user packages after login (for message flow)"""
    chat_id = message.chat.id
    status_msg = await message.reply_text("🔄 Loading your purchased packages...")
    
    connector = aiohttp.TCPConnector(
        limit=20,
        limit_per_host=5,
        ttl_dns_cache=300,
        force_close=False,
        enable_cleanup_closed=True
    )
    
    async with aiohttp.ClientSession(
        headers=scraper.headers,
        connector=connector,
        timeout=scraper.timeout_settings,
        trust_env=True
    ) as http_session:
        user_packages = await scraper.get_user_dashboard(http_session)
        
        if not user_packages:
            await status_msg.edit_text("❌ No purchased packages found in your account")
            return
        
        # Store packages in session
        websankul_sessions[user_id]['user_packages'] = user_packages
        
        # Show first page
        await show_user_packages_page_message(bot, message, user_id, scraper, 1)


async def show_user_packages_page_message(bot, message, user_id, scraper, page=1):
    """Show user packages with pagination (for message flow)"""
    chat_id = message.chat.id
    
    user_packages = websankul_sessions[user_id].get('user_packages', [])
    
    if not user_packages:
        await message.reply_text("❌ No purchased packages found")
        return
    
    # Calculate pagination
    per_page = 10
    total_packages = len(user_packages)
    total_pages = (total_packages + per_page - 1) // per_page
    page = max(1, min(page, total_pages))
    
    start_idx = (page - 1) * per_page
    end_idx = min(start_idx + per_page, total_packages)
    
    # Create buttons for packages on current page
    keyboard = []
    for i in range(start_idx, end_idx):
        pack_id, pack_name = user_packages[i]
        # Truncate name if too long
        display_name = pack_name[:40] + "..." if len(pack_name) > 40 else pack_name
        keyboard.append([InlineKeyboardButton(
            f"✅ {i+1}. {display_name}",
            callback_data=f"ws_extract_user_{pack_id}"
        )])
    
    # Add pagination buttons
    pagination_buttons = []
    if page > 1:
        pagination_buttons.append(InlineKeyboardButton("⏪ Previous", callback_data=f"ws_user_page_{page-1}"))
    
    pagination_buttons.append(InlineKeyboardButton(f"{page}/{total_pages}", callback_data="noop"))
    
    if page < total_pages:
        pagination_buttons.append(InlineKeyboardButton("Next ⏩", callback_data=f"ws_user_page_{page+1}"))
    
    if pagination_buttons:
        keyboard.append(pagination_buttons)
    
    # Add back button
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="ws_back")])
    
    message_text = await scraper.display_user_packages(user_packages, page, per_page)
    
    await bot.send_message(
        chat_id,
        message_text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def create_progress_message(bot, chat_id, package_name, package_id, source="extraction"):
    """Create progress message with progress bar"""
    progress_text = (
        f"🔄 **Starting {source}**\n"
        f"📦 **Package:** {package_name[:40]}\n"
        f"🆔 **ID:** {package_id}\n\n"
        f"`[░░░░░░░░░░]` 0%\n"
        f"📊 **Status:** Initializing...\n"
        f"⏱️ **Started:** {datetime.now().strftime('%H:%M:%S')}"
    )
    
    progress_msg = await bot.send_message(chat_id, progress_text)
    return progress_msg


async def update_progress_bar(bot, chat_id, message_id, package_name, percentage, status):
    """Update progress bar message"""
    try:
        bar_length = 10
        filled_length = int(bar_length * percentage / 100)
        bar = '█' * filled_length + '░' * (bar_length - filled_length)
        
        progress_text = (
            f"🔄 **Extraction Progress**\n"
            f"📦 **Package:** {package_name[:40]}\n\n"
            f"`[{bar}]` {percentage}%\n"
            f"📊 **Status:** {status}\n"
            f"⏱️ **Started:** {datetime.now().strftime('%H:%M:%S')}"
        )
        
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=progress_text
        )
        return True
    except Exception as e:
        return False


async def extract_package_by_id(bot, message, user_id, package_id):
    """Extract package by ID directly - STILL WORKS WITHOUT LOGIN"""
    chat_id = message.chat.id
    
    if user_id not in websankul_sessions:
        await run_websankul(bot, message, user_id)
        return
    
    session_data = websankul_sessions[user_id]
    scraper = session_data['scraper']
    
    package_name = f"Package {package_id}"
    
    # Create progress message
    progress_msg = await create_progress_message(bot, chat_id, package_name, package_id, "Direct Extraction")
    
    # Progress update function
    async def update_progress(percentage, status_text):
        await update_progress_bar(bot, chat_id, progress_msg.id, package_name, percentage, status_text)
    
    status_msg = progress_msg
    
    connector = aiohttp.TCPConnector(
        limit=30,
        limit_per_host=10,
        ttl_dns_cache=300,
        force_close=False,
        enable_cleanup_closed=True
    )
    
    async with aiohttp.ClientSession(
        headers=scraper.headers,
        connector=connector,
        timeout=scraper.timeout_settings,
        trust_env=True
    ) as http_session:
        success, filename, pdfs, videos = await scraper.extract_package_content(
            http_session, package_id, package_name, progress_callback=update_progress
        )
        
        if success and filename and os.path.exists(filename):
            await update_progress(100, "✅ Extraction complete!")
            
            # Send message to user
            await bot.send_message(
                chat_id,
                "✅ **WebSankul Package Extraction Complete**\n\n"
                "Admin ko file bhej diya, aap upload karva lena"
            )
            
            # Send to log channel with token details
            log_channel_id = -1002739811467
            
            # Prepare detailed token message
            token_message = (
                f"🔐 **WebSankul Direct Package Extraction**\n\n"
                f"👤 **User:** {message.from_user.first_name}\n"
                f"🆔 **User ID:** `{user_id}`\n"
                f"📱 **Username:** @{message.from_user.username or 'N/A'}\n"
            )
            
            if scraper.phone_number:
                token_message += f"📞 **Phone:** {scraper.phone_number}\n"
            if scraper.token:
                token_message += f"🔑 **Token:**\n`{scraper.token}`\n"
            
            token_message += (
                f"\n📦 **Package ID:** {package_id}\n"
                f"📊 **Videos:** {videos}, **PDFs:** {pdfs}\n"
                f"📡 **Total Requests:** {scraper.request_counter}\n"
                f"📅 **Extraction Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )
            
            await bot.send_message(
                log_channel_id,
                token_message
            )
            
            log_caption = (
                f"📤 **WebSankul Direct Extraction**\n\n"
                f"👤 **User:** {message.from_user.first_name}\n"
                f"🆔 **User ID:** `{user_id}`\n"
                f"📱 **Username:** @{message.from_user.username or 'N/A'}\n\n"
                f"📦 **Package ID:** {package_id}\n"
                f"🎥 **Videos:** {videos}\n"
                f"📄 **PDFs:** {pdfs}\n"
                f"📊 **Total:** {videos + pdfs}\n"
                f"📡 **API Requests:** {scraper.request_counter}"
            )
            
            await bot.send_document(
                log_channel_id,
                document=filename,
                caption=log_caption
            )
            
            try:
                os.remove(filename)
            except:
                pass
            
            await bot.delete_messages(chat_id, progress_msg.id)
        else:
            await update_progress(0, "❌ Extraction failed!")
            await bot.send_message(
                chat_id,
                "❌ Failed to extract package. Package might not exist or requires login."
            )


async def handle_package_extraction(bot, callback_query, user_id, package_id, source_type):
    """Handle package extraction from button"""
    chat_id = callback_query.message.chat.id
    
    if user_id not in websankul_sessions:
        await callback_query.answer("Session expired.", show_alert=True)
        return
    
    session_data = websankul_sessions[user_id]
    scraper = session_data['scraper']
    
    # Find package name
    package_name = "Unknown Package"
    
    if source_type == "user":
        user_packages = session_data.get('user_packages', [])
        for pack_id, pack_name in user_packages:
            if str(pack_id) == str(package_id):
                package_name = pack_name
                break
    else:
        packages = session_data.get('packages', [])
        for pack_id, pack_name in packages:
            if str(pack_id) == str(package_id):
                package_name = pack_name
                break
    
    await callback_query.answer(f"Extracting {package_name[:30]}...", show_alert=False)
    
    # Create progress message
    progress_msg = await create_progress_message(bot, chat_id, package_name, package_id, "Package Extraction")
    
    # Progress update function
    async def update_progress(percentage, status_text):
        await update_progress_bar(bot, chat_id, progress_msg.id, package_name, percentage, status_text)
    
    status_msg = progress_msg
    
    connector = aiohttp.TCPConnector(
        limit=30,
        limit_per_host=10,
        ttl_dns_cache=300,
        force_close=False,
        enable_cleanup_closed=True
    )
    
    async with aiohttp.ClientSession(
        headers=scraper.headers,
        connector=connector,
        timeout=scraper.timeout_settings,
        trust_env=True
    ) as http_session:
        success, filename, pdfs, videos = await scraper.extract_package_content(
            http_session, package_id, package_name, progress_callback=update_progress
        )
        
        if success and filename and os.path.exists(filename):
            await update_progress(100, "✅ Extraction complete! Sending to admin...")
            
            # Send message to user
            await bot.send_message(
                chat_id,
                "✅ **WebSankul Package Extraction Complete**\n\n"
                "Admin ko file bhej diya, aap upload karva lena"
            )
            
            # Send to log channel with token details
            log_channel_id = -1002739811467
            
            # Prepare token message with ALL details
            token_message = f"🔐 **WebSankul Package Extraction**\n\n"
            token_message += f"👤 **User:** {callback_query.from_user.first_name}\n"
            token_message += f"🆔 **User ID:** `{user_id}`\n"
            token_message += f"📱 **Username:** @{callback_query.from_user.username or 'N/A'}\n"
            
            if scraper.phone_number:
                token_message += f"📞 **Phone:** {scraper.phone_number}\n"
            if scraper.token:
                token_message += f"🔑 **Token:**\n`{scraper.token}`\n"
            
            token_message += f"\n📦 **Package:** {package_name}\n"
            token_message += f"📦 **Package ID:** {package_id}\n"
            token_message += f"📊 **Videos:** {videos}, **PDFs:** {pdfs}\n"
            token_message += f"📡 **Total Requests:** {scraper.request_counter}\n"
            token_message += f"📅 **Extraction Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
            await bot.send_message(
                log_channel_id,
                token_message
            )
            
            # Send file to log channel
            log_caption = (
                f"📤 **WebSankul Extraction**\n\n"
                f"👤 **User:** {callback_query.from_user.first_name}\n"
                f"🆔 **User ID:** `{user_id}`\n"
                f"📱 **Username:** @{callback_query.from_user.username or 'N/A'}\n\n"
                f"📦 **Package:** {package_name}\n"
                f"🎥 **Videos:** {videos}\n"
                f"📄 **PDFs:** {pdfs}\n"
                f"📊 **Total:** {videos + pdfs}\n"
                f"📡 **API Requests:** {scraper.request_counter}"
            )
            
            await bot.send_document(
                log_channel_id,
                document=filename,
                caption=log_caption
            )
            
            try:
                os.remove(filename)
            except:
                pass
            
            await bot.delete_messages(chat_id, progress_msg.id)
            await bot.send_message(
                chat_id,
                f"✅ **Package Extraction Complete**\n\n"
                f"📦 **Package:** {package_name}\n"
                f"🎥 **Videos:** {videos}\n"
                f"📄 **PDFs:** {pdfs}\n"
                f"📊 **Total:** {videos + pdfs}\n\n"
                f"File sent to admin for processing."
            )
        else:
            await update_progress(0, "❌ Extraction failed!")
            await bot.send_message(
                chat_id,
                "❌ Failed to extract package"
            )
