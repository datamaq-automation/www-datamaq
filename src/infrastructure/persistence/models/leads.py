"""src/infrastructure/persistence/models/leads.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base declarativa para ORM de SQLAlchemy."""

    pass


class LeadNotificationOutboxModel(Base):
    """Modelo ORM SQLAlchemy para la tabla lead_notifications_outbox (Outbox Pattern ISO 9001 §8.2.3)."""

    __tablename__ = "lead_notifications_outbox"
    __table_args__ = (
        Index("ix_outbox_status_created", "status", "created_at"),
        Index("ix_outbox_lead_id", "lead_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lead_id: Mapped[str] = mapped_column(String(40), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    last_attempt_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), server_default=func.now(), nullable=False
    )


class LeadModel(Base):
    """Modelo ORM SQLAlchemy para la tabla leads."""

    __tablename__ = "leads"
    __table_args__ = (
        Index("ix_leads_created_status", "created_at", "status"),
        Index("ix_leads_campaign", "utm_campaign", "created_at"),
        Index("ix_leads_retencion", "anonymized_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    first_name: Mapped[str] = mapped_column(String(60), nullable=True)
    last_name: Mapped[str] = mapped_column(String(60), nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=True)
    company: Mapped[str] = mapped_column(String(120), nullable=True)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_contact_channel: Mapped[str] = mapped_column(String(20), default="whatsapp", nullable=True)
    page_location: Mapped[str] = mapped_column(String(500), nullable=True)
    traffic_source: Mapped[str] = mapped_column(String(500), nullable=True)
    user_agent: Mapped[str] = mapped_column(String(500), nullable=True)
    geographic_location: Mapped[str] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False, index=True)
    captcha_token: Mapped[str] = mapped_column(String(255), nullable=True)
    """Ya no se escribe: el control antispam se verifica al recibir la consulta y su valor es de un solo uso."""
    gclid: Mapped[str] = mapped_column(String(255), nullable=True)
    gbraid: Mapped[str] = mapped_column(String(255), nullable=True)
    wbraid: Mapped[str] = mapped_column(String(255), nullable=True)
    fbclid: Mapped[str] = mapped_column(String(255), nullable=True)
    utm_source: Mapped[str] = mapped_column(String(255), nullable=True)
    utm_medium: Mapped[str] = mapped_column(String(255), nullable=True)
    utm_campaign: Mapped[str] = mapped_column(String(255), nullable=True)
    lead_source: Mapped[str] = mapped_column(String(80), nullable=True)
    raw_referrer: Mapped[str] = mapped_column(String(500), nullable=True)
    landing_slug: Mapped[str] = mapped_column(String(100), nullable=True)
    cta_element: Mapped[str] = mapped_column(String(200), nullable=True)
    distribuidora: Mapped[str] = mapped_column(String(50), nullable=True)
    potencia_kw: Mapped[str] = mapped_column(String(50), nullable=True)
    servicio_interes: Mapped[str] = mapped_column(String(80), nullable=True)
    utm_term: Mapped[str] = mapped_column(String(255), nullable=True)
    utm_content: Mapped[str] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="nuevo", server_default="nuevo", nullable=False)
    contacted_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    quoted_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    closed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    rejection_reason: Mapped[str] = mapped_column(Text, nullable=True)
    converted_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    anonymized_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class LeadSubmissionModel(Base):
    """Clave de envío ya procesada: deduplica reintentos del formulario (decisión 2026-11-23)."""

    __tablename__ = "lead_submissions"
    __table_args__ = (
        UniqueConstraint("submission_key", name="uq_lead_submissions_key"),
        Index("ix_lead_submissions_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_key: Mapped[str] = mapped_column(String(36), nullable=False)
    lead_id: Mapped[str] = mapped_column(String(40), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
