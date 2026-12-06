"""Vector search over indexed, enabled knowledge-base chunks."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..models import DocChunk, Document
from .embed import embed_query


def search(db: Session, query: str, k: int = 6) -> list[dict]:
    qvec = embed_query(query)
    # cosine distance (<=>) ascending; only enabled+indexed docs
    stmt = (
        select(
            DocChunk.text,
            Document.filename,
            DocChunk.embedding.cosine_distance(qvec).label("dist"),
        )
        .join(Document, Document.id == DocChunk.document_id)
        .where(Document.enabled.is_(True), Document.status == "indexed")
        .order_by("dist")
        .limit(k)
    )
    rows = db.execute(stmt).all()
    out = []
    for text, filename, dist in rows:
        out.append({"text": text, "source": filename, "score": round(1 - float(dist), 3)})
    return out
