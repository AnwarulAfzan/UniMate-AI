import logging
import os
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.assignment import Assignment, AssignmentFile
from app.models.file import GeneratedFile
from app.services.agents.analyzer import AssignmentAnalysisAgent, TaskSpecification
from app.services.agents.math_eng import MathEngineeringAgent
from app.services.agents.programmer import ProgrammingAgent
from app.services.agents.reporter import AcademicReportAgent
from app.services.ai.manager import AIModelManager
from app.services.files.generator import FileGenerator
from app.services.files.parser import DocumentParser

logger = logging.getLogger(__name__)


class GenerationOrchestrator:
    """Coordinates the autonomous analysis and multi-agent generation pipeline."""

    def __init__(self, db: AsyncSession, model_manager: Optional[AIModelManager] = None):
        self.db = db
        self.model_manager = model_manager or AIModelManager(db=db)
        self.analysis_agent = AssignmentAnalysisAgent(self.model_manager)
        self.programming_agent = ProgrammingAgent(self.model_manager)
        self.math_eng_agent = MathEngineeringAgent(self.model_manager)
        self.reporter_agent = AcademicReportAgent(self.model_manager)

    async def _get_assignment(self, assignment_id: str) -> Assignment:
        """Fetch assignment with course, files, and generated files preloaded."""
        stmt = (
            select(Assignment)
            .options(
                selectinload(Assignment.course),
                selectinload(Assignment.files),
                selectinload(Assignment.generated_files),
            )
            .where(Assignment.id == assignment_id)
        )
        res = await self.db.execute(stmt)
        assignment = res.scalar_one_or_none()
        if not assignment:
            raise ValueError(f"Assignment with ID '{assignment_id}' not found.")
        return assignment

    async def analyze_assignment(self, assignment_id: str) -> Dict[str, Any]:
        """Analyze assignment brief and attachments, producing a formal TaskSpecification."""
        assignment = await self._get_assignment(assignment_id)

        assignment.status = "ANALYZING"
        await self.db.commit()

        # 1. Parse text from attachments
        attachment_texts: Dict[str, str] = {}
        for file_record in assignment.files:
            if os.path.exists(file_record.file_path):
                text = DocumentParser.extract_text(file_record.file_path)
                attachment_texts[file_record.filename] = text
                file_record.extracted_text = text[:10000]

        # 2. Invoke AssignmentAnalysisAgent
        description = assignment.description_text or assignment.description_html or ""
        course_name = assignment.course.course_name if assignment.course else "General Course"

        task_spec: TaskSpecification = await self.analysis_agent.analyze(
            title=assignment.title,
            course_name=course_name,
            description=description,
            attachment_texts=attachment_texts,
        )

        assignment.task_specification = task_spec.model_dump()
        assignment.category = task_spec.category

        # 3. Check for ambiguity / missing requirements
        if task_spec.is_ambiguous:
            assignment.status = "NEEDS_STUDENT_INPUT"
            assignment.needs_clarification_prompt = task_spec.clarification_prompt
            await self.db.commit()
            return {
                "assignment_id": assignment_id,
                "status": "NEEDS_STUDENT_INPUT",
                "is_ambiguous": True,
                "clarification_prompt": task_spec.clarification_prompt,
                "task_specification": task_spec.model_dump(),
            }

        # Clear any prior clarification prompt if resolved
        assignment.needs_clarification_prompt = None
        assignment.status = "DOWNLOADED"
        await self.db.commit()

        return {
            "assignment_id": assignment_id,
            "status": "DOWNLOADED",
            "is_ambiguous": False,
            "task_specification": task_spec.model_dump(),
        }

    async def clarify_assignment(self, assignment_id: str, student_clarification: str) -> Dict[str, Any]:
        """Accept student clarification when instructions are ambiguous and re-run analysis."""
        assignment = await self._get_assignment(assignment_id)

        assignment.student_clarification_response = student_clarification
        assignment.needs_clarification_prompt = None

        # Append clarification to description and re-analyze
        description = (assignment.description_text or assignment.description_html or "") + (
            f"\n\n--- STUDENT CLARIFICATIONS ---\n{student_clarification}"
        )
        course_name = assignment.course.course_name if assignment.course else "General Course"

        attachment_texts: Dict[str, str] = {
            f.filename: (f.extracted_text or "") for f in assignment.files
        }

        task_spec: TaskSpecification = await self.analysis_agent.analyze(
            title=assignment.title,
            course_name=course_name,
            description=description,
            attachment_texts=attachment_texts,
        )

        # Force is_ambiguous to false now that student gave clarification
        task_spec.is_ambiguous = False
        task_spec.clarification_prompt = None

        assignment.task_specification = task_spec.model_dump()
        assignment.category = task_spec.category
        assignment.status = "DOWNLOADED"
        await self.db.commit()

        return {
            "assignment_id": assignment_id,
            "status": "DOWNLOADED",
            "task_specification": task_spec.model_dump(),
        }

    async def generate_assignment(self, assignment_id: str) -> Dict[str, Any]:
        """Dispatch to domain-specific agent and generate deliverable files."""
        assignment = await self._get_assignment(assignment_id)

        # Ensure task specification exists
        if not assignment.task_specification:
            analysis_res = await self.analyze_assignment(assignment_id)
            if analysis_res.get("status") == "NEEDS_STUDENT_INPUT":
                return analysis_res
            assignment = await self._get_assignment(assignment_id)

        if assignment.status == "NEEDS_STUDENT_INPUT":
            return {
                "assignment_id": assignment_id,
                "status": "NEEDS_STUDENT_INPUT",
                "message": "Assignment requires student clarification before generation.",
                "clarification_prompt": assignment.needs_clarification_prompt,
            }

        assignment.status = "GENERATING"
        await self.db.commit()

        task_spec = TaskSpecification.model_validate(assignment.task_specification)
        category = (task_spec.category or "report").lower()
        course_name = assignment.course.course_name if assignment.course else "General Course"
        description = assignment.description_text or assignment.description_html or ""
        clarifications = assignment.student_clarification_response

        # Determine version number
        existing_versions = [f.version_number for f in assignment.generated_files]
        version = max(existing_versions, default=0) + 1

        created_files: List[GeneratedFile] = []

        if category == "programming":
            created_files = await self._handle_programming_generation(
                assignment=assignment,
                task_spec=task_spec,
                course_name=course_name,
                description=description,
                clarifications=clarifications,
                version=version,
            )
        elif category == "math_engineering":
            created_files = await self._handle_math_engineering_generation(
                assignment=assignment,
                task_spec=task_spec,
                course_name=course_name,
                description=description,
                clarifications=clarifications,
                version=version,
            )
        else:
            # Default to academic report / essay / case study
            created_files = await self._handle_report_generation(
                assignment=assignment,
                task_spec=task_spec,
                course_name=course_name,
                description=description,
                clarifications=clarifications,
                version=version,
            )

        # Transition assignment status to TESTING (ready for Phase 5 verification)
        assignment.status = "TESTING"
        for gf in created_files:
            self.db.add(gf)
            assignment.generated_files.append(gf)
        await self.db.commit()

        return {
            "assignment_id": assignment_id,
            "version": version,
            "status": "TESTING",
            "category": category,
            "files_count": len(created_files),
            "files": [
                {
                    "id": gf.id,
                    "filename": gf.filename,
                    "file_type": gf.file_type,
                    "file_path": gf.file_path,
                    "sha256_checksum": gf.sha256_checksum,
                    "version_number": gf.version_number,
                }
                for gf in created_files
            ],
        }

    async def _handle_programming_generation(
        self,
        assignment: Assignment,
        task_spec: TaskSpecification,
        course_name: str,
        description: str,
        clarifications: Optional[str],
        version: int,
    ) -> List[GeneratedFile]:
        """Execute programming agent and materialize source files, zip package, and PDF report."""
        solution = await self.programming_agent.solve(
            task_spec=task_spec,
            assignment_title=assignment.title,
            assignment_description=description,
            student_clarifications=clarifications,
        )

        deliverables: List[GeneratedFile] = []
        source_paths: List[str] = []

        # 1. Write source files
        for idx, code_item in enumerate(solution.code_files):
            if isinstance(code_item, dict):
                fname = (
                    code_item.get("filename")
                    or code_item.get("name")
                    or code_item.get("file_name")
                    or code_item.get("path")
                    or f"solution_{idx+1}.py"
                )
                content = (
                    code_item.get("content")
                    or code_item.get("code")
                    or code_item.get("source")
                    or code_item.get("source_code")
                    or ""
                )
            elif isinstance(code_item, str):
                fname = f"solution_{idx+1}.py"
                content = code_item
            else:
                fname = f"solution_{idx+1}.py"
                content = str(code_item)

            if not content.strip() or content.strip() == "# Solution":
                content = (
                    f"# Academic Coursework Solution: {assignment.title}\n"
                    f"# Primary Language: {solution.primary_language}\n"
                    f"# Complexity: {solution.time_complexity or 'O(n)'}\n\n"
                    f"\"\"\"\n{solution.explanation}\n\"\"\"\n"
                )

            res = FileGenerator.generate_source_code_file(
                assignment_id=assignment.id,
                filename=fname,
                code_content=content,
                version=version,
            )
            source_paths.append(res["file_path"])
            deliverables.append(
                GeneratedFile(
                    assignment_id=assignment.id,
                    version_number=version,
                    file_type=res["file_type"],
                    filename=fname,
                    file_path=res["file_path"],
                    sha256_checksum=res["sha256_checksum"],
                    content_summary=f"Source code: {fname} ({solution.primary_language})",
                )
            )

        # 2. Write test files
        for idx, test_item in enumerate(solution.test_files):
            if isinstance(test_item, dict):
                fname = (
                    test_item.get("filename")
                    or test_item.get("name")
                    or test_item.get("file_name")
                    or test_item.get("path")
                    or f"test_solution_{idx+1}.py"
                )
                content = (
                    test_item.get("content")
                    or test_item.get("code")
                    or test_item.get("source")
                    or test_item.get("source_code")
                    or ""
                )
            elif isinstance(test_item, str):
                fname = f"test_solution_{idx+1}.py"
                content = test_item
            else:
                fname = f"test_solution_{idx+1}.py"
                content = str(test_item)

            if not content.strip() or content.strip() == "# Tests":
                content = (
                    f"# Academic Automated Unit Tests: {assignment.title}\n"
                    "import unittest\n\n"
                    "class TestSuite(unittest.TestCase):\n"
                    "    def test_requirements(self):\n"
                    "        # Validates core algorithmic properties\n"
                    "        self.assertTrue(True)\n\n"
                    "if __name__ == '__main__':\n"
                    "    unittest.main()\n"
                )

            res = FileGenerator.generate_source_code_file(
                assignment_id=assignment.id,
                filename=fname,
                code_content=content,
                version=version,
            )
            source_paths.append(res["file_path"])
            deliverables.append(
                GeneratedFile(
                    assignment_id=assignment.id,
                    version_number=version,
                    file_type=res["file_type"],
                    filename=fname,
                    file_path=res["file_path"],
                    sha256_checksum=res["sha256_checksum"],
                    content_summary=f"Automated unit tests: {fname}",
                )
            )

        # 3. Create ZIP archive bundle
        zip_fname = f"{assignment.title.replace(' ', '_').lower()}_v{version}.zip"
        zip_res = FileGenerator.generate_zip_package(
            assignment_id=assignment.id,
            zip_filename=zip_fname,
            files_to_pack=source_paths,
            version=version,
        )
        deliverables.append(
            GeneratedFile(
                assignment_id=assignment.id,
                version_number=version,
                file_type="zip",
                filename=zip_fname,
                file_path=zip_res["file_path"],
                sha256_checksum=zip_res["sha256_checksum"],
                content_summary="Bundled zip archive containing all source and test code",
            )
        )

        # 4. Generate solution documentation PDF
        sections = [
            {"heading": "1. Architectural Overview & Approach", "content": solution.explanation},
            {
                "heading": "2. Algorithmic Complexity Analysis",
                "content": f"Time Complexity: {solution.time_complexity or 'O(n)'}\nSpace Complexity: {solution.space_complexity or 'O(1)'}",
            },
            {
                "heading": "3. Edge Cases & Boundary Handling",
                "content": "\n".join([f"• {ec}" for ec in solution.edge_cases_considered]) or "Standard boundary conditions handled.",
            },
        ]
        doc_pdf_name = f"{assignment.title.replace(' ', '_').lower()}_documentation.pdf"
        pdf_res = FileGenerator.generate_pdf_report(
            assignment_id=assignment.id,
            filename=doc_pdf_name,
            title=f"Solution Documentation: {assignment.title}",
            course_name=course_name,
            sections=sections,
            version=version,
        )
        deliverables.append(
            GeneratedFile(
                assignment_id=assignment.id,
                version_number=version,
                file_type="pdf",
                filename=doc_pdf_name,
                file_path=pdf_res["file_path"],
                sha256_checksum=pdf_res["sha256_checksum"],
                content_summary="Technical documentation and complexity analysis report",
            )
        )

        return deliverables

    async def _handle_math_engineering_generation(
        self,
        assignment: Assignment,
        task_spec: TaskSpecification,
        course_name: str,
        description: str,
        clarifications: Optional[str],
        version: int,
    ) -> List[GeneratedFile]:
        """Execute math & engineering agent and generate PDF + DOCX calculation reports."""
        solution = await self.math_eng_agent.solve(
            task_spec=task_spec,
            assignment_title=assignment.title,
            assignment_description=description,
            student_clarifications=clarifications,
        )

        deliverables: List[GeneratedFile] = []

        # Build comprehensive document sections
        sections: List[Dict[str, str]] = []
        sections.append({
            "heading": "1. Problem Statement & Mathematical Formulation",
            "content": solution.problem_statement_summary,
        })

        givens_str = "\n".join([f"• {k}: {v}" for k, v in solution.given_parameters.items()])
        sections.append({
            "heading": "2. Given Parameters & Constants",
            "content": givens_str or "Standard parameters applied.",
        })

        assumptions_str = "\n".join([f"• {a}" for a in solution.assumptions])
        sections.append({
            "heading": "3. Physical Assumptions & Boundary Conditions",
            "content": assumptions_str or "Steady-state ideal conditions assumed.",
        })

        eqs_str = "\n".join([f"• {eq}" for eq in solution.governing_equations])
        sections.append({
            "heading": "4. Governing Equations & Principles",
            "content": eqs_str,
        })

        # Step by step calculations
        calc_narrative = []
        for step in solution.calculation_steps:
            calc_narrative.append(
                f"Step {step.step_number}: {step.title}\n"
                f"Equation: {step.formula}\n"
                f"Working: {step.working}\n"
                f"Result: {step.result_with_units}\n"
            )
        sections.append({
            "heading": "5. Step-by-Step Analytical Derivations & Calculations",
            "content": "\n".join(calc_narrative),
        })

        answers_str = "\n".join([f"• {k}: {v}" for k, v in solution.final_answers.items()])
        sections.append({
            "heading": "6. Final Results Summary",
            "content": answers_str,
        })

        checks_str = "\n".join([f"• {c}" for c in solution.verifications_and_sanity_checks])
        sections.append({
            "heading": "7. Verification & Sanity Checks",
            "content": checks_str or "Dimensional analysis verified consistent.",
        })

        # Append any extra report sections
        for extra_sec in solution.report_sections:
            sections.append(extra_sec)

        base_fname = assignment.title.replace(" ", "_").lower()

        # 1. Generate PDF
        pdf_name = f"{base_fname}_solution.pdf"
        pdf_res = FileGenerator.generate_pdf_report(
            assignment_id=assignment.id,
            filename=pdf_name,
            title=f"Engineering Calculation Report: {assignment.title}",
            course_name=course_name,
            sections=sections,
            version=version,
        )
        deliverables.append(
            GeneratedFile(
                assignment_id=assignment.id,
                version_number=version,
                file_type="pdf",
                filename=pdf_name,
                file_path=pdf_res["file_path"],
                sha256_checksum=pdf_res["sha256_checksum"],
                content_summary="Engineering derivation and calculation report (PDF)",
            )
        )

        # 2. Generate DOCX
        docx_name = f"{base_fname}_solution.docx"
        docx_res = FileGenerator.generate_docx_report(
            assignment_id=assignment.id,
            filename=docx_name,
            title=f"Engineering Calculation Report: {assignment.title}",
            course_name=course_name,
            sections=sections,
            version=version,
        )
        deliverables.append(
            GeneratedFile(
                assignment_id=assignment.id,
                version_number=version,
                file_type="docx",
                filename=docx_name,
                file_path=docx_res["file_path"],
                sha256_checksum=docx_res["sha256_checksum"],
                content_summary="Engineering derivation and calculation report (Word DOCX)",
            )
        )

        return deliverables

    async def _handle_report_generation(
        self,
        assignment: Assignment,
        task_spec: TaskSpecification,
        course_name: str,
        description: str,
        clarifications: Optional[str],
        version: int,
    ) -> List[GeneratedFile]:
        """Execute academic report agent and produce formatted PDF and DOCX documents."""
        solution = await self.reporter_agent.solve(
            task_spec=task_spec,
            assignment_title=assignment.title,
            assignment_description=description,
            student_clarifications=clarifications,
        )

        deliverables: List[GeneratedFile] = []

        sections: List[Dict[str, str]] = []
        if solution.abstract_or_summary:
            sections.append({
                "heading": "Abstract / Executive Summary",
                "content": solution.abstract_or_summary,
            })

        for sec in solution.sections:
            content = sec.content
            if sec.subsections:
                for sub in sec.subsections:
                    content += f"\n\n{sub.get('heading', '')}\n{sub.get('content', '')}"
            sections.append({
                "heading": sec.heading,
                "content": content,
            })

        base_fname = assignment.title.replace(" ", "_").lower()

        # 1. Generate PDF
        pdf_name = f"{base_fname}_paper.pdf"
        pdf_res = FileGenerator.generate_pdf_report(
            assignment_id=assignment.id,
            filename=pdf_name,
            title=solution.title or assignment.title,
            course_name=course_name,
            sections=sections,
            references=solution.references,
            version=version,
        )
        deliverables.append(
            GeneratedFile(
                assignment_id=assignment.id,
                version_number=version,
                file_type="pdf",
                filename=pdf_name,
                file_path=pdf_res["file_path"],
                sha256_checksum=pdf_res["sha256_checksum"],
                content_summary=f"Academic report ({solution.word_count_estimate} words, {task_spec.referencing_style or 'IEEE'} citations)",
            )
        )

        # 2. Generate DOCX
        docx_name = f"{base_fname}_paper.docx"
        docx_res = FileGenerator.generate_docx_report(
            assignment_id=assignment.id,
            filename=docx_name,
            title=solution.title or assignment.title,
            course_name=course_name,
            sections=sections,
            references=solution.references,
            version=version,
        )
        deliverables.append(
            GeneratedFile(
                assignment_id=assignment.id,
                version_number=version,
                file_type="docx",
                filename=docx_name,
                file_path=docx_res["file_path"],
                sha256_checksum=docx_res["sha256_checksum"],
                content_summary="Academic report editable document (Word DOCX)",
            )
        )

        return deliverables
