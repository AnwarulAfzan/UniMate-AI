import os
import tempfile
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assignment import Assignment
from app.models.course import Course
from app.models.file import GeneratedFile
from app.models.lms import LMSConnection
from app.models.review import ReviewResult
from app.models.user import User
from app.services.agents.analyzer import TaskSpecification
from app.services.agents.orchestrator import GenerationOrchestrator
from app.services.agents.qa_reviewer import QualityAssuranceAgent, QualityAssuranceEvaluation
from app.services.agents.verifier import VerificationOrchestrator
from app.services.ai.adapters import MockAIProvider
from app.services.ai.manager import AIModelManager
from app.services.auth_service import create_access_token, hash_password
from app.services.sandbox.runner import SandboxRunner


# --- 1. DETERMINISTIC SANDBOX RUNNER TESTS ---

def test_sandbox_runner_passing_tests():
    code_files = [
        {
            "filename": "calculator.py",
            "content": "def add(a: int, b: int) -> int:\n    return a + b\n\ndef multiply(a: int, b: int) -> int:\n    return a * b\n",
        }
    ]
    test_files = [
        {
            "filename": "test_calculator.py",
            "content": (
                "from calculator import add, multiply\n\n"
                "def test_add():\n    assert add(2, 3) == 5\n\n"
                "def test_multiply():\n    assert multiply(4, 5) == 20\n"
            ),
        }
    ]

    result = SandboxRunner.execute_python_code(code_files, test_files, timeout_seconds=10)
    assert result.success is True
    assert result.exit_code == 0
    assert result.tests_run >= 2
    assert result.tests_passed >= 2
    assert result.tests_failed == 0
    assert len(result.errors_detected) == 0


def test_sandbox_runner_failing_tests():
    code_files = [
        {
            "filename": "math_logic.py",
            "content": "def subtract(a: int, b: int) -> int:\n    return a + b  # Bug!\n",
        }
    ]
    test_files = [
        {
            "filename": "test_math_logic.py",
            "content": (
                "from math_logic import subtract\n\n"
                "def test_subtract():\n    assert subtract(5, 3) == 2\n"
            ),
        }
    ]

    result = SandboxRunner.execute_python_code(code_files, test_files, timeout_seconds=10)
    assert result.success is False
    assert result.exit_code != 0
    assert result.tests_failed >= 1
    assert len(result.errors_detected) > 0


def test_sandbox_runner_timeout_protection():
    code_files = [
        {
            "filename": "infinite_loop.py",
            "content": "import time\ntime.sleep(5)\n",
        }
    ]

    # Set aggressive 1-second timeout
    result = SandboxRunner.execute_python_code(code_files, timeout_seconds=1)
    assert result.success is False
    assert result.exit_code == -1
    assert "TimeoutExpired" in result.errors_detected[0]


# --- 2. INDEPENDENT QUALITY ASSURANCE AGENT TESTS ---

@pytest.mark.asyncio
async def test_qa_agent_evaluation_passed():
    mock_qa = {
        "quality_score": 96.5,
        "is_passed": True,
        "rubric_evaluation": [
            {
                "criterion_name": "Algorithmic Efficiency",
                "max_points": 50.0,
                "awarded_points": 48.5,
                "evaluation_notes": "AVL rotations operate in verified O(log n) time.",
            },
            {
                "criterion_name": "Test Coverage",
                "max_points": 50.0,
                "awarded_points": 48.0,
                "evaluation_notes": "Sandbox executed all 8 unit tests successfully.",
            },
        ],
        "detected_flaws": [],
        "reviewer_comments": "Outstanding academic submission meeting all rubric specifications.",
        "suggested_corrections": [],
    }

    mock_provider = MockAIProvider(canned_structured=mock_qa)
    manager = AIModelManager()
    manager.register_provider("mock", mock_provider)

    qa_agent = QualityAssuranceAgent(manager)
    task_spec = TaskSpecification(
        category="programming",
        primary_discipline="Computer Science",
        required_deliverables=[{"format": "py", "filename": "avl.py", "description": "AVL"}],
    )

    eval_result = await qa_agent.evaluate(
        task_spec=task_spec,
        assignment_title="AVL Tree Implementation",
        assignment_description="Build balanced AVL tree",
        deliverable_files_summary={"avl.py": "class AVL:\n    pass\n"},
    )

    assert eval_result.is_passed is True
    assert eval_result.quality_score == 96.5
    assert len(eval_result.rubric_evaluation) == 2
    assert len(eval_result.detected_flaws) == 0


@pytest.mark.asyncio
async def test_qa_agent_critical_flaw_detection():
    mock_qa = {
        "quality_score": 62.0,
        "is_passed": False,
        "rubric_evaluation": [
            {
                "criterion_name": "Unit Tests & Robustness",
                "max_points": 50.0,
                "awarded_points": 15.0,
                "evaluation_notes": "Unit tests failed with IndexError during tree deletion.",
            }
        ],
        "detected_flaws": [
            {
                "severity": "critical",
                "category": "test_failure",
                "description": "IndexError encountered when deleting root node from balanced tree.",
                "suggested_fix": "Add boundary check for single-node tree before accessing child pointers.",
            }
        ],
        "reviewer_comments": "Deliverable failed sandbox execution. Critical corrections required.",
        "suggested_corrections": ["Fix root node deletion pointer handling."],
    }

    mock_provider = MockAIProvider(canned_structured=mock_qa)
    manager = AIModelManager()
    manager.register_provider("mock", mock_provider)

    qa_agent = QualityAssuranceAgent(manager)
    task_spec = TaskSpecification(
        category="programming",
        primary_discipline="Computer Science",
        required_deliverables=[{"format": "py", "filename": "avl.py", "description": "AVL"}],
    )

    eval_result = await qa_agent.evaluate(
        task_spec=task_spec,
        assignment_title="AVL Tree Implementation",
        assignment_description="Build balanced AVL tree",
        deliverable_files_summary={"avl.py": "class AVL:\n    pass\n"},
    )

    assert eval_result.is_passed is False
    assert eval_result.quality_score == 62.0
    assert len(eval_result.detected_flaws) == 1
    assert eval_result.detected_flaws[0].severity == "critical"


# --- 3. VERIFICATION & SELF-CORRECTION LOOP TESTS ---

@pytest.fixture
async def setup_assignment_for_verification(db_session: AsyncSession):
    user = User(
        email="qa_student@university.edu",
        hashed_password=hash_password("SafePassword123!"),
        full_name="Grace Hopper",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    conn = LMSConnection(
        user_id=user.id,
        lms_type="moodle",
        base_url="https://moodle.university.edu",
        encrypted_token="encrypted_token",
        is_active=True,
    )
    db_session.add(conn)
    await db_session.commit()
    await db_session.refresh(conn)

    course = Course(
        lms_connection_id=conn.id,
        external_course_id="CS500",
        course_name="Operating Systems",
        course_code="CS-500",
        is_monitored=True,
    )
    db_session.add(course)
    await db_session.commit()
    await db_session.refresh(course)

    task_spec_data = {
        "category": "programming",
        "primary_discipline": "Computer Science",
        "required_deliverables": [{"format": "py", "filename": "memory_allocator.py", "description": "Allocator"}],
        "required_languages": ["python"],
        "rubric": [{"criterion_name": "Allocation Correctness", "max_points": 100.0, "description": "First-fit logic"}],
        "is_ambiguous": False,
        "confidence_score": 0.99,
    }

    assignment = Assignment(
        course_id=course.id,
        external_assignment_id="ASSIGN_ALLOC_1",
        title="First-Fit Memory Allocator",
        description_text="Implement a first-fit heap allocator in Python with unit tests.",
        status="DOWNLOADED",
        category="programming",
        task_specification=task_spec_data,
    )
    db_session.add(assignment)
    await db_session.commit()
    await db_session.refresh(assignment)

    return {"user": user, "conn": conn, "course": course, "assignment": assignment}


@pytest.mark.asyncio
async def test_verification_orchestrator_passes_directly(db_session: AsyncSession, setup_assignment_for_verification):
    assign = setup_assignment_for_verification["assignment"]

    # 1. Setup mock for generation
    mock_solution = {
        "primary_language": "Python",
        "code_files": [{"filename": "alloc.py", "content": "class Allocator:\n    pass\n"}],
        "test_files": [{"filename": "test_alloc.py", "content": "def test_alloc():\n    assert True\n"}],
        "explanation": "Heap allocator using first-fit strategy.",
        "time_complexity": "O(n)",
        "space_complexity": "O(1)",
        "edge_cases_considered": ["Out of memory"],
    }
    # 2. Setup mock for QA review (high score -> passes)
    mock_qa = {
        "quality_score": 94.0,
        "is_passed": True,
        "rubric_evaluation": [
            {"criterion_name": "Allocation Correctness", "max_points": 100.0, "awarded_points": 94.0, "evaluation_notes": "Clean first-fit implementation."}
        ],
        "detected_flaws": [],
        "reviewer_comments": "Verified correct and passing all requirements.",
        "suggested_corrections": [],
    }

    mock_provider = MockAIProvider(canned_structured=mock_solution)
    manager = AIModelManager(db=db_session)
    manager.register_provider("mock", mock_provider)

    # First generate v1
    gen_orch = GenerationOrchestrator(db=db_session, model_manager=manager)
    await gen_orch.generate_assignment(assign.id)

    # Now switch canned response to QA evaluation
    mock_provider.canned_structured = mock_qa

    verifier = VerificationOrchestrator(db=db_session, model_manager=manager)
    result = await verifier.verify_and_improve(assign.id, max_iterations=3)

    assert result["status"] == "READY_FOR_APPROVAL"
    assert result["is_passed"] is True
    assert result["quality_score"] == 94.0
    assert result["iterations_used"] == 1

    # Check database state
    await db_session.refresh(assign)
    assert assign.status == "READY_FOR_APPROVAL"

    review_stmt = select(ReviewResult).where(ReviewResult.id == result["review_id"])
    review_res = await db_session.execute(review_stmt)
    review = review_res.scalar_one_or_none()
    assert review is not None
    assert review.is_passed is True
    assert float(review.quality_score) == 94.0


@pytest.mark.asyncio
async def test_verification_orchestrator_self_correction_cycle(db_session: AsyncSession, setup_assignment_for_verification):
    assign = setup_assignment_for_verification["assignment"]

    mock_solution = {
        "primary_language": "Python",
        "code_files": [{"filename": "alloc.py", "content": "class Allocator:\n    pass\n"}],
        "test_files": [{"filename": "test_alloc.py", "content": "def test_alloc():\n    assert True\n"}],
        "explanation": "Heap allocator using first-fit strategy.",
        "time_complexity": "O(n)",
        "space_complexity": "O(1)",
        "edge_cases_considered": ["Out of memory"],
    }

    # First evaluation fails (score 65.0), second passes (score 92.0)
    eval_fail = {
        "quality_score": 65.0,
        "is_passed": False,
        "rubric_evaluation": [
            {"criterion_name": "Allocation Correctness", "max_points": 100.0, "awarded_points": 65.0, "evaluation_notes": "Fragmentation handling missing."}
        ],
        "detected_flaws": [
            {"severity": "warning", "category": "rubric_gap", "description": "Coalescing free blocks omitted.", "suggested_fix": "Implement merge_adjacent_blocks."}
        ],
        "reviewer_comments": "Missing block coalescing logic.",
        "suggested_corrections": ["Add coalescing logic to free()."],
    }
    eval_pass = {
        "quality_score": 92.0,
        "is_passed": True,
        "rubric_evaluation": [
            {"criterion_name": "Allocation Correctness", "max_points": 100.0, "awarded_points": 92.0, "evaluation_notes": "Coalescing logic successfully added."}
        ],
        "detected_flaws": [],
        "reviewer_comments": "Defects corrected in Cycle 2.",
        "suggested_corrections": [],
    }

    mock_provider = MockAIProvider(canned_structured=mock_solution)
    manager = AIModelManager(db=db_session)
    manager.register_provider("mock", mock_provider)

    gen_orch = GenerationOrchestrator(db=db_session, model_manager=manager)
    await gen_orch.generate_assignment(assign.id)

    # Dynamic mock: on first QA call return eval_fail, then mock_solution for correction, then eval_pass
    eval_sequence = [eval_fail, mock_solution, eval_pass]
    sequence_idx = 0

    original_gen = mock_provider.generate_structured

    async def dynamic_structured(messages, schema, options=None):
        nonlocal sequence_idx
        if sequence_idx < len(eval_sequence):
            res_data = eval_sequence[sequence_idx]
            sequence_idx += 1
            return schema.model_validate(res_data)
        return await original_gen(messages, schema, options)

    mock_provider.generate_structured = dynamic_structured  # type: ignore

    verifier = VerificationOrchestrator(db=db_session, model_manager=manager)
    result = await verifier.verify_and_improve(assign.id, max_iterations=3)

    assert result["status"] == "READY_FOR_APPROVAL"
    assert result["is_passed"] is True
    assert result["quality_score"] == 92.0
    assert result["iterations_used"] == 2

    # Check reviews created in DB
    reviews_stmt = (
        select(ReviewResult)
        .join(GeneratedFile, ReviewResult.generated_file_id == GeneratedFile.id)
        .where(GeneratedFile.assignment_id == assign.id)
        .order_by(ReviewResult.iteration.asc())
    )
    reviews_res = await db_session.execute(reviews_stmt)
    all_reviews = reviews_res.scalars().all()
    assert len(all_reviews) == 2
    assert all_reviews[0].is_passed is False
    assert all_reviews[1].is_passed is True


# --- 4. VERIFICATION API ENDPOINT TESTS ---

@pytest.mark.asyncio
async def test_verification_api_endpoints(client: AsyncClient, db_session: AsyncSession, setup_assignment_for_verification):
    user = setup_assignment_for_verification["user"]
    assign = setup_assignment_for_verification["assignment"]
    token = create_access_token(user.id)
    headers = {"Authorization": f"Bearer {token}"}

    mock_solution = {
        "primary_language": "Python",
        "code_files": [{"filename": "alloc.py", "content": "class Allocator:\n    pass\n"}],
        "test_files": [{"filename": "test_alloc.py", "content": "def test_alloc():\n    assert True\n"}],
        "explanation": "Heap allocator using first-fit strategy.",
        "time_complexity": "O(n)",
        "space_complexity": "O(1)",
        "edge_cases_considered": ["Out of memory"],
    }
    mock_qa = {
        "quality_score": 95.0,
        "is_passed": True,
        "rubric_evaluation": [
            {"criterion_name": "Allocation Correctness", "max_points": 100.0, "awarded_points": 95.0, "evaluation_notes": "Excellent."}
        ],
        "detected_flaws": [],
        "reviewer_comments": "Independent QA verification passed.",
        "suggested_corrections": [],
    }

    mock_provider = MockAIProvider(canned_structured=mock_solution)
    AIModelManager.set_global_override(mock_provider)

    try:
        # First generate
        gen_resp = await client.post(f"/api/v1/workflows/{assign.id}/generate", headers=headers)
        assert gen_resp.status_code == 200

        # Switch to QA mock
        mock_provider.canned_structured = mock_qa

        # 1. POST /api/v1/workflows/{id}/verify
        verify_resp = await client.post(f"/api/v1/workflows/{assign.id}/verify", headers=headers)
        assert verify_resp.status_code == 200
        verify_data = verify_resp.json()
        assert verify_data["status"] == "READY_FOR_APPROVAL"
        assert verify_data["is_passed"] is True
        assert verify_data["quality_score"] == 95.0
        assert verify_data["iterations_used"] == 1

        # 2. GET /api/v1/workflows/{id}/reviews
        reviews_resp = await client.get(f"/api/v1/workflows/{assign.id}/reviews", headers=headers)
        assert reviews_resp.status_code == 200
        reviews_list = reviews_resp.json()
        assert len(reviews_list) == 1
        assert reviews_list[0]["is_passed"] is True
        assert reviews_list[0]["quality_score"] == 95.0
        assert len(reviews_list[0]["rubric_evaluation"]) == 1

    finally:
        AIModelManager.set_global_override(None)
