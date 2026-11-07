from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from app.services.agents.base import BaseAgent
from app.services.agents.analyzer import TaskSpecification
from app.services.ai.base import AIGenerationOptions, AIMessage, TaskType


class ReportSection(BaseModel):
    heading: str = Field(..., description="Section title, e.g. '1. Introduction', '2. Methodology'")
    content: str = Field(..., description="Paragraph text and academic narrative for this section")
    subsections: Optional[List[Dict[str, str]]] = Field(
        default=None,
        description="Optional nested subsections: [{'heading': '2.1 Data Collection', 'content': '...'}]",
    )


class AcademicReportSolution(BaseModel):
    title: str = Field(..., description="Formal academic title of the report or paper")
    abstract_or_summary: Optional[str] = Field(None, description="Executive summary or academic abstract")
    sections: List[ReportSection] = Field(..., description="Ordered body sections of the report")
    references: List[str] = Field(
        default_factory=list,
        description="Properly formatted bibliographic citations adhering to target style (IEEE, APA, Harvard)",
    )
    word_count_estimate: int = Field(default=0, description="Approximate word count of generated document")
    key_takeaways: List[str] = Field(
        default_factory=list,
        description="Concise bullet points highlighting key contributions or conclusions",
    )


class AcademicReportAgent(BaseAgent):
    """Agent 3 & 6: Prepares comprehensive academic reports, case studies, essays, and literature reviews."""

    @property
    def agent_name(self) -> str:
        return "AcademicReportAgent"

    async def solve(
        self,
        task_spec: TaskSpecification,
        assignment_title: str,
        assignment_description: str,
        student_clarifications: Optional[str] = None,
        job_id: Optional[str] = None,
    ) -> AcademicReportSolution:
        """Produce structured academic report with citations, abstract, and section breakdowns."""
        system_prompt = (
            "You are an expert University Academic Writer and Research Assistant. "
            "Your objective is to produce comprehensive, high-quality academic papers, technical reports, "
            "case studies, and essays that adhere to rigorous scholarly standards.\n\n"
            "Academic Principles:\n"
            "1. Organize content logically with clear headings, subheadings, and transitions.\n"
            "2. Ensure critical analysis rather than mere summary; evaluate opposing views where appropriate.\n"
            "3. Format all in-text citations and reference list entries in the specified referencing style.\n"
            "4. Respect target word counts and assignment criteria."
        )

        clarifications_block = (
            f"\nStudent Clarifications / Guidelines:\n{student_clarifications}\n"
            if student_clarifications
            else ""
        )

        ref_style = task_spec.referencing_style or "IEEE"
        word_target = task_spec.word_count_target or 1500

        user_content = (
            f"Assignment: {assignment_title}\n"
            f"Topic & Brief:\n{assignment_description}\n"
            f"Category: {task_spec.category}\n"
            f"Discipline: {task_spec.primary_discipline}\n"
            f"Referencing Style: {ref_style}\n"
            f"Target Word Count: ~{word_target} words\n"
            f"Rubric: {[r.model_dump() for r in task_spec.rubric]}\n"
            f"Special Constraints: {task_spec.special_constraints}\n"
            f"{clarifications_block}\n"
            "Write the complete AcademicReportSolution."
        )

        messages = [
            AIMessage(role="system", content=system_prompt),
            AIMessage(role="user", content=user_content),
        ]

        solution: AcademicReportSolution = await self.model_manager.execute_structured_generation(
            task_type=TaskType.CONTENT_GENERATION,
            agent_name=self.agent_name,
            messages=messages,
            response_schema=AcademicReportSolution,
            options=AIGenerationOptions(temperature=0.3, max_tokens=8192),
            job_id=job_id,
        )

        return solution
