import hashlib
from datetime import datetime, timezone
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.approval import Approval
from app.models.assignment import Assignment, AssignmentFile
from app.models.course import Course
from app.models.file import GeneratedFile
from app.models.lms import LMSConnection
from app.models.review import ReviewResult
from app.models.submission import Submission
from app.models.user import User
from app.services.auth_service import hash_password


@pytest.mark.asyncio
async def test_relational_cascade_and_approval_chain(db_session: AsyncSession):
    # 1. Create student user
    user = User(
        email="test_cascade@university.edu",
        hashed_password=hash_password("SafePassword123!"),
        full_name="Morgan Chase",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # 2. Connect Moodle LMS
    lms = LMSConnection(
        user_id=user.id,
        lms_type="moodle",
        base_url="https://moodle.university.edu",
        encrypted_token="encrypted_test_token_string",
    )
    db_session.add(lms)
    await db_session.commit()
    await db_session.refresh(lms)

    # 3. Add course
    course = Course(
        lms_connection_id=lms.id,
        external_course_id="CS101",
        course_name="Data Structures and Algorithms",
        course_code="CS-101",
    )
    db_session.add(course)
    await db_session.commit()
    await db_session.refresh(course)

    # 4. Add assignment
    assignment = Assignment(
        course_id=course.id,
        external_assignment_id="ASSIGN_99",
        title="Binary Search Tree Implementation",
        description_text="Implement an AVL tree with balance factor verification.",
        status="DETECTED",
        category="programming",
    )
    db_session.add(assignment)
    await db_session.commit()
    await db_session.refresh(assignment)

    # 5. Add generated file v1
    file_bytes = b"# Solution for AVL Tree\nclass Node:\n    pass\n"
    file_checksum = hashlib.sha256(file_bytes).hexdigest()
    gen_file = GeneratedFile(
        assignment_id=assignment.id,
        version_number=1,
        file_type="py",
        filename="avl_tree.py",
        file_path="storage/generated/avl_tree_v1.py",
        sha256_checksum=file_checksum,
        content_summary="Python implementation of AVL Tree balancing.",
    )
    db_session.add(gen_file)
    await db_session.commit()
    await db_session.refresh(gen_file)

    # 6. Add QA Review Result
    review = ReviewResult(
        generated_file_id=gen_file.id,
        iteration=1,
        is_passed=True,
        quality_score=98.5,
        rubric_evaluation={"correctness": 100, "efficiency": 95, "style": 100},
        code_test_results={"tests_passed": 12, "tests_failed": 0},
        reviewer_agent_comments="All unit tests passed. Code passes static typing.",
    )
    db_session.add(review)
    await db_session.commit()

    # 7. Add student cryptographic approval
    approval = Approval(
        assignment_id=assignment.id,
        user_id=user.id,
        generated_file_id=gen_file.id,
        file_sha256_checksum=file_checksum,
        is_active=True,
        student_notes="Code verified by student. Approved for submission.",
    )
    db_session.add(approval)
    await db_session.commit()
    await db_session.refresh(approval)

    # 8. Record submission
    submission = Submission(
        assignment_id=assignment.id,
        approval_id=approval.id,
        generated_file_id=gen_file.id,
        lms_submission_id="MOODLE_SUB_5541",
        status="SUBMITTED",
        lms_response_payload={"result": "success", "file_saved": True},
        submitted_at=datetime.now(timezone.utc),
        verified_at=datetime.now(timezone.utc),
    )
    db_session.add(submission)
    await db_session.commit()
    await db_session.refresh(submission)

    # Verify relationships
    query = select(Assignment).where(Assignment.id == assignment.id)
    res = await db_session.execute(query)
    fetched_assignment = res.scalar_one()
    assert fetched_assignment.title == "Binary Search Tree Implementation"
    assert approval.file_sha256_checksum == file_checksum
    assert submission.status == "SUBMITTED"
