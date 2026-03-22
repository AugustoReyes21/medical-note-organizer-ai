from __future__ import annotations

import json
from typing import Any

from openai import OpenAI

from app.config import Settings
from app.models.api import AnalysisResponse
from app.models.internal import DocumentArtifact, ToolExecutionRecord
from app.services.contract import build_error_response, ensure_response_contract
from app.services.tools import TOOL_DEFINITIONS, execute_tool


class OpenAIMedicalNoteAgent:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(api_key=settings.openai_api_key)

    def analyze(self, artifact: DocumentArtifact) -> AnalysisResponse:
        trace = [
            ToolExecutionRecord(
                tool="extract_document_payload",
                reason="Preparar texto, metadatos e imagenes del archivo para el flujo agentic.",
                success=True,
            )
        ]

        try:
            draft, trace = self._run_reasoning_stage(artifact, trace)
            final_response = self._run_structured_stage(artifact, draft)
            return ensure_response_contract(final_response, artifact.ingestion_warnings, trace)
        except Exception as exc:  # pragma: no cover - safety fallback for live API runs
            trace.append(
                ToolExecutionRecord(
                    tool="openai_agent",
                    reason="Fallo controlado durante el analisis con OpenAI.",
                    success=False,
                )
            )
            return build_error_response(
                f"No fue posible completar el analisis con IA: {exc}",
                warnings=artifact.ingestion_warnings,
                trace=trace,
            )

    def _run_reasoning_stage(
        self,
        artifact: DocumentArtifact,
        trace: list[ToolExecutionRecord],
    ) -> tuple[str, list[ToolExecutionRecord]]:
        base_input: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            "Eres un agente de organizacion de documentos medicos no clinicos. "
                            "Analiza documentos cargados en espanol con foco en recetas y ordenes medicas. "
                            "No inventes datos: si un dato no aparece o es ambiguo, dilo. "
                            "Debes llamar SIEMPRE a normalize_prescription_entries y "
                            "validate_prescription_consistency antes de redactar un borrador. "
                            "Si faltan datos importantes o hay ambiguedad real, llama tambien a "
                            "generate_clarifying_questions. "
                            "Luego entrega un borrador breve en JSON con: "
                            "document_classification, patient_name, document_date, provider_name, "
                            "provider_license, medications, indications, follow_up_actions, "
                            "warnings, missing_fields y clarifying_questions. "
                            "Si el archivo no es una receta u orden medica, clasificalo como other o el tipo detectado y explicita que no puede validarse como receta."
                        ),
                    }
                ],
            },
            {
                "role": "user",
                "content": self._build_document_input(artifact),
            },
        ]
        response = self.client.responses.create(
            model=self.settings.openai_model,
            input=base_input,
            tools=TOOL_DEFINITIONS,
        )

        for _ in range(5):
            function_calls = [
                item
                for item in response.output
                if getattr(item, "type", None) == "function_call"
            ]

            if not function_calls:
                return response.output_text.strip(), trace

            tool_outputs: list[dict[str, str]] = []
            for function_call in function_calls:
                try:
                    tool_output = execute_tool(function_call.name, function_call.arguments)
                    trace.append(
                        ToolExecutionRecord(
                            tool=function_call.name,
                            reason=f"El agente solicito {function_call.name} para enriquecer o validar el analisis.",
                            success=True,
                        )
                    )
                except Exception as exc:  # pragma: no cover - defensive live path
                    tool_output = {"error": str(exc)}
                    trace.append(
                        ToolExecutionRecord(
                            tool=function_call.name,
                            reason=f"La ejecucion de {function_call.name} fallo durante el flujo.",
                            success=False,
                        )
                    )

                tool_outputs.append(
                    {
                        "type": "function_call_output",
                        "call_id": function_call.call_id,
                        "output": json.dumps(tool_output, ensure_ascii=False),
                    }
                )

            response = self.client.responses.create(
                model=self.settings.openai_model,
                previous_response_id=response.id,
                input=tool_outputs,
                tools=TOOL_DEFINITIONS,
            )

        trace.append(
            ToolExecutionRecord(
                tool="reasoning_stage_guard",
                reason="Se alcanzo el maximo de iteraciones de tool calling.",
                success=False,
            )
        )
        return (
            '{"document_classification":"medical_note","warnings":["Se agotaron las iteraciones del agente."],"missing_fields":["medication_name"],"clarifying_questions":["Puede confirmar los medicamentos del documento?","Puede confirmar la dosis y frecuencia indicadas?"]}',
            trace,
        )

    def _run_structured_stage(self, artifact: DocumentArtifact, draft: str) -> AnalysisResponse:
        response = self.client.responses.parse(
            model=self.settings.openai_model,
            input=[
                {
                    "role": "system",
                    "content": (
                        "Consolida el analisis final de un Medical Note Organizer. "
                        "Debes responder en espanol y seguir estrictamente el contrato solicitado. "
                        "Usa status=success cuando la receta u orden sea clara; "
                        "status=needs_review cuando falten datos importantes, haya ambiguedad o el documento no sea una receta u orden medica; "
                        "status=error solo para fallos controlados. "
                        "document_type debe ser medical_document para recetas u ordenes medicas. "
                        "Si el documento cargado no corresponde a una receta u orden medica, indica claramente en el resumen que no se pudo validar. "
                        "En extracted_data incluye solo hechos respaldados por evidencia del documento. "
                        "Deja tool_trace como lista vacia porque ese campo lo completa el backend con la trazabilidad real."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        "METADATOS:\n"
                        f"{json.dumps(artifact.raw_metadata, ensure_ascii=False, indent=2)}\n\n"
                        "TEXTO EXTRAIDO:\n"
                        f"{artifact.raw_text or '[Sin texto extraible, usar hallazgos visuales.]'}\n\n"
                        "BORRADOR DEL AGENTE:\n"
                        f"{draft}\n\n"
                        "ADVERTENCIAS DE INGESTA:\n"
                        f"{json.dumps(artifact.ingestion_warnings, ensure_ascii=False)}"
                    ),
                },
            ],
            text_format=AnalysisResponse,
        )
        return response.output_parsed

    def _build_document_input(self, artifact: DocumentArtifact) -> list[dict[str, str]]:
        content: list[dict[str, str]] = [
            {
                "type": "input_text",
                "text": (
                    "Analiza este documento medico no clinico.\n"
                    f"Archivo: {artifact.file_name}\n"
                    f"Paginas: {artifact.page_count}\n"
                    f"Metadatos: {json.dumps(artifact.raw_metadata, ensure_ascii=False)}\n"
                    f"Advertencias de ingesta: {json.dumps(artifact.ingestion_warnings, ensure_ascii=False)}\n"
                    "Si el texto extraido es suficiente, usalo como fuente principal. "
                    "Si no, apoya el analisis en las imagenes."
                ),
            },
            {
                "type": "input_text",
                "text": (
                    "TEXTO EXTRAIDO DEL DOCUMENTO:\n"
                    f"{artifact.raw_text or '[Sin texto extraido]'}"
                ),
            },
        ]

        for payload in artifact.image_payloads[:2]:
            content.append(
                {
                    "type": "input_image",
                    "image_url": payload["data_url"],
                }
            )
        return content
