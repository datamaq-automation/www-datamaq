"""src/adapters/content/presenters/presentador.py"""

# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any

from src.application.content.dtos.content_dto import ContenidoModel


def present_contenido(
    contenido: ContenidoModel,
) -> dict[str, Any]:  # any-justified: contexto de Jinja, sale de model_dump()
    """Prepara el modelo de contenido general para su presentación, inyectando CTAs dinámicos."""
    data = contenido.model_dump()
    if "content" in data and "services" in data["content"] and "cards" in data["content"]["services"]:
        for card in data["content"]["services"]["cards"]:
            if not card.get("cta") and card.get("title"):
                # Usar la primera palabra del título como fallback (mejor que nada),
                # pero lo correcto es definir cta explícito en home_sections.yaml
                first_word = card["title"].split(" ")[0].rstrip(",")
                card["cta"] = f"Consultá por {first_word}"
    return data
