from typing import Literal
from pydantic import BaseModel, Field, model_validator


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


class RadiomicsSummary(BaseModel):
    structure: str = Field(description="Nama struktur standar TG-263")
    voxel_count: int
    volume_cm3: float
    mean_hu: float = Field(description="Rata-rata intensitas HU (first_order.mean)")
    entropy: float = Field(description="Entropi intensitas (first_order.entropy)")
    glcm_contrast: float = Field(description="Kontras tekstur 3D (glcm.contrast)")
    glrlm_short_runs_emphasis: float = Field(
        description="Penekanan run pendek 3D (glrlm.short_runs_emphasis)"
    )
    tissue_sanity_note: str = Field(
        description="Evaluasi singkat kewajaran densitas HU dan heterogenitas jaringan"
    )


class QAAuditReport(BaseModel):
    patient_id_hash: str = Field(description="Hash anonim pasien (PHI-safe)")
    protocol_name: str
    plan_check: PlanCheckResult
    tg263_compliance: bool = Field(description="True jika semua nama struktur sesuai TG-263")
    non_standard_structures: list[str] = Field(default_factory=list)
    constraint_results: list[ConstraintResult]
    radiomics_results: list[RadiomicsSummary] = Field(default_factory=list)
    overall_status: Literal["PASS", "WARNING", "FAIL"]
    clinical_summary: str = Field(description="Ringkasan teknis singkat untuk fisikawan medis")

    @model_validator(mode="after")
    def enforce_deterministic_verdict(self) -> "QAAuditReport":
        self.plan_check.fractions_match = (
            self.plan_check.fractions_planned == self.plan_check.fractions_expected
        )
        if self.non_standard_structures:
            self.tg263_compliance = False

        statuses = {c.status for c in self.constraint_results}
        if "FAIL" in statuses or not self.plan_check.fractions_match:
            self.overall_status = "FAIL"
        elif "MISSING_STRUCTURE" in statuses or not self.tg263_compliance:
            self.overall_status = "WARNING"
        else:
            self.overall_status = "PASS"
        return self
