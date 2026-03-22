from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path

import fitz
from PIL import Image
from fastapi import UploadFile

from app.config import Settings
from app.models.internal import DocumentArtifact


class UnsupportedFileError(ValueError):
    pass


def _build_data_url(content_type: str, payload: bytes) -> str:
    encoded = base64.b64encode(payload).decode("utf-8")
    return f"data:{content_type};base64,{encoded}"


def _image_to_png_bytes(image: Image.Image) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _extract_pdf_payloads(pdf_bytes: bytes, max_images: int = 2) -> tuple[str, list[dict[str, str]], int]:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    texts: list[str] = []
    image_payloads: list[dict[str, str]] = []

    for page_index, page in enumerate(doc):
        page_text = page.get_text("text").strip()
        if page_text:
            texts.append(f"[Pagina {page_index + 1}]\n{page_text}")
        if page_index < max_images:
            pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
            image_payloads.append(
                {
                    "content_type": "image/png",
                    "data_url": _build_data_url("image/png", pix.tobytes("png")),
                }
            )

    return "\n\n".join(texts).strip(), image_payloads, len(doc)


def _extract_image_payloads(image_bytes: bytes) -> tuple[list[dict[str, str]], dict[str, int]]:
    image = Image.open(BytesIO(image_bytes)).convert("RGB")
    width, height = image.size
    if max(width, height) > 1800:
        image.thumbnail((1800, 1800))
    png_bytes = _image_to_png_bytes(image)
    return (
        [{"content_type": "image/png", "data_url": _build_data_url("image/png", png_bytes)}],
        {"width": width, "height": height},
    )


async def ingest_upload(upload: UploadFile, settings: Settings) -> DocumentArtifact:
    file_name = upload.filename or "document"
    extension = Path(file_name).suffix.lower()
    content_type = upload.content_type or "application/octet-stream"
    payload = await upload.read()

    if not payload:
        raise UnsupportedFileError("El archivo esta vacio.")
    if extension not in settings.allowed_extensions:
        raise UnsupportedFileError(
            "Formato no soportado. Use PDF, PNG, JPG, JPEG o WEBP."
        )
    if len(payload) > settings.max_file_size_bytes:
        raise UnsupportedFileError(
            f"El archivo excede el limite de {settings.max_file_size_mb} MB."
        )

    warnings: list[str] = []
    raw_text = ""
    image_payloads: list[dict[str, str]] = []
    raw_metadata: dict[str, int | str] = {}
    page_count = 1

    if extension == ".pdf":
        raw_text, image_payloads, page_count = _extract_pdf_payloads(payload)
        if not raw_text:
            warnings.append(
                "El PDF no contiene texto legible; el sistema dependera de vision para interpretarlo."
            )
    else:
        image_payloads, dimensions = _extract_image_payloads(payload)
        raw_metadata.update(dimensions)
        warnings.append(
            "Se detecto una imagen; el sistema usara vision para interpretar el contenido."
        )

    raw_metadata.update(
        {
            "file_name": file_name,
            "size_bytes": len(payload),
            "content_type": content_type,
        }
    )

    return DocumentArtifact(
        file_name=file_name,
        content_type=content_type,
        extension=extension,
        size_bytes=len(payload),
        raw_text=raw_text,
        image_payloads=image_payloads,
        page_count=page_count,
        ingestion_warnings=warnings,
        raw_metadata=raw_metadata,
    )
