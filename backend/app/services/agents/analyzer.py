from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from app.services.agents.base import BaseAgent
from app.services.ai.base import AIGenerationOptions, AIMessage, TaskType


class RubricCriterion(BaseModel):
    criterion_name: str
    max_points: float = 10.0
    description: str


class TaskSpecification(BaseModel):
    category: str = Field(..., description="programming, math_engineering, report, presentation, case_study, or essay")
    primary_discipline: str = Field(..., description="Engineering, Computer Science, Mathematics, Business, Science, Humanities")
    required_deliverables: List[Dict[str, str]] = Field(
        ...,
        description="e.g. [{'format': 'py', 'filename': 'avl_tree.py', 'description': 'Main algorithm'}]",
    )
    required_languages: List[str] = Field(default_factory=list, description="e.g. ['python', 'c++', 'matlab']")
    rubric: List[RubricCriterion] = Field(default_factory=list)
    word_count_target: Optional[int] = None
    referencing_style: Optional[str] = Field(default="IEEE", description="IEEE, APA, Harvard, Chicago, ACM")
    special_constraints: List[str] = Field(default_factory=list)
    is_ambiguous: bool = Field(default=False, description="True if instructions lack critical parameters or are contradictory")
    clarification_prompt: Optional[str] = Field(None, description="Clear, direct question to ask the student if ambiguous")
    confidence_score: float = Field(default=0.95, description="Confidence in extracted requirements (0.0 to 1.0)")


class AssignmentAnalysisAgent(BaseAgent):
    """Agent 2: Ingests assignment briefs and attachments to produce a structured task specification."""

    @property
    def agent_name(self) -> str:
        return "AssignmentAnalysisAgent"

    async def analyze(
        self,
        title: str,
        course_name: str,
        description: str,
        attachment_texts: Optional[Dict[str, str]] = None,
        job_id: Optional[str] = None,
    ) -> TaskSpecification:
        """Analyze assignment text and attachments to extract a formal TaskSpecification."""
        attachments_summary = ""
        if attachment_texts:
            for fname, text in attachment_texts.items():
                snippet = text[:4000] if len(text) > 4000 else text
                attachments_summary += f"\n--- ATTACHMENT: {fname} ---\n{snippet}\n"

        system_prompt = (
            "You are an expert University Assignment Analyst. Your responsibility is to analyze "
            "academic assignment descriptions and attached documents to extract a structured task specification.\n"
            "CRITICAL ACADEMIC INTEGRITY DIRECTIVE: If the instructions are missing critical inputs, datasets, "
            "or are contradictory, DO NOT invent missing requirements. Set is_ambiguous=true and formulate a clear clarification_prompt."
        )

        user_content = (
            f"Assignment Title: {title}\n"
            f"Course: {course_name}\n"
            f"Assignment Brief & Description:\n{description}\n"
            f"{attachments_summary}\n\n"
            "Extract the complete TaskSpecification with deliverables, category, languages, constraints, and rubric."
        )

        messages = [
            AIMessage(role="system", content=system_prompt),
            AIMessage(role="user", content=user_content),
        ]

        task_spec: TaskSpecification = await self.model_manager.execute_structured_generation(
            task_type=TaskType.REQUIREMENT_EXTRACTION,
            agent_name=self.agent_name,
            messages=messages,
            response_schema=TaskSpecification,
            options=AIGenerationOptions(temperature=0.1, max_tokens=3000),
            job_id=job_id,
        )

        return task_spec
