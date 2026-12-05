import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from app.core.config import get_settings
from app.core.redaction import wrap_untrusted_data
from app.rag.embeddings import BaseEmbedder, get_embedder
from app.rag.ingestion import DocumentChunk, build_chunks_from_text, parse_file_content


@dataclass
class RetrievedDocument:
    chunk_id: str
    document_id: str
    title: str
    source_type: str
    service: str
    environment: str
    version: str
    score: float
    citation: str
    safe_content: str


class HybridRAGPipeline:
    """Hybrid RAG pipeline: Qdrant dense search + sparse lexical scoring + RRF + reranking."""

    COLLECTION = "opsmind_knowledge"

    def __init__(
        self,
        qdrant_client: QdrantClient | None = None,
        embedder: BaseEmbedder | None = None,
    ) -> None:
        settings = get_settings()
        self.embedder = embedder or get_embedder(
            settings.embedding_provider, settings.embedding_model
        )
        if qdrant_client is not None:
            self.client = qdrant_client
        else:
            try:
                self.client = QdrantClient(
                    url=settings.qdrant_url, api_key=settings.qdrant_api_key or None, timeout=3.0
                )
                self.client.get_collections()
            except Exception:
                self.client = QdrantClient(":memory:")
        self._corpus: dict[str, DocumentChunk] = {}
        self._content_hashes: set[str] = set()
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        collections = {c.name for c in self.client.get_collections().collections}
        if self.COLLECTION not in collections:
            self.client.create_collection(
                collection_name=self.COLLECTION,
                vectors_config=VectorParams(size=self.embedder.dimension, distance=Distance.COSINE),
            )

    def index_chunks(self, chunks: list[DocumentChunk]) -> int:
        new_chunks = [c for c in chunks if c.content_hash not in self._content_hashes]
        if not new_chunks:
            return 0
        vectors = self.embedder.embed_texts([c.content for c in new_chunks])
        points: list[PointStruct] = []
        for chunk, vec in zip(new_chunks, vectors, strict=True):
            self._corpus[chunk.chunk_id] = chunk
            self._content_hashes.add(chunk.content_hash)
            point_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, chunk.chunk_id))
            points.append(
                PointStruct(
                    id=point_uuid,
                    vector=vec,
                    payload={
                        "chunk_id": chunk.chunk_id,
                        "document_id": chunk.document_id,
                        "title": chunk.title,
                        "source_type": chunk.source_type,
                        "service": chunk.service,
                        "environment": chunk.environment,
                        "version": chunk.version,
                        "verified": chunk.verified,
                    },
                )
            )
        self.client.upsert(collection_name=self.COLLECTION, points=points)
        return len(new_chunks)

    def index_directory(self, directory: Path) -> int:
        total = 0
        if not directory.exists():
            return 0
        for file_path in sorted(directory.rglob("*")):
            if file_path.is_file() and file_path.suffix.lower() in {".md", ".txt", ".json", ".pdf"}:
                text, meta = parse_file_content(file_path)
                chunks = build_chunks_from_text(
                    document_id=file_path.stem,
                    title=file_path.stem.replace("-", " ").title(),
                    content=text,
                    source_type=meta.get("source_type", "runbook"),
                    environment=meta.get("environment", "all"),
                    service=meta.get("service", "all"),
                    verified=meta.get("verified", True),
                )
                total += self.index_chunks(chunks)
        return total

    def _sparse_score(self, query_tokens: set[str], text: str) -> float:
        doc_tokens = set(re.findall(r"[a-z0-9_]+", text.lower()))
        if not query_tokens or not doc_tokens:
            return 0.0
        overlap = len(query_tokens & doc_tokens)
        return overlap / (len(query_tokens) ** 0.5 * len(doc_tokens) ** 0.5)

    def search(
        self,
        query: str,
        top_k: int = 5,
        service: str | None = None,
        environment: str | None = None,
    ) -> list[RetrievedDocument]:
        if not self._corpus:
            return []

        q_vec = self.embedder.embed_query(query)
        dense_hits = self.client.query_points(
            collection_name=self.COLLECTION,
            query=q_vec,
            limit=max(top_k * 3, 10),
        ).points

        dense_ranks: dict[str, int] = {}
        for rank, pt in enumerate(dense_hits, start=1):
            cid = str((pt.payload or {}).get("chunk_id", ""))
            if cid in self._corpus:
                dense_ranks[cid] = rank

        q_tokens = set(re.findall(r"[a-z0-9_]+", query.lower()))
        sparse_scored: list[tuple[str, float]] = []
        for cid, chunk in self._corpus.items():
            if service and chunk.service not in {"all", service}:
                continue
            if environment and chunk.environment not in {"all", environment}:
                continue
            s_score = self._sparse_score(q_tokens, f"{chunk.title} {chunk.content}")
            if s_score > 0.0:
                sparse_scored.append((cid, s_score))

        sparse_scored.sort(key=lambda x: x[1], reverse=True)
        sparse_ranks = {cid: rank for rank, (cid, _) in enumerate(sparse_scored, start=1)}

        # Reciprocal Rank Fusion (RRF)
        rrf_k = 60
        fused: list[tuple[str, float]] = []
        candidate_ids = set(sparse_ranks.keys())
        for cid in candidate_ids:
            r_dense = dense_ranks.get(cid, 1000)
            r_sparse = sparse_ranks.get(cid, 1000)
            score = (1.0 / (rrf_k + r_dense)) + (1.0 / (rrf_k + r_sparse))
            # Lightweight lexical rerank boost
            chunk = self._corpus[cid]
            boost = self._sparse_score(q_tokens, chunk.title) * 0.05
            fused.append((cid, score + boost))

        fused.sort(key=lambda x: x[1], reverse=True)
        results: list[RetrievedDocument] = []
        for cid, score in fused[:top_k]:
            chunk = self._corpus[cid]
            results.append(
                RetrievedDocument(
                    chunk_id=chunk.chunk_id,
                    document_id=chunk.document_id,
                    title=chunk.title,
                    source_type=chunk.source_type,
                    service=chunk.service,
                    environment=chunk.environment,
                    version=chunk.version,
                    score=round(score, 6),
                    citation=f"{chunk.document_id} (v{chunk.version}, {chunk.source_type})",
                    safe_content=wrap_untrusted_data(f"rag:{chunk.document_id}", chunk.content),
                )
            )
        return results
