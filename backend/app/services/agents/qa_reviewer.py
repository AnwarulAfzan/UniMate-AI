from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from app.services.agents.analyzer import TaskSpecification
from app.services.agents.base import BaseAgent
from app.services.ai.base import AIGenerationOptions, AIMessage, TaskType
from app.services.sandbox.runner import SandboxExecutionResult


class RubricItemScore(BaseModel):
    criterion_name: str = Field(..., description="Rubric criterion evaluated")
    max_points: float = Field(..., description="Maximum possible points for this item")
    awarded_points: float = Field(..., description="Points awarded based on strict objective assessment")
    evaluation_notes: str = Field(..., description="Reasoning and justification for the assigned score")


class DetectedFlaw(BaseModel):
    severity: str = Field(..., description="'critical' (fails build/spec), 'warning' (points deducted), 'suggestion' (polish)")
    category: str = Field(..., description="'logic', 'test_failure', 'rubric_gap', 'unit_mismatch', 'citation', 'style'")
    description: str = Field(..., description="Clear explanation of the error or inconsistency")
    suggested_fix: str = Field(..., description="Actionable instruction on how to correct this flaw")


class QualityAssuranceEvaluation(BaseModel):
    quality_score: float = Field(..., description="Overall rubric compliance score from 0.0 to 100.0")
    is_passed: bool = Field(..., description="True if quality_score >= 85.0 and no critical flaws exist")
    rubric_evaluation: List[RubricItemScore] = Field(default_factory=list, description="Itemized rubric scoring")
    detected_flaws: List[DetectedFlaw] = Field(default_factory=list, description="Identified errors, gaps, and flaws")
    reviewer_comments: str = Field(..., description="Comprehensive academic critique and assessment summary")
    suggested_corrections: List[str] = Field(
        default_factory=list,
        description="Priority corrective actions for the generation agent if iteration is needed",
    )


class QualityAssuranceAgent(BaseAgent):
    """Agent 7: Independent reviewer evaluating deliverables against rubric, calculations, and sandbox execution."""

    @property
    def agent_name(self) -> str:
        return "QualityAssuranceAgent"

    async def evaluate(
        self,
        task_spec: TaskSpecification,
        assignment_title: str,
        assignment_description: str,
        deliverable_files_summary: Dict[str, str],
        sandbox_results: Optional[SandboxExecutionResult] = None,
        iteration: int = 1,
        job_id: Optional[str] = None,
    ) -> QualityAssuranceEvaluation:
        """Independently review generated deliverables and grade against assignment rubrics."""
        system_prompt = (
            "You are the University Independent Quality Assurance and Academic Review Agent. "
            "You operate with STRICT DUAL-AGENT INDEPENDENCE: You did not generate this work, "
            "and your mandate is to rigorously evaluate it for correctness, rubric compliance, "
            "calculation accuracy, unit consistency, and code stability.\n\n"
            "Evaluation Rules:\n"
            "1. If Sandbox Execution Results report test failures or timeout errors, deduct points "
            "and record a CRITICAL severity flaw.\n"
            "2. Score every rubric criterion impartially based strictly on the deliverable contents.\n"
            "3. If mathematical equations or units are inconsistent, flag as a warning or critical flaw.\n"
            "4. A passing threshold is at least 85.0/100 points AND zero critical flaws.\n"
            "5. If improvements are needed, formulate explicit, actionable instructions for the generator."
        )

        sandbox_block = ""
        if sandbox_results:
            status_text = "PASSED" if sandbox_results.success else "FAILED"
            sandbox_block = (
                f"\n--- SANDBOX EXECUTION VERIFICATION ---\n"
                f"Result: {status_text} (Exit Code: {sandbox_results.exit_code})\n"
                f"Duration: {sandbox_results.execution_time_ms} ms\n"
                f"Tests Run: {sandbox_results.tests_run} (Passed: {sandbox_results.tests_passed}, Failed: {sandbox_results.tests_failed})\n"
                f"Captured Errors: {sandbox_results.errors_detected}\n"
                f"Stdout Snippet: {sandbox_results.stdout[:2000]}\n"
                f"Stderr Snippet: {sandbox_results.stderr[:2000]}\n"
            )

        files_narrative = []
        for fname, content in deliverable_files_summary.items():
            snippet = content[:3000] if len(content) > 3000 else content
            files_narrative.append(f"File [{fname}]:\n{snippet}\n")

        deliverables_block = "\n".join(files_narrative)

        user_content = (
            f"Assignment: {assignment_title} (Iteration {iteration})\n"
            f"Brief & Description:\n{assignment_description}\n"
            f"Discipline: {task_spec.primary_discipline} | Category: {task_spec.category}\n"
            f"Referencing Style: {task_spec.referencing_style or 'IEEE'}\n"
            f"Marking Rubric:\n{[r.model_dump() for r in task_spec.rubric]}\n"
            f"{sandbox_block}\n"
            f"--- GENERATED DELIVERABLE FILES ---\n"
            f"{deliverables_block}\n\n"
            "Conduct your independent review and return the QualityAssuranceEvaluation."
        )

        messages = [
            AIMessage(role="system", content=system_prompt),
            AIMessage(role="user", content=user_content),
        ]

        evaluation: QualityAssuranceEvaluation = await self.model_manager.execute_structured_generation(
            task_type=TaskType.INDEPENDENT_QA,
            agent_name=self.agent_name,
            messages=messages,
            response_schema=QualityAssuranceEvaluation,
            options=AIGenerationOptions(temperature=0.1, max_tokens=8192),
            job_id=job_id,
        )

        return evaluation
