import hashlib
import html
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import httpx
from app.services.lms.base import (
    BaseLMSClient,
    LMSAssignment,
    LMSAttachment,
    LMSCourse,
    LMSSubmissionStatus,
    LMSUserInfo,
)


class MoodleAPIError(Exception):
    """Exception raised for Moodle Web Services API failures."""
    def __init__(self, message: str, errorcode: Optional[str] = None, exception_name: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.errorcode = errorcode
        self.exception_name = exception_name


def strip_html_tags(text: Optional[str]) -> str:
    """Convert HTML string to clean, normalized plain text."""
    if not text:
        return ""
    # Replace block tags with newlines
    clean = re.sub(r'<(p|div|br|li|h[1-6])[^>]*>', '\n', text, flags=re.IGNORECASE)
    # Strip all other HTML tags
    clean = re.sub(r'<[^>]+>', '', clean)
    # Unescape HTML entities (&nbsp;, &amp;, etc.)
    clean = html.unescape(clean)
    # Normalize multiple newlines and spaces
    clean = re.sub(r'[ \t]+', ' ', clean)
    clean = re.sub(r'\n\s*\n', '\n\n', clean)
    return clean.strip()


def parse_moodle_timestamp(ts: Optional[int]) -> Optional[datetime]:
    """Parse integer unix epoch timestamp from Moodle into UTC datetime."""
    if not ts or ts <= 0:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc)


class MoodleClient(BaseLMSClient):
    """Client for Moodle Web Services REST API."""

    def __init__(self, base_url: str, token: str, timeout: float = 30.0, transport: Optional[httpx.AsyncBaseTransport] = None):
        # Normalize base URL (strip trailing slashes)
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.endpoint = f"{self.base_url}/webservice/rest/server.php"
        self._user_info: Optional[LMSUserInfo] = None
        self._transport = transport

    def _get_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self.timeout, transport=self._transport)

    @classmethod
    async def obtain_token_with_credentials(
        cls,
        base_url: str,
        username: str,
        password: str,
        service: str = "moodle_mobile_app",
        timeout: float = 30.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> str:
        """Exchange Moodle username and password for a Web Services token via login/token.php."""
        endpoint = f"{base_url.rstrip('/')}/login/token.php"
        data = {
            "username": username,
            "password": password,
            "service": service,
        }
        async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
            try:
                resp = await client.post(endpoint, data=data)
            except httpx.RequestError as e:
                raise MoodleAPIError(f"Network error connecting to Moodle login at {base_url}: {str(e)}") from e

            if resp.status_code != 200:
                raise MoodleAPIError(f"Moodle login service returned HTTP status {resp.status_code}")

            try:
                payload = resp.json()
            except Exception:
                raise MoodleAPIError(f"Moodle returned invalid non-JSON response from login endpoint: {resp.text[:150]}")

            if isinstance(payload, dict):
                if "error" in payload:
                    error_msg = payload.get("error", "Invalid Moodle login credentials")
                    raise MoodleAPIError(f"Moodle Login Failed: {error_msg}")
                if "token" in payload:
                    return payload["token"]

            raise MoodleAPIError(f"Moodle login failed to return an access token. Server response: {payload}")

    async def _call_api(self, function_name: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Call a Moodle Web Services REST function."""
        query_params = {
            "wstoken": self.token,
            "wsfunction": function_name,
            "moodlewsrestformat": "json",
        }
        
        form_data = params or {}

        async with self._get_client() as client:
            try:
                response = await client.post(
                    self.endpoint,
                    params=query_params,
                    data=form_data,
                )
                response.raise_for_status()
                data = response.json()
            except httpx.HTTPStatusError as e:
                raise MoodleAPIError(f"HTTP error communicating with Moodle: {e.response.status_code}") from e
            except httpx.RequestError as e:
                raise MoodleAPIError(f"Network error connecting to Moodle at {self.base_url}: {str(e)}") from e
            except ValueError as e:
                raise MoodleAPIError(f"Invalid JSON returned by Moodle: {response.text[:200]}") from e

        # Check for Moodle-level exceptions
        if isinstance(data, dict) and ("exception" in data or "errorcode" in data):
            errorcode = data.get("errorcode")
            message = data.get("message", "Unknown Moodle error")
            exception_name = data.get("exception")
            raise MoodleAPIError(
                message=f"Moodle Web Services error [{errorcode}]: {message}",
                errorcode=errorcode,
                exception_name=exception_name,
            )

        return data

    async def validate_connection(self) -> LMSUserInfo:
        """Validate credentials by querying core_webservice_get_site_info."""
        data = await self._call_api("core_webservice_get_site_info")
        user_info = LMSUserInfo(
            user_id=str(data.get("userid")),
            username=str(data.get("username", "")),
            fullname=str(data.get("fullname", "")),
            sitename=data.get("sitename"),
            siteurl=data.get("siteurl"),
            release=data.get("release"),
        )
        self._user_info = user_info
        return user_info

    async def get_enrolled_courses(self) -> List[LMSCourse]:
        """Fetch all courses enrolled by the authenticated user."""
        if not self._user_info:
            await self.validate_connection()

        user_id = self._user_info.user_id # type: ignore
        data = await self._call_api("core_enrol_get_users_courses", {"userid": user_id})

        if not isinstance(data, list):
            return []

        courses: List[LMSCourse] = []
        for item in data:
            courses.append(
                LMSCourse(
                    id=str(item.get("id")),
                    shortname=item.get("shortname", ""),
                    fullname=item.get("fullname", ""),
                    idnumber=item.get("idnumber"),
                    summary=strip_html_tags(item.get("summary")),
                    startdate=parse_moodle_timestamp(item.get("startdate")),
                    enddate=parse_moodle_timestamp(item.get("enddate")),
                )
            )
        return courses

    async def get_assignments(self, course_ids: Optional[List[str]] = None) -> List[LMSAssignment]:
        """Fetch assignments for specified course IDs or all enrolled courses."""
        if not course_ids:
            courses = await self.get_enrolled_courses()
            course_ids = [c.id for c in courses]

        if not course_ids:
            return []

        params: Dict[str, Any] = {}
        for idx, cid in enumerate(course_ids):
            params[f"courseids[{idx}]"] = cid

        data = await self._call_api("mod_assign_get_assignments", params)

        assignments: List[LMSAssignment] = []
        courses_list = data.get("courses", [])

        for c_data in courses_list:
            cid = str(c_data.get("id"))
            for assign in c_data.get("assignments", []):
                # Extract attachments from introattachments and introfiles
                attachments: List[LMSAttachment] = []
                for file_entry in assign.get("introattachments", []) + assign.get("introfiles", []):
                    file_url = file_entry.get("fileurl", "")
                    if file_url:
                        attachments.append(
                            LMSAttachment(
                                filename=file_entry.get("filename", "unnamed"),
                                fileurl=file_url,
                                filesize=file_entry.get("filesize", 0),
                                mimetype=file_entry.get("mimetype"),
                                timemodified=parse_moodle_timestamp(file_entry.get("timemodified")),
                            )
                        )

                intro_html = assign.get("intro", "")
                assignments.append(
                    LMSAssignment(
                        id=str(assign.get("id")),
                        course_id=cid,
                        name=assign.get("name", "Untitled Assignment"),
                        intro=intro_html,
                        introtext=strip_html_tags(intro_html),
                        duedate=parse_moodle_timestamp(assign.get("duedate")),
                        cutoffdate=parse_moodle_timestamp(assign.get("cutoffdate")),
                        grading_due=parse_moodle_timestamp(assign.get("gradingdue")),
                        attachments=attachments,
                        configs={cfg.get("name"): cfg.get("value") for cfg in assign.get("configs", []) if "name" in cfg},
                        timemodified=parse_moodle_timestamp(assign.get("timemodified")),
                    )
                )

        return assignments

    async def download_file(self, file_url: str, destination_path: str) -> str:
        """Download an attachment securely, append wstoken if needed, and return SHA-256 checksum."""
        # Ensure download URL includes wstoken
        separator = "&" if "?" in file_url else "?"
        authenticated_url = file_url
        if "token=" not in file_url and "wstoken=" not in file_url:
            authenticated_url = f"{file_url}{separator}token={self.token}"

        os.makedirs(os.path.dirname(destination_path), exist_ok=True)
        hasher = hashlib.sha256()

        async with self._get_client() as client:
            async with client.stream("GET", authenticated_url) as response:
                response.raise_for_status()
                with open(destination_path, "wb") as f:
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            hasher.update(chunk)

        return hasher.hexdigest()

    async def get_submission_status(self, assignment_id: str) -> LMSSubmissionStatus:
        """Retrieve submission status via mod_assign_get_submission_status."""
        data = await self._call_api("mod_assign_get_submission_status", {"assignid": assignment_id})
        
        last_attempt = data.get("lastattempt", {})
        submission = last_attempt.get("submission", {})
        
        has_sub = bool(submission and submission.get("status") in ["submitted", "draft"])
        sub_status = submission.get("status", "new") if submission else "new"
        grading_summary = data.get("gradingsummary", {})
        grading_status = grading_summary.get("status", "notgraded")

        return LMSSubmissionStatus(
            assignment_id=assignment_id,
            has_submission=has_sub,
            status=sub_status,
            grading_status=grading_status,
            submitted_at=parse_moodle_timestamp(submission.get("timecreated")),
            last_modified=parse_moodle_timestamp(submission.get("timemodified")),
            submitted_files=[],
        )

    async def upload_file(self, file_path: str, filename: Optional[str] = None) -> int:
        """Upload a deliverable file to Moodle user draft file area and return the draft itemid."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Deliverable file not found for upload: {file_path}")

        fname = filename or os.path.basename(file_path)
        upload_url = f"{self.base_url.rstrip('/')}/webservice/upload.php"

        async with self._get_client() as client:
            with open(file_path, "rb") as f:
                files = {"file_1": (fname, f, "application/octet-stream")}
                data = {"token": self.token}
                response = await client.post(upload_url, data=data, files=files)
                response.raise_for_status()
                res_json = response.json()

        if isinstance(res_json, list) and len(res_json) > 0:
            return int(res_json[0].get("itemid", 0))
        elif isinstance(res_json, dict) and "itemid" in res_json:
            return int(res_json.get("itemid", 0))
        raise MoodleAPIError(f"Failed to obtain draft itemid from Moodle upload: {res_json}")

    async def submit_assignment(self, assignment_id: str, draft_item_id: int) -> Dict[str, Any]:
        """Save submission draft and submit for grading via mod_assign_save_submission and mod_assign_submit_for_grading."""
        save_params = {
            "assignmentid": assignment_id,
            "plugindata[files_filemanager]": str(draft_item_id),
        }
        save_res = await self._call_api("mod_assign_save_submission", save_params)

        submit_params = {
            "assignmentid": assignment_id,
            "acceptsubmissionstatement": "1",
        }
        submit_res = await self._call_api("mod_assign_submit_for_grading", submit_params)

        return {
            "save_result": save_res,
            "submit_result": submit_res,
            "draft_item_id": draft_item_id,
            "assignment_id": assignment_id,
        }
