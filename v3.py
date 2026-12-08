# extractors/appx_v3.py  — FIXED: UTF-8 encoding + clean title format
import json
import time
import requests
from base64 import b64decode, urlsafe_b64encode
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad, pad

# ==================== DEFAULT CONFIGURATION ====================
DEFAULT_APPX_SIGN = "https://appxsignurlbyvip.vercel.app"
DEFAULT_API_URL = ""
DEFAULT_TOKEN = ""
# ================================================================


def _safe_json(response):
    """
    ✅ FIX: Force UTF-8 decoding for JSON responses.
    WHY: requests' r.json() guesses charset from Content-Type header.
         If server sends 'application/json' without charset=utf-8,
         requests may guess ISO-8859-1 / CP1251 / CP866 → mojibake
         on Gujarati / Hindi / emoji text.
         JSON spec (RFC 8259) mandates UTF-8, so we parse raw bytes.
    """
    return json.loads(response.content)


class APPXExtractorV3:
    def __init__(self, api_url):
        self.base_url = api_url.rstrip('/')
        self.api_name = api_url.replace('https://', '').replace('http://', '').split('/')[0]
        self.token = None
        self.userid = None
        self.session = requests.Session()

    def encrypt_token(self, token):
        """Encrypt token for URL parameter"""
        try:
            key = '638udh3829162018'.encode('utf-8')
            iv = 'fedcba9876543210'.encode('utf-8')
            cipher = AES.new(key, AES.MODE_CBC, iv)
            encrypted = cipher.encrypt(pad(token.encode('utf-8'), AES.block_size))
            return urlsafe_b64encode(encrypted).decode('utf-8')
        except:
            return token

    def build_ip_key(self, folder_ids, item_id):
        """
        Build IP key in format: folder1.folder2.folder3.itemId
        Filters out -1, 0, empty IDs
        """
        valid_folders = [str(fid) for fid in folder_ids if str(fid) not in ["-1", "0", ""]]
        if valid_folders:
            ip_key = '.'.join(valid_folders) + '.' + str(item_id)
        else:
            ip_key = '0.' + str(item_id)
        return ip_key

    def get_headers(self):
        """
        ✅ FIXED: origin/referer now DYNAMIC (uses self.api_name)
        """
        headers = {
            "sec-ch-ua-platform": '"Windows"',
            "device-type": "",
            "sec-ch-ua": '"Chromium";v="140", "Not=A?Brand";v="24", "Google Chrome";v="140"',
            "sec-ch-ua-mobile": "?0",
            "auth-key": "appxapi",
            "source": "website",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "client-service": "Appx",
            "accept": "*/*",
            "origin": f"https://{self.api_name}",
            "referer": f"https://{self.api_name}/",
            "host": self.api_name
        }
        if self.token:
            headers["authorization"] = self.token
        if self.userid:
            headers["user-id"] = str(self.userid)
        return headers

    def decrypt(self, enc):
        try:
            enc = b64decode(enc.split(':')[0])
            key = '638udh3829162018'.encode('utf-8')
            iv = 'fedcba9876543210'.encode('utf-8')
            if len(enc) == 0:
                return ""
            cipher = AES.new(key, AES.MODE_CBC, iv)
            plaintext = unpad(cipher.decrypt(enc), AES.block_size)
            return plaintext.decode('utf-8')
        except:
            return ""

    def login(self, email, password):
        boundary = "----WebKitFormBoundary8B7nuOWwp21gzfyH"
        payload = f'------{boundary}\r\nContent-Disposition: form-data; name="email"\r\n\r\n{email}\r\n------{boundary}\r\nContent-Disposition: form-data; name="password"\r\n\r\n{password}\r\n------{boundary}\r\nContent-Disposition: form-data; name="source"\r\n\r\nwebsite\r\n------{boundary}--\r\n'

        headers = self.get_headers()
        headers["content-type"] = f"multipart/form-data; boundary=----{boundary}"

        try:
            r = self.session.post(f"{self.base_url}/post/userLogin?extra_details=0", data=payload, headers=headers)
            d = _safe_json(r)                                # ✅ FIX
            if d.get('status') == 200:
                self.token = d['data']['token']
                self.userid = d['data']['userid']
                return True, self.token
            return False, None
        except:
            return False, None

    def get_courses(self):
        headers = self.get_headers()
        try:
            url = f"{self.base_url}/get/get_all_purchases?userid={self.userid}&item_type=10"
            r = self.session.get(url, headers=headers)
            d = _safe_json(r)                                # ✅ FIX

            if d.get('status') == 200:
                purchases = d.get('data', [])
                courses = []
                for purchase in purchases:
                    if purchase.get('itemtype') == 'Course':
                        course_dt = purchase.get('coursedt', [])
                        if course_dt:
                            course = course_dt[0]
                            course['purchaseid'] = purchase['purchaseid']
                            course['actual_price'] = purchase.get('actual_price', 'N/A')
                            courses.append(course)
                return courses
            return []
        except:
            return []

    def get_folder_contents(self, course_id, parent_id, start=0):
        """Get folder contents with pagination"""
        headers = self.get_headers()
        all_items = []
        page_size = 20
        max_pages = 100

        for _ in range(max_pages):
            try:
                url = f"{self.base_url}/get/folder_contentsv3"
                params = {
                    "course_id": course_id,
                    "parent_id": parent_id,
                    "windowsapp": "false",
                    "start": start
                }

                r = self.session.get(url, headers=headers, params=params, timeout=30)
                r.raise_for_status()
                d = _safe_json(r)                            # ✅ FIX

                if d.get('status') != 200 or not d.get('data'):
                    print(f"[V3] No more data at start={start}")
                    break

                items = d.get('data', [])
                all_items.extend(items)

                print(f"[V3] Fetched {len(items)} items from start={start}")

                if len(items) < page_size:
                    print(f"[V3] Reached end: {len(items)} < {page_size}")
                    break

                start += page_size
                time.sleep(0.1)

            except requests.exceptions.Timeout:
                print(f"[V3] Timeout at start={start}, trying next")
                continue
            except Exception as e:
                print(f"[V3] Error getting folder contents: {e}")
                break

        print(f"[V3] Total folder items fetched: {len(all_items)}")
        return all_items

    def extract_folder_recursive(self, course_id, parent_id, path="", all_items=None, folder_hierarchy=None):
        """
        Enhanced recursive folder extraction that tracks folder hierarchy for URL building.
        """
        if all_items is None:
            all_items = []
        if folder_hierarchy is None:
            folder_hierarchy = []

        print(f"[V3 Recursive] Fetching contents of folder: parent_id={parent_id}, path={path or 'Root'}")
        contents = self.get_folder_contents(course_id, parent_id)
        print(f"[V3 Recursive] Found {len(contents)} items in this folder")

        for item in contents:
            item_id = item.get('id')
            title = item.get('Title', 'Untitled')
            material_type = item.get('material_type', '')

            current_path = f"{path} -> {title}" if path else title

            if material_type == 'FOLDER':
                print(f"[V3 Recursive] Entering folder: {title} (ID: {item_id})")
                new_hierarchy = folder_hierarchy + [item_id]
                self.extract_folder_recursive(
                    course_id, item_id, current_path, all_items, new_hierarchy
                )
            elif material_type in ['VIDEO', 'PDF']:
                item['path'] = current_path
                item['parent_folder'] = path
                item['parent_id'] = parent_id
                item['folder_hierarchy'] = folder_hierarchy.copy()
                all_items.append(item)
                print(f"[V3 Recursive] Added {material_type}: {title} with hierarchy: {folder_hierarchy}")

            time.sleep(0.05)

        return all_items


def clean_video_title(folder_path: str, video_title: str) -> str:
    """Remove duplicate video name from path if present and clean subject-wise format"""
    if not folder_path or not video_title:
        return folder_path

    parts = folder_path.split(" -> ")
    if len(parts) > 0:
        last_folder = parts[-1].strip()

        clean_folder = last_folder.lower().strip()
        clean_title = video_title.lower().strip()

        if clean_folder == clean_title:
            return " -> ".join(parts[:-1]) if len(parts) > 1 else "Home"

        if clean_title.startswith('[') and ']' in clean_title:
            subject_end = clean_title.find(']')
            title_subject = clean_title[1:subject_end].strip()

            if clean_folder == title_subject:
                return " -> ".join(parts[:-1]) if len(parts) > 1 else "Home"

            full_title_without_brackets = clean_title.replace('[', '').replace(']', '').strip()
            if clean_folder == full_title_without_brackets:
                return " -> ".join(parts[:-1]) if len(parts) > 1 else "Home"

    return folder_path


def format_video_title(folder_path: str, video_title: str, teacher_name: str = "") -> str:
    """
    Format video title in [Subject] {Lecture Title} - Topic - Teacher format.
    ✅ FIXED: no more trailing '- -' when teacher is unknown.
    """
    folder_path = str(folder_path).encode('utf-8', 'ignore').decode('utf-8')
    video_title = str(video_title).encode('utf-8', 'ignore').decode('utf-8')
    teacher_name = str(teacher_name).encode('utf-8', 'ignore').decode('utf-8')

    parts = folder_path.split(" -> ")

    if len(parts) >= 2 and parts[0].strip().lower() == "home":
        parts = parts[1:]

    if len(parts) >= 2:
        subject = parts[-2].strip()
        lecture_title = parts[-1].strip()
    elif len(parts) == 1:
        subject = parts[0].strip()
        lecture_title = ""
    else:
        subject = "Unknown Subject"
        lecture_title = ""

    clean_title = video_title.strip()

    if not teacher_name:
        if ' - ' in clean_title:
            title_parts = clean_title.split(' - ')
            if len(title_parts) > 1:
                clean_title = title_parts[0].strip()
                teacher_name = title_parts[-1].strip()
        elif ' by ' in clean_title.lower():
            title_parts = clean_title.lower().split(' by ')
            if len(title_parts) > 1:
                clean_title = title_parts[0].strip()
                teacher_name = title_parts[-1].strip().title()

    if not teacher_name:
        for part in reversed(parts):
            if ' - ' in part:
                folder_parts = part.split(' - ')
                if len(folder_parts) >= 2:
                    teacher_name = folder_parts[-1].strip()
                    break

    # ✅ teacher_name stays "" if not found (no more "-" default)
    clean_title = clean_title.replace('[', '').replace(']', '').replace('{', '').replace('}', '').strip()
    for prefix in ['Lecture', 'Video', 'Class']:
        if clean_title.lower().startswith(prefix.lower()):
            clean_title = clean_title[len(prefix):].strip()
            if clean_title.startswith(':') or clean_title.startswith('-'):
                clean_title = clean_title[1:].strip()

    # ✅ Clean format — only append teacher if actually found
    if lecture_title:
        if teacher_name:
            formatted_title = f"[{subject}] {{{lecture_title}}} - {clean_title} - {teacher_name}"
        else:
            formatted_title = f"[{subject}] {{{lecture_title}}} - {clean_title}"
    else:
        if teacher_name:
            formatted_title = f"[{subject}] {{{clean_title}}} - {teacher_name}"
        else:
            formatted_title = f"[{subject}] {{{clean_title}}}"

    return formatted_title


def extract_v3(extractor, course, APPX_SIGN):
    """Extract using v3 API with NEW URL format"""
    cid = course['id']
    cname = course['course_name']
    thumb = course.get('course_thumbnail', '')
    price = course.get('actual_price', 'N/A')

    lines = []
    lines.append(f" Thumbnail: {thumb}")
    lines.append("")

    folder_wise = course.get('folder_wise_course', 0)

    if folder_wise == 1:
        print(f"[V3] Starting folder-wise extraction for course {cid}")
        all_items = extractor.extract_folder_recursive(cid, "-1")

        total_videos = 0
        total_pdfs = 0
        processed_items = set()

        encrypted_token = extractor.encrypt_token(extractor.token)

        for item in all_items:
            item_id = item.get('id', '')
            if item_id in processed_items:
                continue
            processed_items.add(item_id)

            title = item.get('Title', 'Untitled')
            path = item.get('path', 'Unknown')
            mtype = item.get('material_type', '')
            folder_ids = item.get('folder_hierarchy', [])

            cleaned_path = clean_video_title(path, title)

            formatted_title = format_video_title(cleaned_path, title)

            ip_key = extractor.build_ip_key(folder_ids, item_id)
            full_ip_key = f"{cid}.{ip_key}"

            if mtype == 'VIDEO':
                url = f"{APPX_SIGN}/appx/{extractor.api_name}/{cid}/{full_ip_key}.m3u8?usertoken={encrypted_token}&appxv=3"

                lines.append(f"{formatted_title} : {url}")
                print(f"✅ VIDEO fetched: {formatted_title}")
                print(f"   Folder IDs: {folder_ids}")
                print(f"   IP Key: {full_ip_key}")
                print(f"   Final URL: {url}\n")
                total_videos += 1

                pdf_count = process_pdf_attachments_v3(extractor, item, lines, cleaned_path, title,
                                                       encrypted_token, APPX_SIGN, cid, extractor.api_name, folder_ids, item_id)
                total_pdfs += pdf_count

            elif mtype == 'PDF':
                pdf_link = item.get('pdf_link', '')
                pdf_key = item.get('pdf_encryption_key', '')

                if pdf_link and pdf_key:
                    ip_key = extractor.build_ip_key(folder_ids, item_id)
                    full_ip_key = f"{cid}.{ip_key}"
                    pdf_url = f"{APPX_SIGN}/appx/{extractor.api_name}/{cid}/{full_ip_key}.pdf?pdf=1&usertoken={encrypted_token}&appxv=3"

                    pdf_title = title.replace('Lecture', '').strip()
                    if pdf_title.startswith('-'):
                        pdf_title = pdf_title[1:].strip()
                    if pdf_title.startswith(':'):
                        pdf_title = pdf_title[1:].strip()
                    formatted_title = format_video_title(cleaned_path, pdf_title)

                    lines.append(f"{formatted_title} : {pdf_url}")
                    print(f"✅ PDF fetched: {formatted_title}")
                    print(f"   Folder IDs: {folder_ids}")
                    print(f"   IP Key: {full_ip_key}")
                    print(f"   Final URL: {pdf_url}\n")
                    total_pdfs += 1

        print(f"\n[V3] Extraction complete: {total_videos} videos, {total_pdfs} PDFs\n")
    else:
        total_videos = 0
        total_pdfs = 0
        print(f"[V3] Course is not folder-wise, skipping extraction\n")

    return '\n'.join(lines), total_videos, total_pdfs


def process_pdf_attachments_v3(extractor, item, lines, cleaned_path, title,
                               encrypted_token, APPX_SIGN, cid, api_name, folder_ids, item_id):
    """Process PDF attachments for V3 API"""
    pdf_count = 0

    pdf_link = item.get('pdf_link', '')
    pdf_key = item.get('pdf_encryption_key', '')
    pdf_link2 = item.get('pdf_link2', '')
    pdf_key2 = item.get('pdf2_encryption_key', '')

    ip_key = extractor.build_ip_key(folder_ids, item_id)
    full_ip_key = f"{cid}.{ip_key}"

    if pdf_link and pdf_key:
        pdf_url = f"{APPX_SIGN}/appx/{api_name}/{cid}/{full_ip_key}.pdf?pdf=1&usertoken={encrypted_token}&appxv=3"

        pdf_title = title.replace('Lecture', '').strip()
        if pdf_title.startswith('-'):
            pdf_title = pdf_title[1:].strip()
        if pdf_title.startswith(':'):
            pdf_title = pdf_title[1:].strip()
        pdf_formatted_title = format_video_title(cleaned_path, f"{pdf_title} [PDF1]")

        lines.append(f"{pdf_formatted_title} : {pdf_url}")
        print(f"✅ PDF fetched: {pdf_formatted_title}")
        print(f"   Final URL: {pdf_url}\n")
        pdf_count += 1

    if pdf_link2 and pdf_key2:
        pdf_url2 = f"{APPX_SIGN}/appx/{api_name}/{cid}/{full_ip_key}.pdf?pdf=2&usertoken={encrypted_token}&appxv=3"

        pdf_title = title.replace('Lecture', '').strip()
        if pdf_title.startswith('-'):
            pdf_title = pdf_title[1:].strip()
        if pdf_title.startswith(':'):
            pdf_title = pdf_title[1:].strip()
        pdf_formatted_title = format_video_title(cleaned_path, f"{pdf_title} [PDF2]")

        lines.append(f"{pdf_formatted_title} : {pdf_url2}")
        print(f"✅ PDF fetched: {pdf_formatted_title}")
        print(f"   Final URL: {pdf_url2}\n")
        pdf_count += 1

    return pdf_count
