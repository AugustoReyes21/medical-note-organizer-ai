from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any


FREQUENCY_MAP: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(c\/?8h|cada 8 horas|q8h)\b", re.IGNORECASE), "cada 8 horas"),
    (re.compile(r"\b(c\/?12h|cada 12 horas|q12h|bid)\b", re.IGNORECASE), "cada 12 horas"),
    (re.compile(r"\b(c\/?24h|cada 24 horas|una vez al dia|diario|qd)\b", re.IGNORECASE), "una vez al dia"),
    (re.compile(r"\b(c\/?6h|cada 6 horas|q6h)\b", re.IGNORECASE), "cada 6 horas"),
    (re.compile(r"\b(prn|si dolor|si fiebre|si es necesario)\b", re.IGNORECASE), "segun necesidad"),
]

ROUTE_MAP = {
    "vo": "oral",
    "oral": "oral",
    "iv": "intravenosa",
    "im": "intramuscular",
    "sc": "subcutanea",
    "sl": "sublingual",
    "topico": "topica",
    "topica": "topica",
}

FIELD_QUESTION_MAP = {
    "patient_name": "Cual es el nombre completo del paciente que aparece en la receta u orden?",
    "document_date": "Cual es la fecha exacta del documento?",
    "provider_name": "Quien firma o emite el documento medico?",
    "provider_license": "Se puede confirmar el numero de colegiado o registro del profesional?",
    "medication_name": "Cual es el nombre correcto del medicamento o indicacion principal?",
    "dose": "Cual es la dosis exacta indicada para el medicamento?",
    "frequency": "Cada cuanto tiempo debe tomarse o aplicarse el medicamento?",
    "duration": "Por cuantos dias o por cuanto tiempo debe seguirse la indicacion?",
    "route": "Cual es la via de administracion indicada?",
}


def _normalize_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned or None


def normalize_date_string(value: str | None) -> str | None:
    value = _normalize_text(value)
    if not value:
        return None

    formats = ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y")
    for date_format in formats:
        try:
            parsed = datetime.strptime(value, date_format)
            return parsed.date().isoformat()
        except ValueError:
            continue
    return value


def normalize_prescription_entries(entries: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    normalized_entries: list[dict[str, Any]] = []
    missing_fields: list[str] = []

    for entry in entries or []:
        name = _normalize_text(entry.get("name"))
        dose = _normalize_text(entry.get("dose"))
        frequency = _normalize_text(entry.get("frequency"))
        route = _normalize_text(entry.get("route"))
        duration = _normalize_text(entry.get("duration"))
        notes = _normalize_text(entry.get("notes"))

        if frequency:
            for pattern, replacement in FREQUENCY_MAP:
                if pattern.search(frequency):
                    frequency = replacement
                    break

        if route:
            route = ROUTE_MAP.get(route.lower(), route)

        if not name:
            missing_fields.append("medication_name")
        if not dose:
            missing_fields.append("dose")
        if not frequency:
            missing_fields.append("frequency")
        if not route:
            missing_fields.append("route")

        normalized_entries.append(
            {
                "name": name,
                "dose": dose,
                "frequency": frequency,
                "route": route,
                "duration": duration,
                "notes": notes,
            }
        )

    return {
        "normalized_entries": normalized_entries,
        "missing_fields": sorted(set(missing_fields)),
    }


def validate_prescription_consistency(
    patient_name: str | None = None,
    document_date: str | None = None,
    medications: list[dict[str, Any]] | None = None,
    provider_name: str | None = None,
    raw_text: str | None = None,
) -> dict[str, Any]:
    warnings: list[str] = []
    missing_fields: list[str] = []
    ambiguous_fragments: list[str] = []
    medications = medications or []

    if not patient_name:
        missing_fields.append("patient_name")
        warnings.append("No se detecto claramente el nombre del paciente.")
    if not document_date:
        missing_fields.append("document_date")
        warnings.append("No se detecto una fecha confiable en el documento.")
    if not provider_name:
        missing_fields.append("provider_name")
        warnings.append("No se detecto de forma clara quien emite el documento.")
    if not medications:
        missing_fields.append("medication_name")
        warnings.append("No se identificaron medicamentos o indicaciones estructuradas.")

    for medication in medications:
        name = medication.get("name")
        dose = medication.get("dose")
        frequency = medication.get("frequency")
        duration = medication.get("duration")
        route = medication.get("route")

        if not name:
            missing_fields.append("medication_name")
        if not dose:
            missing_fields.append("dose")
            warnings.append("Hay al menos un medicamento sin dosis clara.")
        if not frequency:
            missing_fields.append("frequency")
            warnings.append("Hay al menos un medicamento sin frecuencia clara.")
        if not route:
            missing_fields.append("route")
        if not duration:
            missing_fields.append("duration")

    if raw_text:
        if "??" in raw_text or re.search(r"\bilegible\b", raw_text, re.IGNORECASE):
            ambiguous_fragments.append("El documento contiene segmentos marcados como ilegibles.")
        if re.search(r"\bpendiente\b", raw_text, re.IGNORECASE):
            ambiguous_fragments.append("Se encontro texto que sugiere una indicacion pendiente.")

    needs_review = bool(missing_fields or ambiguous_fragments)
    return {
        "warnings": sorted(set(warnings)),
        "missing_fields": sorted(set(missing_fields)),
        "ambiguous_fragments": ambiguous_fragments,
        "needs_review": needs_review,
    }


def generate_clarifying_questions(
    missing_fields: list[str] | None = None,
    ambiguous_fragments: list[str] | None = None,
    document_classification: str | None = None,
) -> dict[str, Any]:
    questions: list[str] = []
    for field_name in missing_fields or []:
        question = FIELD_QUESTION_MAP.get(field_name)
        if question and question not in questions:
            questions.append(question)

    if ambiguous_fragments:
        questions.append(
            "Hay texto poco legible o ambiguo. Puede confirmar la indicacion exacta que aparece en el documento?"
        )

    if document_classification == "medical_order":
        questions.append(
            "La orden medica incluye una fecha o indicacion adicional de seguimiento que deba registrarse?"
        )

    while len(questions) < 2:
        fallback = [
            "Puede confirmar los datos principales que no se lean con claridad en el documento?",
            "Desea que marque el caso para revision manual antes de usar esta informacion?",
        ][len(questions)]
        if fallback not in questions:
            questions.append(fallback)

    return {"questions": questions[:4]}


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "name": "normalize_prescription_entries",
        "description": "Normaliza medicamentos, dosis, frecuencias y vias de administracion antes de producir el resumen final.",
        "parameters": {
            "type": "object",
            "properties": {
                "entries": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": ["string", "null"]},
                            "dose": {"type": ["string", "null"]},
                            "frequency": {"type": ["string", "null"]},
                            "route": {"type": ["string", "null"]},
                            "duration": {"type": ["string", "null"]},
                            "notes": {"type": ["string", "null"]},
                        },
                    },
                }
            },
            "required": ["entries"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "validate_prescription_consistency",
        "description": "Valida si faltan campos importantes, detecta ambiguedad y genera advertencias de consistencia.",
        "parameters": {
            "type": "object",
            "properties": {
                "patient_name": {"type": ["string", "null"]},
                "document_date": {"type": ["string", "null"]},
                "medications": {
                    "type": "array",
                    "items": {"type": "object"},
                },
                "provider_name": {"type": ["string", "null"]},
                "raw_text": {"type": ["string", "null"]},
            },
            "required": ["patient_name", "document_date", "medications", "provider_name", "raw_text"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "generate_clarifying_questions",
        "description": "Genera preguntas de aclaracion cuando faltan datos criticos o hay ambiguedad real.",
        "parameters": {
            "type": "object",
            "properties": {
                "missing_fields": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "ambiguous_fragments": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "document_classification": {"type": ["string", "null"]},
            },
            "required": ["missing_fields", "ambiguous_fragments", "document_classification"],
            "additionalProperties": False,
        },
    },
]


def execute_tool(tool_name: str, arguments: str) -> dict[str, Any]:
    parsed_args = json.loads(arguments or "{}")
    if tool_name == "normalize_prescription_entries":
        return normalize_prescription_entries(**parsed_args)
    if tool_name == "validate_prescription_consistency":
        return validate_prescription_consistency(**parsed_args)
    if tool_name == "generate_clarifying_questions":
        return generate_clarifying_questions(**parsed_args)
    raise ValueError(f"Herramienta no soportada: {tool_name}")
