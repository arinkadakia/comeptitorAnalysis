"""
SourceDocument — raw scraped pages / documents that feed the analysis pipeline.
"""
import enum

from sqlalchemy import ForeignKey, String, Text, Integer, Enum as SAEnum, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin


class DocumentType(str, enum.Enum):
    HOMEPAGE = "homepage"
    SERVICE_PAGE = "service_page"
    ABOUT_PAGE = "about_page"
    PRICING_PAGE = "pricing_page"
    BLOG_POST = "blog_post"
    CASE_STUDY = "case_study"
    CONTACT_PAGE = "contact_page"
    OTHER = "other"


class SourceDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    A single scraped page or document.
    Acts as the raw evidence base for extraction agents.
    """
    __tablename__ = "source_documents"

    job_id: Mapped[str] = mapped_column(
        ForeignKey("research_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    # Nullable — if null, the document belongs to the target company
    competitor_id: Mapped[str | None] = mapped_column(
        ForeignKey("competitors.id", ondelete="CASCADE"),
        nullable=True,
    )

    # ── Source metadata ────────────────────────────────────────────────────────
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    doc_type: Mapped[DocumentType] = mapped_column(
        SAEnum(DocumentType, name="document_type"),
        default=DocumentType.OTHER,
        nullable=False,
    )
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # ── Content ────────────────────────────────────────────────────────────────
    raw_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    text_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    word_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # ── Extraction metadata ────────────────────────────────────────────────────
    # Stores per-page extracted signals for fine-grained analysis
    extracted_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # TODO: Add embedding_id / vector_id once pgvector is integrated

    # ── Relationships ──────────────────────────────────────────────────────────
    job: Mapped["ResearchJob"] = relationship(  # type: ignore[name-defined]
        "ResearchJob",
        back_populates="source_documents",
    )
    competitor: Mapped["Competitor | None"] = relationship(  # type: ignore[name-defined]
        "Competitor",
        back_populates="source_documents",
    )
