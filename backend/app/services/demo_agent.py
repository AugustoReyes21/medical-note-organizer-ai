from __future__ import annotations

import re
from typing import Any

from app.models.api import AnalysisResponse, DocumentTypeEnum, StatusEnum, ToolTraceItem
from app.models.internal import DocumentArtifact, ToolExecutionRecord
from app.services.contract import build_error_response, ensure_response_contract
from app.services.tools import (
    generate_clarifying_questions,
    normalize_date_string,
    normalize_prescription_entries,
    validate_prescription_consistency,
)


PATIENT_PATTERNS = [
    re.compile(r"paciente[:\s]+([A-ZÁÉÍÓÚÑ][^\n]+)", re.IGNORECASE),
    re.compile(r"nombre[:\s]+([A-ZÁÉÍÓÚÑ][^\n]+)", re.IGNORECASE),
]
DATE_PATTERNS = [
    re.compile(r"fecha[:\s]+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", re.IGNORECASE),
    re.compile(r"(\d{4}-\d{2}-\d{2})"),
]
PROVIDER_PATTERNS = [
    re.compile(r"(Dr\.?\s+[A-ZÁÉÍÓÚÑ][^\n]+)"),
    re.compile(r"(Dra\.?\s+[A-ZÁÉÍÓÚÑ][^\n]+)"),
]


class DemoMedicalNoteAgent:
    def analyze(self, artifact: DocumentArtifact) -> AnalysisResponse:
        trace = [
            ToolExecutionRecord(
                tool="extract_document_payload",
                reason="Preparar texto y metadatos del archivo para el analisis local.",
                success=True,
            )
        ]

        if not artifact.raw_text:
            return build_error_response(
                "No hay texto suficiente para ejecutar el modo demo. Configure OPENAI_API_KEY para analizar imagenes o PDFs escaneados.",
                warnings=artifact.ingestion_warnings,
                trace=trace,
            )

        patient_name = self._find_first(PATIENT_PATTERNS, artifact.raw_text)
        document_date = normalize_date_string(self._find_first(DATE_PATTERNS, artifact.raw_text))
        provider_name = self._find_first(PROVIDER_PATTERNS, artifact.raw_text)
        provider_license = self._find_license(artifact.raw_text)
        document_classification = self._classify_document(artifact.raw_text)
        medications = self._extract_medications(artifact.raw_text)

        normalized = normalize_prescription_entries(medications)
        trace.append(
            ToolExecutionRecord(
                tool="normalize_prescription_entries",
                reason="Normalizar medicamentos y horarios en el flujo demo.",
                success=True,
            )
        )

        validation = validate_prescription_consistency(
            patient_name=patient_name,
            document_date=document_date,
            medications=normalized["normalized_entries"],
            provider_name=provider_name,
            raw_text=artifact.raw_text,
        )
        trace.append(
            ToolExecutionRecord(
                tool="validate_prescription_consistency",
                reason="Verificar campos faltantes y advertencias en el flujo demo.",
                success=True,
            )
        )

        questions: list[str] = []
        if validation["needs_review"]:
            questions = generate_clarifying_questions(
                missing_fields=validation["missing_fields"],
                ambiguous_fragments=validation["ambiguous_fragments"],
                document_classification=document_classification,
            )["questions"]
            trace.append(
                ToolExecutionRecord(
                    tool="generate_clarifying_questions",
                    reason="Preparar preguntas cuando faltan datos o hay ambiguedad.",
                    success=True,
                )
            )

        extracted_data: dict[str, Any] = {
            "document_classification": document_classification,
            "patient_name": patient_name,
            "document_date": document_date,
            "provider_name": provider_name,
            "provider_license": provider_license,
            "medications": normalized["normalized_entries"],
            "indications": self._extract_indications(artifact.raw_text),
            "follow_up_actions": self._suggest_actions(validation["missing_fields"]),
            "evidence_excerpt": self._build_evidence_excerpt(artifact.raw_text),
        }

        status = StatusEnum.success
        warnings = validation["warnings"]
        if validation["needs_review"]:
            status = StatusEnum.needs_review
            warnings = list(dict.fromkeys([*warnings, "El documento necesita confirmacion humana antes de usarse."]))

        summary = self._build_summary(patient_name, normalized["normalized_entries"], document_classification, status)
        response = AnalysisResponse(
            status=status,
            document_type=DocumentTypeEnum.medical_document if document_classification != "other" else DocumentTypeEnum.other,
            summary=summary,
            extracted_data=extracted_data,
            warnings=warnings,
            needs_clarification=bool(questions),
            clarifying_questions=questions if questions else [],
            tool_trace=[
                ToolTraceItem(tool=item.tool, reason=item.reason, success=item.success) for item in trace
            ],
        )
        return ensure_response_contract(response, artifact.ingestion_warnings, [])

    def _find_first(self, patterns: list[re.Pattern[str]], text: str) -> str | None:
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                return match.group(1).strip(" .")
        return None

    def _find_license(self, text: str) -> str | None:
        match = re.search(r"(col(?:\.|egiado)?\s*[:#]?\s*[A-Z0-9-]+)", text, re.IGNORECASE)
        return match.group(1).strip() if match else None

    def _classify_document(self, text: str) -> str:
        lowered = text.lower()
        if "receta" in lowered or "rx" in lowered:
            return "prescription"
        if "orden medica" in lowered:
            return "medical_order"
        if "constancia" in lowered:
            return "medical_certificate"
        if "indicaciones" in lowered or "tratamiento" in lowered:
            return "medical_note"
        return "other"

    def _extract_medications(self, text: str) -> list[dict[str, Any]]:
        medications: list[dict[str, Any]] = []
        candidate_lines = [
            line.strip(" -\t")
            for line in text.splitlines()
            if re.search(r"\b(mg|ml|tableta|capsula|jarabe|gotas|cada|c/|vo|iv|im)\b", line, re.IGNORECASE)
        ]

        for line in candidate_lines:
            name_match = re.match(r"([A-Za-zÁÉÍÓÚÑáéíóúñ0-9 ]+?)(?=\s+\d|\s+-|,|$)", line)
            dose_match = re.search(r"(\d+\s?(?:mg|ml|g|mcg))", line, re.IGNORECASE)
            frequency_match = re.search(
                r"(cada\s+\d+\s+horas|c\/\d+h|una vez al dia|bid|tid|prn|segun necesidad)",
                line,
                re.IGNORECASE,
            )
            duration_match = re.search(r"(x\s*\d+\s*dias|\d+\s*dias)", line, re.IGNORECASE)
            route_match = re.search(r"\b(vo|oral|iv|im|sc|sl|topica?)\b", line, re.IGNORECASE)

            medications.append(
                {
                    "name": name_match.group(1).strip() if name_match else None,
                    "dose": dose_match.group(1) if dose_match else None,
                    "frequency": frequency_match.group(1) if frequency_match else None,
                    "route": route_match.group(1) if route_match else None,
                    "duration": duration_match.group(1) if duration_match else None,
                    "notes": line,
                }
            )

        return medications

    def _extract_indications(self, text: str) -> str | None:
        match = re.search(r"indicaciones?[:\s]+([^\n]+)", text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return None

    def _suggest_actions(self, missing_fields: list[str]) -> list[str]:
        if not missing_fields:
            return ["Registrar la receta en el expediente y seguir la indicacion medica."]
        return [
            "Solicitar confirmacion de los campos faltantes antes de usar la informacion.",
            "Enviar el documento a revision manual si se utilizara para seguimiento clinico o administrativo.",
        ]

    def _build_evidence_excerpt(self, text: str) -> list[str]:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return lines[:4]

    def _build_summary(
        self,
        patient_name: str | None,
        medications: list[dict[str, Any]],
        document_classification: str,
        status: StatusEnum,
    ) -> str:
        medication_count = len([item for item in medications if item.get("name")])
        if status == StatusEnum.needs_review:
            return (
                f"Se detecto un {document_classification} con informacion parcial para "
                f"{patient_name or 'paciente no identificado'} y {medication_count} medicamento(s) reconocidos."
            )
        return (
            f"Se organizo un {document_classification} para {patient_name or 'el paciente'} "
            f"con {medication_count} medicamento(s) estructurados."
        )
