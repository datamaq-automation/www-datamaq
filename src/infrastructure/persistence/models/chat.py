"""src/infrastructure/persistence/models/chat.py — Conversaciones en las que el robot espera una respuesta (#353)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import datetime

from sqlalchemy import DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.persistence.models.leads import Base


class ChatEsperaModel(Base):
    """Solo el número de conversación y las horas (UTC): lo que dijo la persona queda en Chatwoot."""

    __tablename__ = "chat_esperas"

    conversacion_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    vence_en: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    tomada_hasta: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    """Un proceso la está pasando. Si se corta, después de esa hora la toma otro."""
