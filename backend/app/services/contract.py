from __future__ import annotations

from typing import Any

from app.models.api import AnalysisResponse, DocumentTypeEnum, StatusEnum, ToolTraceItem
from app.models.internal import ToolExecutionRecord

VALID_RECIPE_CLASSIFICATIONS = {"prescription", "medical_order"}


def _fallback_questions() -> list[str]:
    return [
        "Puede confirmar los datos que no se distinguen con claridad en el documento?",
        "Desea que el caso pase a revision manual antes de usar esta informacion?",
    ]


def _normalize_document_classification(value: Any) -> str | None:
    if not isinstance(value, str):
        return None

    normalized = value.strip().lower().replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u")
    aliases = {
        "prescription": "prescription",
        "receta": "prescription",
        "receta medica": "prescription",
        "medical_order": "medical_order",
        "orden medica": "medical_order",
        "medical certificate": "medical_certificate",
        "medical_certificate": "medical_certificate",
        "constancia medica": "medical_certificate",
        "medical_note": "medical_note",
        "nota medica": "medical_note",
        "other": "other",
        "otro": "other",
        "unknown": "unknown",
        "desconocido": "unknown",
    }
    return aliases.get(normalized, normalized)


def build_error_response(
    message: str,
    warnings: list[str] | None = None,
    trace: list[ToolExecutionRecord] | None = None,
) -> AnalysisResponse:
    return AnalysisResponse(
        status=StatusEnum.error,
        document_type=DocumentTypeEnum.unknown,
        summary=message,
        extracted_data={},
        warnings=[message, *(warnings or [])],
        needs_clarification=False,
        clarifying_questions=[],
        tool_trace=[
            ToolTraceItem(tool=item.tool, reason=item.reason, success=item.success)
            for item in (trace or [])
        ],
    )


def ensure_response_contract(
    payload: AnalysisResponse | dict[str, Any],
    ingestion_warnings: list[str],
    trace: list[ToolExecutionRecord],
) -> AnalysisResponse:
    raw = payload.model_dump() if isinstance(payload, AnalysisResponse) else dict(payload)
    raw["warnings"] = list(dict.fromkeys([*raw.get("warnings", []), *ingestion_warnings]))

    if raw.get("needs_clarification"):
        raw["status"] = StatusEnum.needs_review.value
        questions = raw.get("clarifying_questions") or []
        if len(questions) < 2:
            raw["clarifying_questions"] = list(dict.fromkeys([*questions, *_fallback_questions()]))[:4]
    else:
        raw["clarifying_questions"] = []
        if raw.get("status") == StatusEnum.needs_review.value and not raw["warnings"]:
            raw["warnings"] = ["El caso fue marcado para revision sin detalles suficientes."]

    tool_trace = [
        {
            "tool": item.tool,
            "reason": item.reason,
            "success": item.success,
        }
        for item in trace
    ]
    raw["tool_trace"] = tool_trace if trace else raw.get("tool_trace", [])

    if raw.get("status") == StatusEnum.error.value:
        raw["needs_clarification"] = False
        raw["clarifying_questions"] = []

    extracted_data = raw.get("extracted_data", {}) or {}
    document_classification = _normalize_document_classification(extracted_data.get("document_classification"))
    if isinstance(extracted_data, dict):
        extracted_data["document_classification"] = document_classification
        raw["extracted_data"] = extracted_data
    if raw.get("status") != StatusEnum.error.value and document_classification not in VALID_RECIPE_CLASSIFICATIONS:
        detected_type = document_classification or "documento no identificado"
        raw["status"] = StatusEnum.needs_review.value
        raw["needs_clarification"] = False
        raw["clarifying_questions"] = []
        raw["summary"] = (
            f"El documento cargado no es una receta u orden medica valida para este sistema. "
            f"Se detecto: {detected_type}. No se pudo validar."
        )
        raw["warnings"] = list(
            dict.fromkeys(
                [
                    *raw["warnings"],
                    "El documento cargado no es una receta u orden medica valida.",
                    "No se pudo validar la informacion porque el archivo no corresponde al tipo esperado.",
                ]
            )
        )
        if isinstance(extracted_data, dict):
            follow_up = extracted_data.get("follow_up_actions") or []
            if "Sube una receta u orden medica para poder validar el contenido." not in follow_up:
                extracted_data["follow_up_actions"] = [
                    *follow_up,
                    "Sube una receta u orden medica para poder validar el contenido.",
                ]
            raw["extracted_data"] = extracted_data

    if raw.get("document_type") == DocumentTypeEnum.unknown.value and raw.get("status") == StatusEnum.success.value:
        raw["status"] = StatusEnum.needs_review.value
        raw["warnings"] = list(
            dict.fromkeys(
                [
                    *raw["warnings"],
                    "El documento no pudo clasificarse con suficiente confianza como medico.",
                ]
            )
        )

    return AnalysisResponse.model_validate(raw)
