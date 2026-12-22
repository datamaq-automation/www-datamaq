"""src/application/content/use_cases/editorial_loader.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
import os
from typing import Any

import yaml
from pydantic import ValidationError

from src.application.content.dtos.editorial_dto import CasoModel, CasosContainerModel, GuiaModel, GuiasContainerModel
from src.application.content.use_cases.markdown_parser import MarkdownParser

logger = logging.getLogger(__name__)


class EditorialLoader:
    """Lee casos y guías."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir: str = data_dir if data_dir is not None else "data"
        self.cases_dir = os.path.join(self.data_dir, "core", "casos")
        self.guias_dir = os.path.join(self.data_dir, "core", "guias")
        self.markdown_parser = MarkdownParser()
        self._cached_casos: CasosContainerModel | None = None
        self._cached_guias: GuiasContainerModel | None = None

    def _cargar_caso(self, ruta: str, carpeta: str) -> CasoModel | None:
        """Un caso inválido se saltea y se registra: no puede tirar toda la sección.

        La validación estricta está en scripts/validate_content.py (CI). El log lleva solo
        campos y tipo de error, nunca los valores del archivo.
        """
        try:
            with open(ruta, encoding="utf-8") as f:
                caso_data: dict[str, Any] = yaml.safe_load(f) or {}
            if caso_data.get("content"):
                caso_data["content"] = self.markdown_parser.to_html(caso_data["content"])
            return CasoModel.model_validate(caso_data)
        except ValidationError as e:
            motivo = "; ".join(
                f"{'.'.join(str(p) for p in err['loc']) or 'caso'}: {err['msg']}"
                for err in e.errors(include_input=False, include_url=False)
            )
        except (yaml.YAMLError, ValueError, TypeError, AttributeError) as e:
            motivo = type(e).__name__
        logger.error("Caso omitido por inválido: slug=%s motivo=%s", carpeta, motivo)
        return None

    def get_casos_container(self) -> CasosContainerModel:
        if self._cached_casos is None:
            casos_list: list[CasoModel] = []

            if os.path.exists(self.cases_dir):
                for folder_name in sorted(os.listdir(self.cases_dir)):
                    caso_folder_path = os.path.join(self.cases_dir, folder_name)
                    if os.path.isdir(caso_folder_path):
                        caso_yaml_path = os.path.join(caso_folder_path, "caso.yaml")
                        if os.path.exists(caso_yaml_path):
                            caso = self._cargar_caso(caso_yaml_path, folder_name)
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

            if os.path.exists(self.guias_dir):
                for folder_name in sorted(os.listdir(self.guias_dir)):
                    guia_folder_path = os.path.join(self.guias_dir, folder_name)
                    if os.path.isdir(guia_folder_path):
                        guia_yaml_path = os.path.join(guia_folder_path, "guia.yaml")
                        if os.path.exists(guia_yaml_path):
                            with open(guia_yaml_path, encoding="utf-8") as f:
                                guia_data: dict[str, Any] = yaml.safe_load(f) or {}
                            if guia_data.get("content"):
                                guia_data["content"] = self.markdown_parser.to_html(guia_data["content"])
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
