"""src/infrastructure/composicion/precios.py — Arma los casos de uso de precios de venta."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from src.application.precios.use_cases.cargar_lista import CargarLista
from src.application.precios.use_cases.consultar_precio import ConsultarPrecio
from src.infrastructure.persistence.repositories.lead_repository_mysql import engine_compartido
from src.infrastructure.persistence.repositories.precios_repository import PreciosRepositorySQL


def crear_consultar_precio() -> ConsultarPrecio:
    return ConsultarPrecio(PreciosRepositorySQL(engine_compartido()))


def crear_cargar_lista() -> CargarLista:
    return CargarLista(PreciosRepositorySQL(engine_compartido()))
