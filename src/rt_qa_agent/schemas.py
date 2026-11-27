from typing import Literal
from pydantic import BaseModel, Field


class PlanCheckResult(BaseModel):
    fractions_planned: int
    fractions_expected: int
    fractions_match: bool
    radiation_type: str
    beam_technique: str


class ConstraintResult(BaseModel):
    structure: str = Field(description="Nama struktur standar TG-263")
    metric: str = Field(description="Metrik DVH, misal D95, D2, V20Gy")
    measured_value: float = Field(description="Nilai terukur dari rt-imaging-mcp")
    threshold: str = Field(description="Batas protokol klinis, misal '< 30.0 Gy'")
    status: Literal["PASS", "FAIL", "MISSING_STRUCTURE"]


class QAAuditReport(BaseModel):
    patient_id_hash: str = Field(description="Hash anonim pasien (PHI-safe)")
    protocol_name: str
    plan_check: PlanCheckResult
    tg263_compliance: bool = Field(description="True jika semua nama struktur sesuai TG-263")
    non_standard_structures: list[str] = Field(default_factory=list)
    constraint_results: list[ConstraintResult]
    overall_status: Literal["PASS", "WARNING", "FAIL"]
    clinical_summary: str = Field(description="Ringkasan teknis singkat untuk fisikawan medis")
