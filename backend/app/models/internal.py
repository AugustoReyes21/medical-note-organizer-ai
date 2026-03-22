from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class DocumentArtifact:
    file_name: str
    content_type: str
    extension: str
    size_bytes: int
    raw_text: str
    image_payloads: list[dict[str, str]] = field(default_factory=list)
    page_count: int = 0
    ingestion_warnings: list[str] = field(default_factory=list)
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ToolExecutionRecord:
    tool: str
    reason: str
    success: bool


@dataclass(slots=True)
class ToolExecutionBundle:
    records: list[ToolExecutionRecord] = field(default_factory=list)
    outputs: list[dict[str, Any]] = field(default_factory=list)

