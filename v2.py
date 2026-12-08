# extractors/appx_v2.py  — FIXED: UTF-8 encoding + clean title format
import json
import os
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


class APPXExtractorV2:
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

    def build_ip_key(self, folder_ids, video_id):
        """
        Build IP key in format: folder1.folder2.folder3.video_id
        Skip folders with ID 0 or -1
        """
        valid_folders = [str(fid) for fid in folder_ids if str(fid) not in ["0", "-1", ""]]
        if valid_folders:
            ip_key = '.'.join(valid_folders) + '.' + str(video_id)
        else:
            ip_key = '0.' + str(video_id)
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
            r = self.session.get(f"{self.base_url}/get/mycoursev2?userid={self.userid}", headers=headers)
            d = _safe_json(r)                                # ✅ FIX
            return d.get('data', []) if d.get('status') == 200 else []
        except:
            return []

    def get_subjects(self, cid):
        headers = self.get_headers()
        try:
            r = self.session.get(f"{self.base_url}/get/allsubjectfrmlivecourseclass?courseid={cid}&start=-1", headers=headers)
            d = _safe_json(r)                                # ✅ FIX
            return d.get('data', []) if d.get('status') == 200 else []
        except:
            return []

    def get_topics(self, cid, sid):
        headers = self.get_headers()
        try:
            r = self.session.get(f"{self.base_url}/get/alltopicfrmlivecourseclass?courseid={cid}&subjectid={sid}&start=-1", headers=headers)
            d = _safe_json(r)                                # ✅ FIX
            return d.get('data', []) if d.get('status') == 200 else []
        except:
            return []

    def get_materials(self, cid, sid, tid):
        """Get all materials with pagination support"""
        headers = self.get_headers()
        all_materials = []
        start = 0
        page_size = 20
        max_pages = 100

        for _ in range(max_pages):
            try:
                url = f"{self.base_url}/get/livecourseclassbycoursesubtopconceptapiv3"
                params = {
                    "courseid": cid,
                    "subjectid": sid or "",
                    "topicid": tid or "",
                    "conceptid": "",
                    "windowsapp": "false",
                    "start": start
                }

                r = self.session.get(url, headers=headers, params=params, timeout=30)
                r.raise_for_status()
                d = _safe_json(r)                            # ✅ FIX

                if d.get('status') != 200 or not d.get('data'):
                    print(f"[V2] No more data at start={start}")
                    break

                materials = d.get('data', [])
                all_materials.extend(materials)

                print(f"[V2] Fetched {len(materials)} materials from start={start}")

                if len(materials) < page_size:
                    print(f"[V2] Reached end: {len(materials)} < {page_size}")
                    break

                start += page_size
                time.sleep(0.1)

            except requests.exceptions.Timeout:
                print(f"[V2] Timeout at start={start}, trying next")
                continue
            except Exception as e:
                print(f"[V2] Error getting materials: {e}")
                break

        print(f"[V2] Total materials fetched: {len(all_materials)}")
        return all_materials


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

    # Teacher name extraction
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


def extract_v2(extractor, course, APPX_SIGN):
    """Extract using v2 API with NEW URL format"""
    cid = course['id']
    cname = course['course_name']
    thumb = course.get('course_thumbnail', '')
    price = course.get('actual_price', 'N/A')

    lines = []
    lines.append(f"Thumbnail: {thumb}")
    lines.append("")

    total_videos = 0
    total_pdfs = 0
    processed_materials = set()

    encrypted_token = extractor.encrypt_token(extractor.token)

    subjects = extractor.get_subjects(cid)

    if not subjects:
        print(f"[V2] No subjects found, fetching root materials for course {cid}")
        materials = extractor.get_materials(cid, "", "")
        for mat in materials:
            mid = mat.get('id', '')
            if mid in processed_materials:
                continue
            processed_materials.add(mid)

            mtype = mat.get('material_type', '')
            title = mat.get('Title', 'Untitled')

            formatted_title = format_video_title("Root", title)

            if mtype == 'VIDEO':
                ip_key = extractor.build_ip_key([], mid)
                url = f"{APPX_SIGN}/appx/{extractor.api_name}/{cid}/{ip_key}.m3u8?usertoken={encrypted_token}&appxv=2"

                lines.append(f"{formatted_title} : {url}")
                print(f"✅ VIDEO fetched: {formatted_title}")
                print(f"   Final URL: {url}\n")
                total_videos += 1

                pdf_count = process_pdf_attachments(extractor, mat, lines, "Root", title,
                                                    encrypted_token, APPX_SIGN, cid, extractor.api_name, mid)
                total_pdfs += pdf_count

            elif mtype == 'PDF':
                pdf_link = mat.get('pdf_link', '')
                pdf_key = mat.get('pdf_encryption_key', '')

                if pdf_link and pdf_key:
                    pdf_ip_key = extractor.build_ip_key([], mid)
                    pdf_url = f"{APPX_SIGN}/appx/{extractor.api_name}/{cid}/{pdf_ip_key}.pdf?pdf=1&usertoken={encrypted_token}&appxv=2"

                    pdf_formatted_title = format_video_title("Root", title)
                    lines.append(f"{pdf_formatted_title} : {pdf_url}")
                    print(f"✅ PDF fetched: {pdf_formatted_title}")
                    print(f"   Final URL: {pdf_url}\n")
                    total_pdfs += 1
    else:
        for sub in subjects:
            sid = sub['subjectid']
            sname = sub['subject_name']
            print(f"[V2] Processing subject: {sname} (ID: {sid})")
            topics = extractor.get_topics(cid, sid)

            if not topics:
                print(f"[V2] No topics found for subject {sname}, fetching materials directly")
                materials = extractor.get_materials(cid, sid, "")
                for mat in materials:
                    mid = mat.get('id', '')
                    if mid in processed_materials:
                        continue
                    processed_materials.add(mid)

                    mtype = mat.get('material_type', '')
                    title = mat.get('Title', 'Untitled')

                    formatted_title = format_video_title(sname, title)

                    if mtype == 'VIDEO':
                        ip_key = extractor.build_ip_key([sid], mid)
                        url = f"{APPX_SIGN}/appx/{extractor.api_name}/{cid}/{ip_key}.m3u8?usertoken={encrypted_token}&appxv=2"

                        lines.append(f"{formatted_title} : {url}")
                        print(f"✅ VIDEO fetched: {formatted_title}")
                        print(f"   Final URL: {url}\n")
                        total_videos += 1

                        pdf_count = process_pdf_attachments(extractor, mat, lines, sname, title,
                                                            encrypted_token, APPX_SIGN, cid, extractor.api_name, mid, [sid])
                        total_pdfs += pdf_count

                    elif mtype == 'PDF':
                        pdf_link = mat.get('pdf_link', '')
                        pdf_key = mat.get('pdf_encryption_key', '')

                        if pdf_link and pdf_key:
                            pdf_ip_key = extractor.build_ip_key([sid], mid)
                            pdf_url = f"{APPX_SIGN}/appx/{extractor.api_name}/{cid}/{pdf_ip_key}.pdf?pdf=1&usertoken={encrypted_token}&appxv=2"

                            pdf_formatted_title = format_video_title(sname, title)
                            lines.append(f"{pdf_formatted_title} : {pdf_url}")
                            print(f"✅ PDF fetched: {pdf_formatted_title}")
                            print(f"   Final URL: {pdf_url}\n")
                            total_pdfs += 1
            else:
                for topic in topics:
                    tid = topic['topicid']
                    tname = topic['topic_name']
                    print(f"[V2] Processing topic: {tname} (ID: {tid}) in subject {sname}")
                    materials = extractor.get_materials(cid, sid, tid)

                    for mat in materials:
                        mid = mat.get('id', '')
                        if mid in processed_materials:
                            continue
                        processed_materials.add(mid)

                        mtype = mat.get('material_type', '')
                        title = mat.get('Title', 'Untitled')

                        formatted_title = format_video_title(sname, title)

                        if mtype == 'VIDEO':
                            ip_key = extractor.build_ip_key([sid, tid], mid)
                            url = f"{APPX_SIGN}/appx/{extractor.api_name}/{cid}/{ip_key}.m3u8?usertoken={encrypted_token}&appxv=2"

                            lines.append(f"{formatted_title} : {url}")
                            print(f"✅ VIDEO fetched: {formatted_title}")
                            print(f"   Final URL: {url}\n")
                            total_videos += 1

                            pdf_count = process_pdf_attachments(extractor, mat, lines, sname, title,
                                                                encrypted_token, APPX_SIGN, cid, extractor.api_name, mid, [sid, tid])
                            total_pdfs += pdf_count

                        elif mtype == 'PDF':
                            pdf_link = mat.get('pdf_link', '')
                            pdf_key = mat.get('pdf_encryption_key', '')

                            if pdf_link and pdf_key:
                                pdf_ip_key = extractor.build_ip_key([sid, tid], mid)
                                pdf_url = f"{APPX_SIGN}/appx/{extractor.api_name}/{cid}/{pdf_ip_key}.pdf?pdf=1&usertoken={encrypted_token}&appxv=2"

                                pdf_formatted_title = format_video_title(sname, title)
                                lines.append(f"{pdf_formatted_title} : {pdf_url}")
                                print(f"✅ PDF fetched: {pdf_formatted_title}")
                                print(f"   Final URL: {pdf_url}\n")
                                total_pdfs += 1

    print(f"\n[V2] Extraction complete: {total_videos} videos, {total_pdfs} PDFs\n")
    return '\n'.join(lines), total_videos, total_pdfs, len(subjects)


def process_pdf_attachments(extractor, mat, lines, subject_name, title,
                            encrypted_token, APPX_SIGN, cid, api_name, mid, folder_ids=None):
    """
    Process PDF attachments for a video material and return count
    """
    if folder_ids is None:
        folder_ids = []

    pdf_count = 0

    pdf_link = mat.get('pdf_link', '')
    pdf_key = mat.get('pdf_encryption_key', '')
    pdf_link2 = mat.get('pdf_link2', '')
    pdf_key2 = mat.get('pdf2_encryption_key', '')

    if pdf_link and pdf_key:
        pdf_ip_key = extractor.build_ip_key(folder_ids, mid)
        pdf_url = f"{APPX_SIGN}/appx/{api_name}/{cid}/{pdf_ip_key}.pdf?pdf=1&usertoken={encrypted_token}&appxv=2"

        pdf_formatted_title = format_video_title(subject_name, f"{title} [PDF1]")
        lines.append(f"{pdf_formatted_title} : {pdf_url}")
        print(f"✅ PDF fetched: {pdf_formatted_title}")
        print(f"   Final URL: {pdf_url}\n")
        pdf_count += 1

    if pdf_link2 and pdf_key2:
        pdf_ip_key2 = extractor.build_ip_key(folder_ids, mid)
        pdf_url2 = f"{APPX_SIGN}/appx/{api_name}/{cid}/{pdf_ip_key2}.pdf?pdf=2&usertoken={encrypted_token}&appxv=2"

        pdf_formatted_title = format_video_title(subject_name, f"{title} [PDF2]")
        lines.append(f"{pdf_formatted_title} : {pdf_url2}")
        print(f"✅ PDF fetched: {pdf_formatted_title}")
        print(f"   Final URL: {pdf_url2}\n")
        pdf_count += 1

    return pdf_count
