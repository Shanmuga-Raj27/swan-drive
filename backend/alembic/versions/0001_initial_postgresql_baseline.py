"""initial_postgresql_baseline

Revision ID: 0001_pg_baseline
Revises:
Create Date: 2026-11-29 19:18:00.000000

Clean PostgreSQL baseline schema matching app.database.db_models.
Move this file into backend/alembic/versions/ after archiving the legacy
MySQL revisions to backend/alembic/versions_mysql_archive/.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0001_pg_baseline"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create initial PostgreSQL schema."""
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=20), server_default=sa.text("'active'"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_id"), "users", ["id"], unique=False)
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "file_metadata",
        sa.Column("fileid", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("s3_key", sa.String(length=255), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=True),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("tags", sa.String(length=50), nullable=True),
        sa.Column("is_indexed", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("indexing_status", sa.String(length=20), server_default=sa.text("'PENDING'"), nullable=False),
        sa.Column("index_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("retry_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.Column("userid", sa.Integer(), nullable=False),
        sa.Column("active_index_version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("corpus_revision", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("extraction_version", sa.String(length=32), nullable=True),
        sa.Column("cleaning_version", sa.String(length=32), nullable=True),
        sa.Column("chunking_version", sa.String(length=32), nullable=True),
        sa.Column("embedding_model", sa.String(length=100), nullable=True),
        sa.Column("embedding_dimensions", sa.SmallInteger(), nullable=True),
        sa.Column("page_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("extracted_word_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("chunk_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("indexed_chunk_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("indexing_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("indexing_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rag_error_code", sa.String(length=64), nullable=True),
        sa.Column("rag_error_message", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["userid"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("fileid"),
    )
    op.create_index(op.f("ix_file_metadata_fileid"), "file_metadata", ["fileid"], unique=False)
    op.create_index(op.f("ix_file_metadata_s3_key"), "file_metadata", ["s3_key"], unique=True)
    op.create_index(op.f("ix_file_metadata_status"), "file_metadata", ["status"], unique=False)
    op.create_index(op.f("ix_file_metadata_is_indexed"), "file_metadata", ["is_indexed"], unique=False)
    op.create_index(op.f("ix_file_metadata_indexing_status"), "file_metadata", ["indexing_status"], unique=False)
    op.create_index(op.f("ix_file_metadata_userid"), "file_metadata", ["userid"], unique=False)
    op.create_index("idx_user_status", "file_metadata", ["userid", "status"], unique=False)
    op.create_index("idx_user_status_fileid", "file_metadata", ["userid", "status", "fileid"], unique=False)
    op.create_index("idx_indexing_recovery", "file_metadata", ["status", "is_indexed", "indexing_status"], unique=False)

    op.create_table(
        "user_corpus_state",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("corpus_revision", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )

    op.create_table(
        "document_chunks",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("file_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("index_version", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("chunk_id", sa.String(length=36), nullable=False),
        sa.Column("page_start", sa.Integer(), nullable=False),
        sa.Column("page_end", sa.Integer(), nullable=False),
        sa.Column("word_start", sa.Integer(), nullable=False),
        sa.Column("word_end", sa.Integer(), nullable=False),
        sa.Column("word_count", sa.Integer(), nullable=False),
        sa.Column("text_checksum", sa.String(length=64), nullable=False),
        sa.Column("clean_text", sa.Text(), nullable=False),
        sa.Column("extraction_version", sa.String(length=32), nullable=False),
        sa.Column("cleaning_version", sa.String(length=32), nullable=False),
        sa.Column("chunking_version", sa.String(length=32), nullable=False),
        sa.Column("embedding_model", sa.String(length=100), nullable=False),
        sa.Column("embedding_dimensions", sa.SmallInteger(), server_default=sa.text("768"), nullable=False),
        sa.Column("source_key", sa.String(length=1024), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["file_id"], ["file_metadata.fileid"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chunk_id", name="uq_document_chunks_chunk_id"),
        sa.UniqueConstraint("file_id", "index_version", "chunk_index", name="uq_document_chunks_file_version_index"),
    )
    op.create_index("ix_document_chunks_file_version", "document_chunks", ["file_id", "index_version"], unique=False)
    op.create_index("ix_document_chunks_hydrate", "document_chunks", ["user_id", "chunk_id", "index_version"], unique=False)
    op.create_index("ix_document_chunks_user_file_version", "document_chunks", ["user_id", "file_id", "index_version"], unique=False)

    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE UNIQUE INDEX uq_users_email_lower ON users (LOWER(email));")
        op.execute(
            """
            CREATE OR REPLACE FUNCTION set_updated_at()
            RETURNS TRIGGER AS $$
            BEGIN
                NEW.updated_at = now();
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        for tbl in ("file_metadata", "user_corpus_state", "document_chunks"):
            op.execute(
                f"""
                CREATE TRIGGER trg_{tbl}_updated_at
                BEFORE UPDATE ON {tbl}
                FOR EACH ROW
                EXECUTE FUNCTION set_updated_at();
                """
            )


def downgrade() -> None:
    """Drop initial PostgreSQL schema."""
    if op.get_bind().dialect.name == "postgresql":
        for tbl in ("document_chunks", "user_corpus_state", "file_metadata"):
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tbl}_updated_at ON {tbl};")
        op.execute("DROP FUNCTION IF EXISTS set_updated_at();")
        op.execute("DROP INDEX IF EXISTS uq_users_email_lower;")

    op.drop_index("ix_document_chunks_user_file_version", table_name="document_chunks")
    op.drop_index("ix_document_chunks_hydrate", table_name="document_chunks")
    op.drop_index("ix_document_chunks_file_version", table_name="document_chunks")
    op.drop_table("document_chunks")
    op.drop_table("user_corpus_state")

    op.drop_index("idx_indexing_recovery", table_name="file_metadata")
    op.drop_index("idx_user_status_fileid", table_name="file_metadata")
    op.drop_index("idx_user_status", table_name="file_metadata")
    op.drop_index(op.f("ix_file_metadata_userid"), table_name="file_metadata")
    op.drop_index(op.f("ix_file_metadata_indexing_status"), table_name="file_metadata")
    op.drop_index(op.f("ix_file_metadata_is_indexed"), table_name="file_metadata")
    op.drop_index(op.f("ix_file_metadata_status"), table_name="file_metadata")
    op.drop_index(op.f("ix_file_metadata_s3_key"), table_name="file_metadata")
    op.drop_index(op.f("ix_file_metadata_fileid"), table_name="file_metadata")
    op.drop_table("file_metadata")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_index(op.f("ix_users_id"), table_name="users")
    op.drop_table("users")
