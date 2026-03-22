from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile

from app.config import Settings, get_settings
from app.models.api import AnalysisResponse
from app.services.analyzer import DocumentAnalyzer

router = APIRouter(prefix="/api", tags=["analysis"])


@router.get("/health")
def health(settings: Settings = Depends(get_settings)) -> dict[str, str | bool]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "openai_configured": bool(settings.openai_api_key) and not settings.demo_mode,
    }


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_document(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> AnalysisResponse:
    analyzer = DocumentAnalyzer(settings)
    return await analyzer.analyze_upload(file)
