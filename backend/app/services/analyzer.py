from __future__ import annotations

from fastapi import UploadFile

from app.config import Settings
from app.models.api import AnalysisResponse
from app.services.contract import build_error_response
from app.services.demo_agent import DemoMedicalNoteAgent
from app.services.file_ingestion import UnsupportedFileError, ingest_upload
from app.services.openai_agent import OpenAIMedicalNoteAgent


class DocumentAnalyzer:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def analyze_upload(self, upload: UploadFile) -> AnalysisResponse:
        try:
            artifact = await ingest_upload(upload, self.settings)
        except UnsupportedFileError as exc:
            return build_error_response(str(exc))
        except Exception as exc:
            return build_error_response(f"No se pudo leer el archivo: {exc}")

        if self.settings.demo_mode or not self.settings.openai_api_key:
            return DemoMedicalNoteAgent().analyze(artifact)
        return OpenAIMedicalNoteAgent(self.settings).analyze(artifact)
