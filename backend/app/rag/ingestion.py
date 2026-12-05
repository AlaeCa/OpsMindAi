import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class DocumentChunk:
    chunk_id: str
    document_id: str
    title: str
    source_type: str
    content: str
    content_hash: str
    version: str = "1.0"
    environment: str = "all"
    service: str = "all"
    verified: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


def parse_file_content(path: Path) -> tuple[str, dict[str, Any]]:
    """Extract text and metadata from Markdown, JSON, PDF, or plain text files."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        return text, {"source_type": "documentation"}

    raw = path.read_text(encoding="utf-8")
    if suffix == ".json":
        data = json.loads(raw)
        verified = bool(data.get("verified", False))
        text = (
            f"Title: {data.get('title', path.stem)}\n"
            f"Service: {data.get('service', 'all')}\n"
            f"Symptoms: {', '.join(data.get('symptoms', []))}\n"
            f"Root Cause: {data.get('root_cause', '')}\n"
            f"Resolution: {data.get('resolution', '')}"
        )
        return text, {
            "source_type": "historical_incident",
            "service": data.get("service", "all"),
            "environment": data.get("environment", "all"),
            "verified": verified,
        }

    source_type = "runbook" if "runbook" in str(path).lower() else "documentation"
    return raw, {"source_type": source_type, "verified": True}


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 100) -> list[str]:
    """Split text into overlapping character chunks preserving readability."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        chunks.append(cleaned[start:end])
        if end == len(cleaned):
            break
        start = max(0, end - overlap)
    return chunks


def build_chunks_from_text(
    document_id: str,
    title: str,
    content: str,
    source_type: str = "runbook",
    environment: str = "all",
    service: str = "all",
    version: str = "1.0",
    verified: bool = True,
) -> list[DocumentChunk]:
    """Create deduplicated DocumentChunk objects from raw text."""
    if source_type == "historical_incident" and not verified:
        return []

    seen_hashes: set[str] = set()
    chunks: list[DocumentChunk] = []
    for idx, piece in enumerate(chunk_text(content)):
        c_hash = hashlib.sha256(piece.encode("utf-8")).hexdigest()
        if c_hash in seen_hashes:
            continue
        seen_hashes.add(c_hash)
        chunks.append(
            DocumentChunk(
                chunk_id=f"{document_id}-chunk-{idx}",
                document_id=document_id,
                title=title,
                source_type=source_type,
                content=piece,
                content_hash=c_hash,
                version=version,
                environment=environment,
                service=service,
                verified=verified,
            )
        )
    return chunks
