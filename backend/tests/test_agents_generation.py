import hashlib
import os
import tempfile
import zipfile
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import docx
from reportlab.lib.pagesizes import letter
from reportlab.platypus import Paragraph, SimpleDocTemplate
from reportlab.lib.styles import getSampleStyleSheet

from app.main import app
from app.models.assignment import Assignment, AssignmentFile
from app.models.course import Course
from app.models.file import GeneratedFile
from app.models.lms import LMSConnection
from app.models.user import User
from app.services.agents.analyzer import AssignmentAnalysisAgent, TaskSpecification
from app.services.agents.math_eng import MathEngineeringAgent, MathEngineeringSolution
from app.services.agents.orchestrator import GenerationOrchestrator
from app.services.agents.programmer import ProgrammingAgent, ProgrammingSolution
from app.services.agents.reporter import AcademicReportAgent, AcademicReportSolution
from app.services.ai.adapters import MockAIProvider
from app.services.ai.manager import AIModelManager
from app.services.auth_service import create_access_token, hash_password
from app.services.files.generator import FileGenerator
from app.services.files.parser import DocumentParser


# --- 1. FILE PARSING & GENERATION TESTS ---

def test_document_parser_plaintext():
    with tempfile.TemporaryDirectory() as td:
        txt_path = os.path.join(td, "instructions.txt")
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("Implement a self-balancing AVL Tree in Python with O(log n) search.")

        text = DocumentParser.extract_text(txt_path)
        assert "AVL Tree" in text
        assert "O(log n)" in text


def test_document_parser_docx():
    with tempfile.TemporaryDirectory() as td:
        docx_path = os.path.join(td, "brief.docx")
        doc = docx.Document()
        doc.add_heading("Thermodynamics Lab Report", level=1)
        doc.add_paragraph("Calculate the thermal efficiency of the Rankine cycle.")
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Inlet Pressure"
        table.cell(0, 1).text = "3.0 MPa"
        table.cell(1, 0).text = "Inlet Temp"
        table.cell(1, 1).text = "350 C"
        doc.save(docx_path)

        text = DocumentParser.extract_text(docx_path)
        assert "Thermodynamics Lab Report" in text
        assert "Rankine cycle" in text
        assert "3.0 MPa" in text


def test_document_parser_pdf():
    with tempfile.TemporaryDirectory() as td:
        pdf_path = os.path.join(td, "specification.pdf")
        doc = SimpleDocTemplate(pdf_path, pagesize=letter)
        styles = getSampleStyleSheet()
        story = [Paragraph("Computer Science Assignment: Multi-threaded Memory Allocator", styles["Heading1"])]
        doc.build(story)

        text = DocumentParser.extract_text(pdf_path)
        assert "Memory Allocator" in text


def test_file_generator_artifacts():
    with tempfile.TemporaryDirectory() as td:
        # 1. Source code file
        code_res = FileGenerator.generate_source_code_file(
            assignment_id="test-assign-1",
            filename="avl_tree.py",
            code_content="class AVLNode:\n    pass\n",
            version=1,
        )
        assert os.path.exists(code_res["file_path"])
        assert code_res["file_type"] == "py"
        assert len(code_res["sha256_checksum"]) == 64

        # Verify hash matches actual file contents
        with open(code_res["file_path"], "rb") as f:
            computed_hash = hashlib.sha256(f.read()).hexdigest()
        assert computed_hash == code_res["sha256_checksum"]

        # 2. PDF Report
        pdf_res = FileGenerator.generate_pdf_report(
            assignment_id="test-assign-1",
            filename="solution_report.pdf",
            title="Algorithm Analysis Report",
            course_name="CS-305 Data Structures",
            sections=[
                {"heading": "1. Approach", "content": "We implemented an AVL Tree."},
                {"heading": "2. Time Complexity", "content": "Search: O(log n), Insertion: O(log n)."},
            ],
            references=["Knuth, D. (1998). The Art of Computer Programming."],
            version=1,
        )
        assert os.path.exists(pdf_res["file_path"])
        assert pdf_res["file_type"] == "pdf"
        assert os.path.getsize(pdf_res["file_path"]) > 0

        # 3. DOCX Report
        docx_res = FileGenerator.generate_docx_report(
            assignment_id="test-assign-1",
            filename="solution_report.docx",
            title="Algorithm Analysis Report",
            course_name="CS-305 Data Structures",
            sections=[
                {"heading": "1. Approach", "content": "We implemented an AVL Tree."},
            ],
            references=["Knuth, D. (1998). The Art of Computer Programming."],
            version=1,
        )
        assert os.path.exists(docx_res["file_path"])
        assert docx_res["file_type"] == "docx"

        # 4. ZIP Package
        zip_res = FileGenerator.generate_zip_package(
            assignment_id="test-assign-1",
            zip_filename="deliverables.zip",
            files_to_pack=[code_res["file_path"], pdf_res["file_path"]],
            version=1,
        )
        assert os.path.exists(zip_res["file_path"])
        assert zip_res["file_type"] == "zip"

        with zipfile.ZipFile(zip_res["file_path"], "r") as zf:
            names = zf.namelist()
            assert "avl_tree.py" in names
            assert "solution_report.pdf" in names


# --- 2. SPECIALIZED MULTI-AGENT TESTS ---

@pytest.mark.asyncio
async def test_assignment_analysis_agent():
    mock_spec = {
        "category": "programming",
        "primary_discipline": "Computer Science",
        "required_deliverables": [{"format": "py", "filename": "avl_tree.py", "description": "AVL Tree implementation"}],
        "required_languages": ["python"],
        "rubric": [{"criterion_name": "Balancing Logic", "max_points": 40.0, "description": "Rotations correct"}],
        "word_count_target": None,
        "referencing_style": "IEEE",
        "special_constraints": ["Python 3.12", "Type hints required"],
        "is_ambiguous": False,
        "clarification_prompt": None,
        "confidence_score": 0.98,
    }
    mock_provider = MockAIProvider(canned_structured=mock_spec)
    manager = AIModelManager()
    manager.register_provider("mock", mock_provider)

    agent = AssignmentAnalysisAgent(manager)
    task_spec = await agent.analyze(
        title="AVL Tree Assignment",
        course_name="CS-305",
        description="Implement an AVL tree with unit tests in Python.",
    )

    assert task_spec.category == "programming"
    assert task_spec.primary_discipline == "Computer Science"
    assert task_spec.is_ambiguous is False
    assert len(task_spec.rubric) == 1
    assert task_spec.rubric[0].criterion_name == "Balancing Logic"


@pytest.mark.asyncio
async def test_analysis_agent_ambiguity_detection():
    # If the brief is incomplete, is_ambiguous should be True
    ambiguous_spec = {
        "category": "math_engineering",
        "primary_discipline": "Mechanical Engineering",
        "required_deliverables": [{"format": "pdf", "filename": "report.pdf", "description": "Report"}],
        "required_languages": [],
        "rubric": [],
        "word_count_target": 1000,
        "referencing_style": "IEEE",
        "special_constraints": [],
        "is_ambiguous": True,
        "clarification_prompt": "Please specify the turbine inlet steam mass flow rate.",
        "confidence_score": 0.60,
    }
    mock_provider = MockAIProvider(canned_structured=ambiguous_spec)
    manager = AIModelManager()
    manager.register_provider("mock", mock_provider)

    agent = AssignmentAnalysisAgent(manager)
    task_spec = await agent.analyze(
        title="Rankine Cycle",
        course_name="ENG-201",
        description="Calculate turbine power output. (Note: missing mass flow rate)",
    )

    assert task_spec.is_ambiguous is True
    assert "mass flow rate" in task_spec.clarification_prompt


@pytest.mark.asyncio
async def test_programming_agent():
    mock_solution = {
        "primary_language": "Python",
        "code_files": [{"filename": "avl.py", "content": "class AVL:\n    pass\n"}],
        "test_files": [{"filename": "test_avl.py", "content": "def test_avl():\n    assert True\n"}],
        "explanation": "The AVL tree maintains height balance via rotations.",
        "time_complexity": "O(log n) for search and insert",
        "space_complexity": "O(n) auxiliary memory",
        "edge_cases_considered": ["Duplicate keys", "Empty tree root"],
    }
    mock_provider = MockAIProvider(canned_structured=mock_solution)
    manager = AIModelManager()
    manager.register_provider("mock", mock_provider)

    agent = ProgrammingAgent(manager)
    task_spec = TaskSpecification(
        category="programming",
        primary_discipline="Computer Science",
        required_deliverables=[{"format": "py", "filename": "avl.py", "description": "AVL"}],
    )
    solution: ProgrammingSolution = await agent.solve(
        task_spec=task_spec,
        assignment_title="AVL Tree Implementation",
        assignment_description="Build balanced AVL tree",
    )

    assert solution.primary_language == "Python"
    assert len(solution.code_files) == 1
    assert len(solution.test_files) == 1
    assert "O(log n)" in solution.time_complexity


@pytest.mark.asyncio
async def test_math_engineering_agent():
    mock_solution = {
        "discipline": "Mechanical Engineering",
        "problem_statement_summary": "Determine turbine thermal efficiency under superheated steam inlet.",
        "given_parameters": {"Inlet Pressure (P1)": "3 MPa", "Inlet Temp (T1)": "350 C"},
        "assumptions": ["Steady flow", "Adiabatic turbine casing"],
        "governing_equations": ["η_th = W_net / Q_in"],
        "calculation_steps": [
            {
                "step_number": 1,
                "title": "Find inlet enthalpy h1",
                "formula": "Steam table lookup at 3 MPa, 350 C",
                "working": "h1 = 3115.3 kJ/kg, s1 = 6.7428 kJ/(kg*K)",
                "result_with_units": "3115.3 kJ/kg",
            }
        ],
        "final_answers": {"Thermal Efficiency": "38.2%"},
        "verifications_and_sanity_checks": ["Efficiency is below theoretical Carnot limit (55.4%)"],
        "report_sections": [{"heading": "System Diagram", "content": "Rankine cycle with 1 turbine."}],
    }
    mock_provider = MockAIProvider(canned_structured=mock_solution)
    manager = AIModelManager()
    manager.register_provider("mock", mock_provider)

    agent = MathEngineeringAgent(manager)
    task_spec = TaskSpecification(
        category="math_engineering",
        primary_discipline="Mechanical Engineering",
        required_deliverables=[{"format": "pdf", "filename": "solution.pdf", "description": "Report"}],
    )
    solution: MathEngineeringSolution = await agent.solve(
        task_spec=task_spec,
        assignment_title="Rankine Cycle Simulation",
        assignment_description="Compute turbine efficiency",
    )

    assert solution.discipline == "Mechanical Engineering"
    assert "3 MPa" in solution.given_parameters["Inlet Pressure (P1)"]
    assert len(solution.calculation_steps) == 1
    assert solution.final_answers["Thermal Efficiency"] == "38.2%"


@pytest.mark.asyncio
async def test_academic_report_agent():
    mock_report = {
        "title": "Impact of Generative AI on Modern University Pedagogy",
        "abstract_or_summary": "This study analyzes the cognitive shift and evaluation redesign in higher education.",
        "sections": [
            {"heading": "1. Introduction", "content": "Higher education institutions face unprecedented changes."},
            {"heading": "2. Literature Review", "content": "Recent literature highlights adaptive assessments."},
        ],
        "references": ["[1] Smith, J. (2024). AI in Academia. Journal of Higher Ed, 42(3), 112-125."],
        "word_count_estimate": 1500,
        "key_takeaways": ["Authentic assessment improves engagement."],
    }
    mock_provider = MockAIProvider(canned_structured=mock_report)
    manager = AIModelManager()
    manager.register_provider("mock", mock_provider)

    agent = AcademicReportAgent(manager)
    task_spec = TaskSpecification(
        category="report",
        primary_discipline="Social Sciences",
        required_deliverables=[{"format": "pdf", "filename": "paper.pdf", "description": "Paper"}],
        referencing_style="IEEE",
    )
    solution: AcademicReportSolution = await agent.solve(
        task_spec=task_spec,
        assignment_title="AI in University Pedagogy",
        assignment_description="Write 1500-word academic paper",
    )

    assert solution.title == "Impact of Generative AI on Modern University Pedagogy"
    assert len(solution.sections) == 2
    assert len(solution.references) == 1


# --- 3. END-TO-END ORCHESTRATOR TESTS ---

@pytest.fixture
async def setup_assignment_hierarchy(db_session: AsyncSession):
    """Fixture creating user, LMS connection, course, assignment, and file."""
    user = User(
        email="student@university.edu",
        hashed_password=hash_password("SafePassword123!"),
        full_name="Morgan Freeman",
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
        external_course_id="CS101",
        course_name="Data Structures & Algorithms",
        course_code="CS-101",
        is_monitored=True,
    )
    db_session.add(course)
    await db_session.commit()
    await db_session.refresh(course)

    assignment = Assignment(
        course_id=course.id,
        external_assignment_id="ASSIGN_901",
        title="Red-Black Tree Self-Balancing Simulator",
        description_text="Implement a Red-Black Tree in Python with automated unit tests and time complexity proof.",
        status="DOWNLOADED",
    )
    db_session.add(assignment)
    await db_session.commit()
    await db_session.refresh(assignment)

    return {"user": user, "conn": conn, "course": course, "assignment": assignment}


@pytest.mark.asyncio
async def test_orchestrator_full_generation_flow(db_session: AsyncSession, setup_assignment_hierarchy):
    assign = setup_assignment_hierarchy["assignment"]

    # Provide mock for analysis and generation
    mock_spec = {
        "category": "programming",
        "primary_discipline": "Computer Science",
        "required_deliverables": [{"format": "py", "filename": "rb_tree.py", "description": "RB Tree"}],
        "required_languages": ["python"],
        "rubric": [{"criterion_name": "Color Invariant", "max_points": 50.0, "description": "Black height invariant"}],
        "is_ambiguous": False,
        "clarification_prompt": None,
        "confidence_score": 0.99,
    }
    mock_solution = {
        "primary_language": "Python",
        "code_files": [{"filename": "rb_tree.py", "content": "class RBNode:\n    pass\n"}],
        "test_files": [{"filename": "test_rb_tree.py", "content": "def test_rb():\n    assert True\n"}],
        "explanation": "Red-Black Trees maintain balance through node color properties.",
        "time_complexity": "O(log n)",
        "space_complexity": "O(n)",
        "edge_cases_considered": ["Root insertion", "Double red violation"],
    }

    mock_provider = MockAIProvider()
    mock_provider.canned_structured = mock_spec

    manager = AIModelManager(db=db_session)
    manager.register_provider("mock", mock_provider)

    orchestrator = GenerationOrchestrator(db=db_session, model_manager=manager)

    # 1. Analyze
    analysis_res = await orchestrator.analyze_assignment(assign.id)
    assert analysis_res["status"] == "DOWNLOADED"
    assert analysis_res["is_ambiguous"] is False
    assert analysis_res["task_specification"]["category"] == "programming"

    # Swap mock payload to programming solution
    mock_provider.canned_structured = mock_solution

    # 2. Generate
    gen_res = await orchestrator.generate_assignment(assign.id)
    assert gen_res["status"] == "TESTING"
    assert gen_res["category"] == "programming"
    assert gen_res["files_count"] == 4  # source, test, zip, pdf documentation
    assert gen_res["version"] == 1

    # Check files in database
    await db_session.refresh(assign)
    assert assign.status == "TESTING"
    files_stmt = select(GeneratedFile).where(GeneratedFile.assignment_id == assign.id)
    files_res = await db_session.execute(files_stmt)
    gen_files = files_res.scalars().all()
    assert len(gen_files) == 4
    for gf in gen_files:
        assert os.path.exists(gf.file_path)
        assert len(gf.sha256_checksum) == 64


@pytest.mark.asyncio
async def test_orchestrator_ambiguity_and_clarification_flow(db_session: AsyncSession, setup_assignment_hierarchy):
    assign = setup_assignment_hierarchy["assignment"]

    # Ambiguous mock spec
    ambiguous_spec = {
        "category": "programming",
        "primary_discipline": "Computer Science",
        "required_deliverables": [{"format": "py", "filename": "solution.py", "description": "Code"}],
        "is_ambiguous": True,
        "clarification_prompt": "Are non-unique keys permitted in the tree?",
    }
    mock_provider = MockAIProvider(canned_structured=ambiguous_spec)
    manager = AIModelManager(db=db_session)
    manager.register_provider("mock", mock_provider)

    orchestrator = GenerationOrchestrator(db=db_session, model_manager=manager)

    # 1. Run analysis -> Detects ambiguity
    res = await orchestrator.analyze_assignment(assign.id)
    assert res["status"] == "NEEDS_STUDENT_INPUT"
    assert res["is_ambiguous"] is True
    assert "non-unique keys" in res["clarification_prompt"]

    await db_session.refresh(assign)
    assert assign.status == "NEEDS_STUDENT_INPUT"

    # Attempting to generate while ambiguous returns warning
    gen_res = await orchestrator.generate_assignment(assign.id)
    assert gen_res["status"] == "NEEDS_STUDENT_INPUT"

    # 2. Student clarifies
    resolved_spec = dict(ambiguous_spec)
    resolved_spec["is_ambiguous"] = False
    resolved_spec["clarification_prompt"] = None
    mock_provider.canned_structured = resolved_spec

    clarify_res = await orchestrator.clarify_assignment(
        assign.id, "Duplicate keys should not be permitted; raise ValueError."
    )
    assert clarify_res["status"] == "DOWNLOADED"

    await db_session.refresh(assign)
    assert assign.status == "DOWNLOADED"
    assert assign.student_clarification_response == "Duplicate keys should not be permitted; raise ValueError."


# --- 4. WORKFLOW REST API ENDPOINT TESTS ---

@pytest.mark.asyncio
async def test_workflow_api_endpoints(client: AsyncClient, db_session: AsyncSession, setup_assignment_hierarchy):
    user = setup_assignment_hierarchy["user"]
    assign = setup_assignment_hierarchy["assignment"]
    token = create_access_token(user.id)
    headers = {"Authorization": f"Bearer {token}"}

    # Setup mock adapter for API requests
    mock_spec = {
        "category": "report",
        "primary_discipline": "Business",
        "required_deliverables": [{"format": "pdf", "filename": "case.pdf", "description": "Case Study"}],
        "word_count_target": 1200,
        "referencing_style": "APA",
        "is_ambiguous": False,
    }
    mock_report = {
        "title": "Business Transformation Analysis",
        "abstract_or_summary": "Analysis of corporate pivot strategies.",
        "sections": [{"heading": "Executive Summary", "content": "Strategic framework analysis."}],
        "references": ["Porter, M. (1985). Competitive Advantage."],
        "word_count_estimate": 1200,
    }
    mock_provider = MockAIProvider(canned_structured=mock_spec)
    AIModelManager.set_global_override(mock_provider)

    try:
        # 1. POST /api/v1/workflows/{id}/analyze
        resp = await client.post(f"/api/v1/workflows/{assign.id}/analyze", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "DOWNLOADED"
        assert data["task_specification"]["category"] == "report"

        # Change canned structured output to report
        mock_provider.canned_structured = mock_report

        # 2. POST /api/v1/workflows/{id}/generate
        resp = await client.post(f"/api/v1/workflows/{assign.id}/generate", headers=headers)
        assert resp.status_code == 200
        gen_data = resp.json()
        assert gen_data["status"] == "TESTING"
        assert gen_data["files_count"] == 2  # PDF and DOCX
        assert len(gen_data["files"]) == 2

        file_id = gen_data["files"][0]["id"]

        # 3. GET /api/v1/workflows/{id}/files
        resp = await client.get(f"/api/v1/workflows/{assign.id}/files", headers=headers)
        assert resp.status_code == 200
        files_list = resp.json()
        assert len(files_list) == 2
        assert files_list[0]["version_number"] == 1

        # 4. GET /api/v1/workflows/{id}/files/{file_id}/download
        resp = await client.get(f"/api/v1/workflows/{assign.id}/files/{file_id}/download", headers=headers)
        assert resp.status_code == 200
        assert len(resp.content) > 0
        assert "Content-Disposition" in resp.headers
    finally:
        AIModelManager.set_global_override(None)
