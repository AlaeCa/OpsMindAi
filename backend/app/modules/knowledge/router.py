import hashlib
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.models import KnowledgeDocument, User
from app.core.security import get_current_user, require_roles
from app.rag.ingestion import build_chunks_from_text
from app.rag.pipeline import HybridRAGPipeline

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])

_RAG_INSTANCE: HybridRAGPipeline | None = None


def get_rag() -> HybridRAGPipeline:
    global _RAG_INSTANCE
    if _RAG_INSTANCE is None:
        _RAG_INSTANCE = HybridRAGPipeline()
        kb_dir = Path(__file__).resolve().parents[4] / "knowledge-base"
        if kb_dir.exists():
            _RAG_INSTANCE.index_directory(kb_dir)
    return _RAG_INSTANCE


class DocumentImportRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)
    source_type: str = Field(default="runbook")
    service: str = Field(default="all")
    environment: str = Field(default="all")
    version: str = Field(default="1.0")
    verified: bool = True


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)
    service: str | None = None
    environment: str | None = None


@router.post("/documents", status_code=status.HTTP_201_CREATED)
async def import_document(
    payload: DocumentImportRequest,
    _user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    c_hash = hashlib.sha256(payload.content.encode("utf-8")).hexdigest()
    existing = await db.execute(
        select(KnowledgeDocument).where(KnowledgeDocument.content_hash == c_hash)
    )
    doc = existing.scalar_one_or_none()
    if not doc:
        doc = KnowledgeDocument(
            title=payload.title,
            source_type=payload.source_type,
            version=payload.version,
            service=payload.service,
            environment=payload.environment,
            verified=payload.verified,
            content_hash=c_hash,
        )
        db.add(doc)
        await db.commit()

    chunks = build_chunks_from_text(
        document_id=doc.id,
        title=doc.title,
        content=payload.content,
        source_type=doc.source_type,
        environment=doc.environment,
        service=doc.service,
        version=doc.version,
        verified=doc.verified,
    )
    indexed = get_rag().index_chunks(chunks)
    return {"id": doc.id, "title": doc.title, "chunks_indexed": indexed, "verified": doc.verified}


@router.get("/documents")
async def list_documents(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc()))
    return [
        {
            "id": d.id,
            "title": d.title,
            "source_type": d.source_type,
            "version": d.version,
            "service": d.service,
            "verified": d.verified,
            "created_at": d.created_at.isoformat(),
        }
        for d in res.scalars().all()
    ]


@router.post("/search")
async def search_knowledge(
    payload: KnowledgeSearchRequest,
    _user: Annotated[User, Depends(get_current_user)],
):
    hits = get_rag().search(
        query=payload.query,
        top_k=payload.top_k,
        service=payload.service,
        environment=payload.environment,
    )
    return [
        {
            "chunk_id": h.chunk_id,
            "document_id": h.document_id,
            "title": h.title,
            "source_type": h.source_type,
            "service": h.service,
            "score": h.score,
            "citation": h.citation,
            "content": h.safe_content,
        }
        for h in hits
    ]
