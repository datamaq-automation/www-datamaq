"""src/application/content/use_cases/editorial_loader.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from typing import cast

from pydantic import ValidationError

from src.application.content.dtos.editorial_dto import CasoModel, CasosContainerModel, GuiaModel, GuiasContainerModel
from src.domain.content.ports import DatosGateway, HtmlGateway

logger = logging.getLogger(__name__)


class EditorialLoader:
    """Lee casos y guías."""

    def __init__(self, datos: DatosGateway, html: HtmlGateway) -> None:
        self.datos = datos
        self.html = html
        self.cases_dir = "core/casos"
        self.guias_dir = "core/guias"
        self._cached_casos: CasosContainerModel | None = None
        self._cached_guias: GuiasContainerModel | None = None

    def _cargar_caso(self, ruta: str, carpeta: str) -> CasoModel | None:
        """Un caso inválido se saltea y se registra: no puede tirar toda la sección.

        La validación estricta está en scripts/validate_content.py (CI). El log lleva solo
        campos y tipo de error, nunca los valores del archivo.
        """
        try:
            caso_data: dict[str, object] = self.datos.leer(ruta)
            if caso_data.get("content"):
                caso_data["content"] = self.html.to_html(cast(str, caso_data["content"]))
            return CasoModel.model_validate(caso_data)
        except ValidationError as e:
            motivo = "; ".join(
                f"{'.'.join(str(p) for p in err['loc']) or 'caso'}: {err['msg']}"
                for err in e.errors(include_input=False, include_url=False)
            )
        except (ValueError, TypeError, AttributeError) as e:
            motivo = type(e).__name__
        logger.error("Caso omitido por inválido: slug=%s motivo=%s", carpeta, motivo)
        return None

    def get_casos_container(self) -> CasosContainerModel:
        if self._cached_casos is None:
            casos_list: list[CasoModel] = []

            for carpeta in self.datos.carpetas(self.cases_dir):
                ruta = f"{self.cases_dir}/{carpeta}/caso.yaml"
                if self.datos.existe(ruta):
                    caso = self._cargar_caso(ruta, carpeta)
                    if caso:
                        casos_list.append(caso)

            self._cached_casos = CasosContainerModel(casos=casos_list)
        return self._cached_casos

    def get_casos(self) -> list[CasoModel]:
        return self.get_casos_container().casos

    def get_caso_por_slug(self, slug: str) -> CasoModel | None:
        for caso in self.get_casos():
            if caso.slug == slug:
                return caso
        return None

    def get_guias_container(self) -> GuiasContainerModel:
        if self._cached_guias is None:
            guias_list: list[GuiaModel] = []

            for carpeta in self.datos.carpetas(self.guias_dir):
                ruta = f"{self.guias_dir}/{carpeta}/guia.yaml"
                if self.datos.existe(ruta):
                    guia_data: dict[str, object] = self.datos.leer(ruta)
                    if guia_data.get("content"):
                        guia_data["content"] = self.html.to_html(cast(str, guia_data["content"]))
                    guias_list.append(GuiaModel.model_validate(guia_data))

            self._cached_guias = GuiasContainerModel(guias=guias_list)
        return self._cached_guias

    def get_guias(self) -> list[GuiaModel]:
        return self.get_guias_container().guias

    def get_guia_por_slug(self, slug: str) -> GuiaModel | None:
        for guia in self.get_guias():
            if guia.slug == slug:
                return guia
        return None
