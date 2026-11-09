from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from app.services.agents.base import BaseAgent
from app.services.agents.analyzer import TaskSpecification
from app.services.ai.base import AIGenerationOptions, AIMessage, TaskType


class CodeDeliverable(BaseModel):
    filename: str = Field(..., description="e.g. solution.py, bst.cpp, allocator.c")
    content: str = Field(..., description="Full source code implementation")
    description: Optional[str] = Field(None, description="Role of this source file")


class ProgrammingSolution(BaseModel):
    primary_language: str = Field(..., description="Programming language, e.g. Python, C++, Java, Rust")
    code_files: List[Dict[str, str]] = Field(
        ...,
        description="List of code files: [{'filename': 'main.py', 'content': '...'}]",
    )
    test_files: List[Dict[str, str]] = Field(
        default_factory=list,
        description="List of unit test files: [{'filename': 'test_main.py', 'content': '...'}]",
    )
    explanation: str = Field(
        ...,
        description="Detailed pedagogical explanation of algorithmic choices, data structures, and implementation architecture",
    )
    time_complexity: Optional[str] = Field(None, description="Big-O time complexity analysis with justification")
    space_complexity: Optional[str] = Field(None, description="Big-O auxiliary space complexity analysis")
    edge_cases_considered: List[str] = Field(
        default_factory=list,
        description="Edge cases, boundaries, and validation rules handled",
    )


class ProgrammingAgent(BaseAgent):
    """Agent 4: Solves programming and algorithmic assignments, generating tested code and explanations."""

    @property
    def agent_name(self) -> str:
        return "ProgrammingAgent"

    async def solve(
        self,
        task_spec: TaskSpecification,
        assignment_title: str,
        assignment_description: str,
        student_clarifications: Optional[str] = None,
        job_id: Optional[str] = None,
    ) -> ProgrammingSolution:
        """Produce full modular code solution, unit tests, and conceptual explanations."""
        system_prompt = (
            "You are an expert University Computer Science and Software Engineering Assistant.\n"
            "Your task is to write clean, idiomatic, fully functional source code that rigorously "
            "satisfies academic assignment specifications.\n\n"
            "Academic Principles:\n"
            "1. Write clear, production-grade, working code with proper classes, methods, docstrings, and comments.\n"
            "2. Provide comprehensive automated unit tests covering typical cases and boundary conditions.\n"
            "3. Keep code modular, elegant, and self-contained so all deliverables fit cleanly within the token budget.\n"
            "4. Specify exact Big-O time and space complexity with concise explanations."
        )

        clarifications_block = (
            f"\nStudent Clarifications / Constraints:\n{student_clarifications}\n"
            if student_clarifications
            else ""
        )

        user_content = (
            f"Assignment: {assignment_title}\n"
            f"Requirements & Brief:\n{assignment_description}\n"
            f"Target Deliverables: {task_spec.required_deliverables}\n"
            f"Required Languages: {task_spec.required_languages}\n"
            f"Constraints: {task_spec.special_constraints}\n"
            f"{clarifications_block}\n"
            "Generate the complete ProgrammingSolution with source files, unit tests, explanation, and complexity analysis."
        )

        messages = [
            AIMessage(role="system", content=system_prompt),
            AIMessage(role="user", content=user_content),
        ]

        solution: ProgrammingSolution = await self.model_manager.execute_structured_generation(
            task_type=TaskType.PROGRAMMING,
            agent_name=self.agent_name,
            messages=messages,
            response_schema=ProgrammingSolution,
            options=AIGenerationOptions(temperature=0.2, max_tokens=8192),
            job_id=job_id,
        )

        return solution
