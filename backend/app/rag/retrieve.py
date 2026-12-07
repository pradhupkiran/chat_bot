"""Vector search over indexed, enabled knowledge-base chunks."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import DocChunk, Document
from .embed import Embedder, active_embedder


def search(db: Session, query: str, k: int = 6, embedder: Embedder | None = None) -> list[dict]:
    embedder = embedder or active_embedder(db)
    qvec = embedder.embed_query(query)
    # cosine distance (<=>) ascending; only enabled+indexed docs made by the same embedder
    # (vectors from different models are not comparable, and may differ in length)
    stmt = (
        select(
            DocChunk.text,
            Document.filename,
            DocChunk.embedding.cosine_distance(qvec).label("dist"),
        )
        .join(Document, Document.id == DocChunk.document_id)
        .where(
            Document.enabled.is_(True),
            Document.status == "indexed",
            Document.embed_key == embedder.key,
            func.vector_dims(DocChunk.embedding) == len(qvec),
        )
        .order_by("dist")
        .limit(k)
    )
    rows = db.execute(stmt).all()
    out = []
    for text, filename, dist in rows:
        out.append({"text": text, "source": filename, "score": round(1 - float(dist), 3)})
    return out
