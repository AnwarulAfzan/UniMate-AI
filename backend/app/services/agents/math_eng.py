from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from app.services.agents.base import BaseAgent
from app.services.agents.analyzer import TaskSpecification
from app.services.ai.base import AIGenerationOptions, AIMessage, TaskType


class CalculationStep(BaseModel):
    step_number: int = Field(..., description="Step sequence number (1, 2, 3...)")
    title: str = Field(..., description="Brief step description, e.g. 'Calculate Net Enthalpy Change'")
    formula: str = Field(..., description="Governing symbolic equation used, e.g. 'Δh = h1 - h2'")
    working: str = Field(..., description="Step-by-step substitution of numerical values")
    result_with_units: str = Field(..., description="Result of this intermediate step with proper SI units")


class MathEngineeringSolution(BaseModel):
    discipline: str = Field(..., description="Discipline, e.g. Mechanical, Electrical, Civil, Calculus, Linear Algebra")
    problem_statement_summary: str = Field(..., description="Concise mathematical restatement of the problem")
    given_parameters: Dict[str, str] = Field(
        ...,
        description="Variables and constants provided, e.g. {'mass_flow_rate (m_dot)': '12.5 kg/s', 'inlet_pressure (P1)': '3 MPa'}",
    )
    assumptions: List[str] = Field(
        default_factory=list,
        description="Explicit physical or mathematical assumptions (e.g. steady flow, ideal gas behavior, frictionless)",
    )
    governing_equations: List[str] = Field(
        ...,
        description="Core laws and theorems applied (e.g. First Law of Thermodynamics, Navier-Stokes, Euler-Bernoulli)",
    )
    calculation_steps: List[CalculationStep] = Field(
        ...,
        description="Sequential derivation and computational steps",
    )
    final_answers: Dict[str, str] = Field(
        ...,
        description="Primary final calculated outputs with units, e.g. {'Turbine Thermal Efficiency': '41.8%', 'Power Output': '18.4 MW'}",
    )
    verifications_and_sanity_checks: List[str] = Field(
        default_factory=list,
        description="Validation checks (dimensional analysis, Carnot ceiling comparison, order of magnitude checks)",
    )
    report_sections: List[Dict[str, str]] = Field(
        ...,
        description="Formatted sections for document generation: [{'heading': '1. System Description', 'content': '...'}]",
    )


class MathEngineeringAgent(BaseAgent):
    """Agent 5: Solves mathematical, physical, and engineering problems with full derivations and unit consistency."""

    @property
    def agent_name(self) -> str:
        return "MathEngineeringAgent"

    async def solve(
        self,
        task_spec: TaskSpecification,
        assignment_title: str,
        assignment_description: str,
        student_clarifications: Optional[str] = None,
        job_id: Optional[str] = None,
    ) -> MathEngineeringSolution:
        """Produce structured analytical solution with derivations, dimensional checks, and numerical results."""
        system_prompt = (
            "You are an expert University Mathematics and Engineering Assistant. "
            "Your objective is to solve engineering calculations and mathematical assignments with utmost "
            "rigor, explicit step-by-step mathematical working, and verified SI units.\n\n"
            "Academic Principles:\n"
            "1. State all known given parameters and explicit physical/mathematical assumptions upfront.\n"
            "2. Define governing equations in standard symbolic notation prior to numeric substitution.\n"
            "3. Maintain rigorous dimensional consistency and state units at every calculation step.\n"
            "4. Provide sanity checks, boundary analysis, or limiting-case evaluations to verify physical reality."
        )

        clarifications_block = (
            f"\nStudent Clarifications / Parameters:\n{student_clarifications}\n"
            if student_clarifications
            else ""
        )

        user_content = (
            f"Assignment: {assignment_title}\n"
            f"Requirements & Brief:\n{assignment_description}\n"
            f"Target Deliverables: {task_spec.required_deliverables}\n"
            f"Discipline: {task_spec.primary_discipline}\n"
            f"Special Constraints: {task_spec.special_constraints}\n"
            f"{clarifications_block}\n"
            "Solve the problem completely, producing the full MathEngineeringSolution with step-by-step calculations and report sections."
        )

        messages = [
            AIMessage(role="system", content=system_prompt),
            AIMessage(role="user", content=user_content),
        ]

        solution: MathEngineeringSolution = await self.model_manager.execute_structured_generation(
            task_type=TaskType.MATH_ENGINEERING,
            agent_name=self.agent_name,
            messages=messages,
            response_schema=MathEngineeringSolution,
            options=AIGenerationOptions(temperature=0.1, max_tokens=8192),
            job_id=job_id,
        )

        return solution
