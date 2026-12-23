"""Modèles de base de données.

Un Dashboard = un fichier Excel indépendant (jamais fusionné avec un autre).
Sa configuration (KPI, graphiques, filtres, disposition) est stockée en JSON et survit
aux changements de données : seules les versions de fichier changent.

Structure prévue de `Dashboard.config` (schema_version = 1) :
{
  "schema_version": 1,
  "kpis":    [{"id", "title", "column", "aggregation", "format": {"decimals", "unit"}}],
  "charts":  [{"id", "type", "title", "x", "y", "aggregation", "options"}],
  "filters": [{"id", "column", "kind"}],
  "layout":  [{"id", "x", "y", "w", "h"}]
}
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Dashboard(Base):
    __tablename__ = "dashboards"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    config: Mapped[dict] = mapped_column(JSON, default=lambda: {"schema_version": 1})
    update_mode: Mapped[str] = mapped_column(String(20), default="replace")  # "replace" | "history"
    current_version_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    versions: Mapped[list["FileVersion"]] = relationship(
        back_populates="dashboard", cascade="all, delete-orphan", order_by="FileVersion.uploaded_at"
    )


class FileVersion(Base):
    __tablename__ = "file_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    dashboard_id: Mapped[int] = mapped_column(ForeignKey("dashboards.id", ondelete="CASCADE"))
    original_filename: Mapped[str] = mapped_column(String(300))
    stored_path: Mapped[str] = mapped_column(String(500))      # fichier original, jamais modifié
    sheet_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    header_row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    n_rows: Mapped[int] = mapped_column(Integer, default=0)
    n_columns: Mapped[int] = mapped_column(Integer, default=0)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    dashboard: Mapped[Dashboard] = relationship(back_populates="versions")
