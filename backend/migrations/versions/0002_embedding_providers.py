"""embedding + extraction providers

- doc_chunks.embedding: vector(1024) -> vector (any length; providers differ)
- documents.embed_key: which embedder made the vectors
- documents.extracted_by: which extractor read the file

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.config import settings

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("embed_key", sa.String(length=512), nullable=False, server_default=""))
    op.add_column("documents", sa.Column("extracted_by", sa.String(length=200), nullable=False, server_default=""))
    op.execute("ALTER TABLE doc_chunks ALTER COLUMN embedding TYPE vector")
    # everything indexed so far was made by the local default model
    op.execute(
        sa.text(
            "UPDATE documents SET embed_key = :key, extracted_by = 'local' WHERE status = 'indexed'"
        ).bindparams(key=f"local:{settings.embed_model}:default")
    )


def downgrade() -> None:
    op.execute(f"ALTER TABLE doc_chunks ALTER COLUMN embedding TYPE vector({int(settings.embed_dim)})")
    op.drop_column("documents", "extracted_by")
    op.drop_column("documents", "embed_key")
