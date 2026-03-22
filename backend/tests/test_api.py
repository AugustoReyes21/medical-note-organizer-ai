from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples"


client = TestClient(app)


def test_clear_document_returns_success() -> None:
    with (SAMPLES / "01-receta-clara.pdf").open("rb") as sample:
        response = client.post(
            "/api/analyze",
            files={"file": ("01-receta-clara.pdf", sample, "application/pdf")},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["document_type"] == "medical_document"
    assert payload["needs_clarification"] is False
    assert payload["clarifying_questions"] == []


def test_ambiguous_document_returns_needs_review() -> None:
    with (SAMPLES / "02-receta-ambigua.pdf").open("rb") as sample:
        response = client.post(
            "/api/analyze",
            files={"file": ("02-receta-ambigua.pdf", sample, "application/pdf")},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "needs_review"
    assert payload["needs_clarification"] is True
    assert len(payload["clarifying_questions"]) >= 2


def test_invalid_file_returns_error() -> None:
    with (SAMPLES / "03-archivo-invalido.txt").open("rb") as sample:
        response = client.post(
            "/api/analyze",
            files={"file": ("03-archivo-invalido.txt", sample, "text/plain")},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "error"
    assert payload["document_type"] == "unknown"


def test_non_medical_document_returns_not_validated_message() -> None:
    with (SAMPLES / "04-documento-no-medico.pdf").open("rb") as sample:
        response = client.post(
            "/api/analyze",
            files={"file": ("04-documento-no-medico.pdf", sample, "application/pdf")},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "needs_review"
    assert "no es una receta u orden medica valida" in payload["summary"].lower()
    assert payload["needs_clarification"] is False
