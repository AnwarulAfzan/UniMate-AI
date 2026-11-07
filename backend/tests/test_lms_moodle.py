import json
import os
from datetime import datetime, timezone
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assignment import Assignment, AssignmentFile
from app.models.course import Course
from app.models.lms import LMSConnection
from app.models.notification import Notification
from app.models.user import User
from app.services.auth_service import encrypt_secret, hash_password
from app.services.lms.moodle import MoodleAPIError, MoodleClient, strip_html_tags
from app.services.lms.sync_service import LMSSyncService


# --- MOCK MOODLE RESPONSES ---
MOCK_SITE_INFO = {
    "sitename": "University of Technology Moodle",
    "username": "s1234567",
    "firstname": "Alex",
    "lastname": "Mercer",
    "fullname": "Alex Mercer",
    "lang": "en",
    "userid": 42,
    "siteurl": "https://moodle.university.edu",
    "release": "4.1.2 (Build: 20230313)",
}

MOCK_COURSES = [
    {
        "id": 101,
        "shortname": "ENG-201",
        "fullname": "Thermodynamics & Heat Transfer",
        "idnumber": "ENG201_2026",
        "summary": "<p>Core mechanical and aerospace engineering principles.</p>",
        "startdate": 1772841600,
        "enddate": 1780617600,
    },
    {
        "id": 102,
        "shortname": "CS-305",
        "fullname": "Operating Systems & Concurrency",
        "idnumber": "CS305_2026",
        "summary": "<p>Kernel architecture, virtualization, memory management.</p>",
        "startdate": 1772841600,
        "enddate": 1780617600,
    },
]

MOCK_ASSIGNMENTS = {
    "courses": [
        {
            "id": 101,
            "assignments": [
                {
                    "id": 501,
                    "cmid": 1201,
                    "name": "Rankine Cycle Steam Turbine Simulation",
                    "intro": "<p>Analyze <b>thermal efficiency</b> using the attached parameters.</p>",
                    "duedate": 1774051200,
                    "cutoffdate": 1774137600,
                    "introattachments": [
                        {
                            "filename": "turbine_specs.pdf",
                            "fileurl": "https://moodle.university.edu/files/turbine_specs.pdf",
                            "filesize": 1024,
                            "mimetype": "application/pdf",
                        }
                    ],
                    "configs": [{"name": "maxfilesubmissions", "value": "1"}],
                }
            ],
        },
        {
            "id": 102,
            "assignments": [
                {
                    "id": 502,
                    "cmid": 1202,
                    "name": "Multi-threaded Memory Allocator",
                    "intro": "<p>Implement <i>malloc</i> and <i>free</i> with arena locking.</p>",
                    "duedate": 1774656000,
                    "cutoffdate": 1774742400,
                    "introattachments": [
                        {
                            "filename": "starter_code.zip",
                            "fileurl": "https://moodle.university.edu/files/starter_code.zip",
                            "filesize": 2048,
                            "mimetype": "application/zip",
                        }
                    ],
                    "configs": [{"name": "maxfilesubmissions", "value": "2"}],
                }
            ],
        },
    ]
}


def mock_moodle_transport(request: httpx.Request) -> httpx.Response:
    """Mock HTTP transport simulating Moodle Web Services server.php and file downloads."""
    url_str = str(request.url)

    # 1. File download endpoints
    if "/files/turbine_specs.pdf" in url_str:
        return httpx.Response(200, content=b"%PDF-1.4 Mock Turbine Specs PDF Content")
    if "/files/starter_code.zip" in url_str:
        return httpx.Response(200, content=b"PK\x03\x04 Mock Zip Starter Code Content")

    # 2. Web Services endpoint
    wsfunction = request.url.params.get("wsfunction")
    wstoken = request.url.params.get("wstoken")

    if wstoken == "invalid_token":
        return httpx.Response(
            200,
            json={
                "exception": "moodle_exception",
                "errorcode": "invalidtoken",
                "message": "Invalid token - token not found",
            },
        )

    if wsfunction == "core_webservice_get_site_info":
        return httpx.Response(200, json=MOCK_SITE_INFO)
    elif wsfunction == "core_enrol_get_users_courses":
        return httpx.Response(200, json=MOCK_COURSES)
    elif wsfunction == "mod_assign_get_assignments":
        return httpx.Response(200, json=MOCK_ASSIGNMENTS)
    elif wsfunction == "mod_assign_get_submission_status":
        return httpx.Response(
            200,
            json={
                "lastattempt": {
                    "submission": {"status": "submitted", "timecreated": 1773000000}
                },
                "gradingsummary": {"status": "graded"},
            },
        )

    return httpx.Response(404, json={"error": "Not found"})


@pytest.fixture
def mock_client() -> MoodleClient:
    transport = httpx.MockTransport(mock_moodle_transport)
    return MoodleClient(
        base_url="https://moodle.university.edu",
        token="valid_moodle_token_123",
        transport=transport,
    )


# --- UNIT TESTS FOR MOODLE CLIENT ---

@pytest.mark.asyncio
async def test_strip_html_tags():
    html_input = "<p>Welcome to <b>CS101</b>!<br>Please submit before midnight.</p>"
    cleaned = strip_html_tags(html_input)
    assert "<b>" not in cleaned
    assert "Welcome to CS101" in cleaned
    assert "Please submit before midnight." in cleaned


@pytest.mark.asyncio
async def test_moodle_validate_connection(mock_client: MoodleClient):
    user_info = await mock_client.validate_connection()
    assert user_info.user_id == "42"
    assert user_info.fullname == "Alex Mercer"
    assert user_info.sitename == "University of Technology Moodle"


@pytest.mark.asyncio
async def test_moodle_invalid_token():
    bad_client = MoodleClient(
        base_url="https://moodle.university.edu",
        token="invalid_token",
        transport=httpx.MockTransport(mock_moodle_transport),
    )
    with pytest.raises(MoodleAPIError) as exc_info:
        await bad_client.validate_connection()
    assert "invalidtoken" in exc_info.value.errorcode


@pytest.mark.asyncio
async def test_moodle_get_courses(mock_client: MoodleClient):
    courses = await mock_client.get_enrolled_courses()
    assert len(courses) == 2
    assert courses[0].shortname == "ENG-201"
    assert courses[1].shortname == "CS-305"


@pytest.mark.asyncio
async def test_moodle_get_assignments(mock_client: MoodleClient):
    assignments = await mock_client.get_assignments(["101", "102"])
    assert len(assignments) == 2
    assert assignments[0].name == "Rankine Cycle Steam Turbine Simulation"
    assert len(assignments[0].attachments) == 1
    assert assignments[0].attachments[0].filename == "turbine_specs.pdf"
    assert assignments[1].name == "Multi-threaded Memory Allocator"


@pytest.mark.asyncio
async def test_moodle_download_file(mock_client: MoodleClient):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        dest = os.path.join(td, "turbine_specs.pdf")
        checksum = await mock_client.download_file("https://moodle.university.edu/files/turbine_specs.pdf", dest)
        assert os.path.exists(dest)
        assert len(checksum) == 64
        with open(dest, "rb") as f:
            content = f.read()
        assert b"Mock Turbine Specs PDF Content" in content


# --- INTEGRATION TESTS FOR SYNC SERVICE ---

@pytest.mark.asyncio
async def test_lms_sync_service_full_flow(db_session: AsyncSession, mock_client: MoodleClient):
    # 1. Create student user
    user = User(
        email="alex@university.edu",
        hashed_password=hash_password("SafePassword123!"),
        full_name="Alex Mercer",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # 2. Create LMS connection record
    conn = LMSConnection(
        user_id=user.id,
        lms_type="moodle",
        base_url="https://moodle.university.edu",
        encrypted_token=encrypt_secret("valid_moodle_token_123"),
        sync_interval_minutes=10,
        is_active=True,
    )
    db_session.add(conn)
    await db_session.commit()
    await db_session.refresh(conn)

    # 3. Execute first sync
    result = await LMSSyncService.sync_connection(db_session, conn.id, custom_client=mock_client)
    assert result["success"] is True
    assert result["courses_created"] == 2
    assert result["assignments_detected"] == 2
    assert result["files_downloaded"] == 2

    # Verify courses created in database
    courses_query = select(Course).where(Course.lms_connection_id == conn.id)
    courses = (await db_session.execute(courses_query)).scalars().all()
    assert len(courses) == 2

    # Verify assignments created with status DOWNLOADED
    assign_query = select(Assignment).where(Assignment.course_id.in_([c.id for c in courses]))
    assignments = (await db_session.execute(assign_query)).scalars().all()
    assert len(assignments) == 2
    for a in assignments:
        assert a.status == "DOWNLOADED"
        assert a.deadline is not None

    # Verify files created in assignment_files
    files_query = select(AssignmentFile)
    files = (await db_session.execute(files_query)).scalars().all()
    assert len(files) == 2

    # Verify student notification was dispatched
    notif_query = select(Notification).where(Notification.user_id == user.id)
    notifs = (await db_session.execute(notif_query)).scalars().all()
    assert len(notifs) >= 2

    # 4. Execute SECOND sync immediately (Test duplicate prevention)
    second_result = await LMSSyncService.sync_connection(db_session, conn.id, custom_client=mock_client)
    assert second_result["assignments_detected"] == 0
    assert second_result["courses_created"] == 0

    # Ensure count remains 2
    assignments_after = (await db_session.execute(assign_query)).scalars().all()
    assert len(assignments_after) == 2


# --- API ENDPOINTS TESTS ---

@pytest.mark.asyncio
async def test_lms_api_endpoints(client: httpx.AsyncClient):
    # 1. Register student
    reg_res = await client.post("/api/v1/auth/register", json={
        "email": "moodle_student@university.edu",
        "password": "Password123!",
        "full_name": "Taylor Quinn"
    })
    assert reg_res.status_code == 201

    login_res = await client.post("/api/v1/auth/login", json={
        "email": "moodle_student@university.edu",
        "password": "Password123!"
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Get initial connections (empty)
    list_res = await client.get("/api/v1/lms/connections", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json() == []

    # 3. Attempt connection with invalid token -> 400
    # Note: connect endpoint will validate against Moodle. We test with unreachable host.
    bad_conn = await client.post("/api/v1/lms/connect", json={
        "lms_type": "moodle",
        "base_url": "https://unreachable-moodle-instance.edu",
        "token": "fake_token",
        "sync_interval_minutes": 10
    }, headers=headers)
    assert bad_conn.status_code in [400, 502]
