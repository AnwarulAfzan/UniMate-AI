import logging
import os
from decimal import Decimal
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.assignment import Assignment
from app.models.file import GeneratedFile
from app.models.review import ReviewResult
from app.services.agents.analyzer import TaskSpecification
from app.services.agents.orchestrator import GenerationOrchestrator
from app.services.agents.qa_reviewer import QualityAssuranceAgent, QualityAssuranceEvaluation
from app.services.ai.manager import AIModelManager
from app.services.files.parser import DocumentParser
from app.services.sandbox.runner import SandboxExecutionResult, SandboxRunner

logger = logging.getLogger(__name__)


class VerificationOrchestrator:
    """Coordinates dual-agent verification, deterministic sandbox execution, and limited self-correction cycles."""

    MAX_IMPROVEMENT_CYCLES = 3
    PASSING_SCORE_THRESHOLD = 85.0

    def __init__(self, db: AsyncSession, model_manager: Optional[AIModelManager] = None):
        self.db = db
        self.model_manager = model_manager or AIModelManager(db=db)
        self.qa_agent = QualityAssuranceAgent(self.model_manager)
        self.generation_orchestrator = GenerationOrchestrator(db=db, model_manager=self.model_manager)

    async def _get_assignment(self, assignment_id: str) -> Assignment:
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
            raise ValueError(f"Assignment '{assignment_id}' not found.")
        return assignment

    async def verify_and_improve(
        self,
        assignment_id: str,
        max_iterations: int = MAX_IMPROVEMENT_CYCLES,
    ) -> Dict[str, Any]:
        """Run independent verification and up to max_iterations self-correction cycles."""
        assignment = await self._get_assignment(assignment_id)

        # Ensure deliverables exist; generate if needed
        files_stmt = select(GeneratedFile).where(GeneratedFile.assignment_id == assignment_id)
        files_res = await self.db.execute(files_stmt)
        existing_files = list(files_res.scalars().all())

        if not existing_files:
            gen_res = await self.generation_orchestrator.generate_assignment(assignment_id)
            if gen_res.get("status") == "NEEDS_STUDENT_INPUT":
                return gen_res
            files_res = await self.db.execute(files_stmt)
            existing_files = list(files_res.scalars().all())

        task_spec = TaskSpecification.model_validate(assignment.task_specification)
        category = (task_spec.category or "report").lower()

        last_evaluation: Optional[QualityAssuranceEvaluation] = None
        last_review_id: Optional[str] = None
        sandbox_result: Optional[SandboxExecutionResult] = None

        for iteration in range(1, max_iterations + 1):
            assignment.status = "REVIEWING"
            await self.db.commit()

            # Refresh generated files list from DB
            files_res = await self.db.execute(files_stmt)
            existing_files = list(files_res.scalars().all())

            # Find latest generated files version
            latest_version = max([gf.version_number for gf in existing_files], default=1)
            current_files = [gf for gf in existing_files if gf.version_number == latest_version]

            if not current_files:
                raise RuntimeError(f"No generated deliverables found for version {latest_version}.")

            # 1. Deterministic Sandbox Execution (for code deliverables)
            code_files: List[Dict[str, str]] = []
            test_files: List[Dict[str, str]] = []

            for gf in current_files:
                if gf.file_type in ["py", "python"]:
                    if os.path.exists(gf.file_path):
                        with open(gf.file_path, "r", encoding="utf-8") as f:
                            content = f.read()
                        if "test" in gf.filename.lower():
                            test_files.append({"filename": gf.filename, "content": content})
                        else:
                            code_files.append({"filename": gf.filename, "content": content})

            if category == "programming" and (code_files or test_files):
                assignment.status = "TESTING"
                await self.db.commit()
                sandbox_result = SandboxRunner.execute_python_code(
                    code_files=code_files,
                    test_files=test_files,
                    timeout_seconds=15,
                )

            # 2. Extract content summaries for all deliverable files
            deliverables_summary: Dict[str, str] = {}
            for gf in current_files:
                if os.path.exists(gf.file_path):
                    if gf.file_type in ["pdf", "docx", "doc"]:
                        deliverables_summary[gf.filename] = DocumentParser.extract_text(gf.file_path)
                    elif gf.file_type in ["zip"]:
                        deliverables_summary[gf.filename] = f"ZIP Archive: {gf.filename} ({gf.content_summary})"
                    else:
                        with open(gf.file_path, "r", encoding="utf-8", errors="replace") as f:
                            deliverables_summary[gf.filename] = f.read()

            # 3. Independent Quality Assurance Review
            description = assignment.description_text or assignment.description_html or ""
            last_evaluation = await self.qa_agent.evaluate(
                task_spec=task_spec,
                assignment_title=assignment.title,
                assignment_description=description,
                deliverable_files_summary=deliverables_summary,
                sandbox_results=sandbox_result,
                iteration=iteration,
            )

            # 4. Record Review Result
            primary_file = current_files[0]
            review_record = ReviewResult(
                generated_file_id=primary_file.id,
                iteration=iteration,
                is_passed=last_evaluation.is_passed,
                quality_score=Decimal(str(round(last_evaluation.quality_score, 2))),
                rubric_evaluation=[r.model_dump() for r in last_evaluation.rubric_evaluation],
                code_test_results=sandbox_result.model_dump() if sandbox_result else None,
                math_validation_results=None,
                detected_flaws=[f.model_dump() for f in last_evaluation.detected_flaws],
                reviewer_agent_comments=last_evaluation.reviewer_comments,
            )
            self.db.add(review_record)
            await self.db.commit()
            await self.db.refresh(review_record)
            last_review_id = review_record.id

            # 5. Check if passed or requires self-correction
            if last_evaluation.is_passed and last_evaluation.quality_score >= self.PASSING_SCORE_THRESHOLD:
                assignment.status = "READY_FOR_APPROVAL"
                await self.db.commit()
                return {
                    "assignment_id": assignment_id,
                    "status": "READY_FOR_APPROVAL",
                    "is_passed": True,
                    "quality_score": last_evaluation.quality_score,
                    "iterations_used": iteration,
                    "max_iterations": max_iterations,
                    "review_id": last_review_id,
                    "sandbox_results": sandbox_result.model_dump() if sandbox_result else None,
                    "evaluation": last_evaluation.model_dump(),
                }

            # If not passed and more iterations remain: Self-Correction Loop
            if iteration < max_iterations:
                assignment.status = "CORRECTING"
                await self.db.commit()

                # Build targeted correction guidance from QA critique
                critique_block = "\n".join([
                    f"• [{flaw.severity.upper()}] {flaw.description} -> Fix: {flaw.suggested_fix}"
                    for flaw in last_evaluation.detected_flaws
                ])
                correction_prompt = (
                    f"\n\n--- QUALITY ASSURANCE DEFECT CORRECTIONS (ITERATION {iteration}) ---\n"
                    f"The independent QA reviewer graded the previous draft {last_evaluation.quality_score:.1f}/100 and detected the following flaws:\n"
                    f"{critique_block}\n\n"
                    f"Suggested Actions:\n" + "\n".join([f"- {a}" for a in last_evaluation.suggested_corrections]) + "\n"
                    "Address each issue completely in this corrected version."
                )

                # Append QA feedback to assignment student response or prompt
                prior_notes = assignment.student_clarification_response or ""
                assignment.student_clarification_response = (
                    prior_notes + correction_prompt
                ).strip()
                await self.db.commit()

                # Trigger next version generation (e.g. v2, v3)
                await self.generation_orchestrator.generate_assignment(assignment_id)
                # Reload assignment with fresh generated files
                assignment = await self._get_assignment(assignment_id)

        # Max iterations reached
        assignment.status = "READY_FOR_APPROVAL"
        await self.db.commit()

        return {
            "assignment_id": assignment_id,
            "status": "READY_FOR_APPROVAL",
            "is_passed": last_evaluation.is_passed if last_evaluation else False,
            "quality_score": last_evaluation.quality_score if last_evaluation else 0.0,
            "iterations_used": max_iterations,
            "max_iterations": max_iterations,
            "review_id": last_review_id,
            "message": "Max improvement cycles reached. Assignment is ready for student review and final decision.",
            "sandbox_results": sandbox_result.model_dump() if sandbox_result else None,
            "evaluation": last_evaluation.model_dump() if last_evaluation else None,
        }
