from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StatusEnum(str, Enum):
    success = "success"
    needs_review = "needs_review"
    error = "error"


class DocumentTypeEnum(str, Enum):
    lab_result = "lab_result"
    academic_document = "academic_document"
    medical_document = "medical_document"
    support_document = "support_document"
    other = "other"
    unknown = "unknown"


class ToolTraceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str
    reason: str
    success: bool


class MedicationItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    dose: str | None = None
    frequency: str | None = None
    route: str | None = None
    duration: str | None = None
    notes: str | None = None


class ExtractedMedicalData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_classification: str | None = None
    patient_name: str | None = None
    document_date: str | None = None
    provider_name: str | None = None
    provider_license: str | None = None
    medications: list[MedicationItem] = Field(default_factory=list)
    indications: str | None = None
    follow_up_actions: list[str] = Field(default_factory=list)
    evidence_excerpt: list[str] = Field(default_factory=list)


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: StatusEnum
    document_type: DocumentTypeEnum
    summary: str = Field(min_length=1)
    extracted_data: ExtractedMedicalData
    warnings: list[str]
    needs_clarification: bool
    clarifying_questions: list[str]
    tool_trace: list[ToolTraceItem]

    @model_validator(mode="after")
    def ensure_clarification_contract(self) -> "AnalysisResponse":
        if self.needs_clarification and len(self.clarifying_questions) < 2:
            raise ValueError(
                "clarifying_questions must contain at least 2 items when needs_clarification is true"
            )
        if not self.needs_clarification and self.clarifying_questions:
            raise ValueError(
                "clarifying_questions must be empty when needs_clarification is false"
            )
        if self.status == StatusEnum.success and self.needs_clarification:
            raise ValueError("success responses cannot require clarification")
        return self
