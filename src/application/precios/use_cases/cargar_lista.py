"""src/application/precios/use_cases/cargar_lista.py — Carga una lista de precios de venta, con simulación previa."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import csv
import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from src.domain.precios.entities import PrecioInvalidoError, PrecioVenta
from src.domain.precios.ports import PreciosRepository

COLUMNAS = ("codigo", "descripcion", "unidad", "importe", "vigente_desde", "vigente_hasta", "publicable")
_IMPORTE = re.compile(r"[0-9]+(?:\.[0-9]{1,2})?")


@dataclass(frozen=True)
class CambioPrecio:
    nuevo: PrecioVenta
    anterior: PrecioVenta | None


@dataclass(frozen=True)
class ResultadoCarga:
    cambios: tuple[CambioPrecio, ...]
    sin_cambios: int
    aplicado: bool


def _importe(texto: str) -> Decimal:
    """No interpreta: «15.000» puede ser quince mil o quince."""
    if not _IMPORTE.fullmatch(texto):
        raise PrecioInvalidoError(
            f"el importe «{texto}» va sin separador de miles y con punto decimal, con dos decimales como máximo"
        )
    return Decimal(texto)


def _fecha(texto: str, campo: str) -> date:
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise PrecioInvalidoError(f"{campo} va como AAAA-MM-DD") from None


def _publicable(texto: str) -> bool:
    valor = texto.lower()
    if valor not in ("", "no", "si", "sí"):
        raise PrecioInvalidoError("publicable es «si» o «no»; vacío es no")
    return valor in ("si", "sí")


def _precio(fila: dict[str, str], autor: str) -> PrecioVenta:
    hasta = fila["vigente_hasta"]
    return PrecioVenta(
        codigo=fila["codigo"],
        descripcion=fila["descripcion"],
        unidad=fila["unidad"],
        importe=_importe(fila["importe"]),
        vigente_desde=_fecha(fila["vigente_desde"], "vigente_desde"),
        vigente_hasta=_fecha(hasta, "vigente_hasta") if hasta else None,
        publicable=_publicable(fila["publicable"]),
        autor=autor,
    )


def leer_lista(lineas: Iterable[str], autor: str) -> list[PrecioVenta]:
    """Lee el CSV completo o falla: una columna de más (un costo, un margen) también es un error."""
    lector = csv.DictReader(lineas)
    if tuple(lector.fieldnames or ()) != COLUMNAS:
        raise PrecioInvalidoError(f"las columnas tienen que ser exactamente: {', '.join(COLUMNAS)}")
    precios: list[PrecioVenta] = []
    vistos: set[str] = set()
    for fila in lector:
        try:
            if None in fila or None in fila.values():
                raise PrecioInvalidoError("la fila no tiene la misma cantidad de columnas que el encabezado")
            precio = _precio({clave: valor.strip() for clave, valor in fila.items()}, autor)
            if precio.codigo in vistos:
                raise PrecioInvalidoError("el código está repetido en la lista")
        except PrecioInvalidoError as error:
            raise PrecioInvalidoError(f"línea {lector.line_num}: {error}") from None
        vistos.add(precio.codigo)
        precios.append(precio)
    if not precios:
        raise PrecioInvalidoError("la lista está vacía")
    return precios


class CargarLista:
    """Agrega precios nuevos. Los anteriores quedan, así un presupuesto ya emitido se puede reconstruir."""

    def __init__(self, precios: PreciosRepository) -> None:
        self._precios = precios

    async def ejecutar(self, lista: list[PrecioVenta], *, aplicar: bool = False) -> ResultadoCarga:
        cambios: list[CambioPrecio] = []
        for nuevo in lista:
            anterior = await self._precios.ultimo(nuevo.codigo, nuevo.vigente_desde)
            if anterior is None or replace(anterior, autor=nuevo.autor) != nuevo:
                cambios.append(CambioPrecio(nuevo, anterior))
        if aplicar and cambios:
            await self._precios.agregar([cambio.nuevo for cambio in cambios])
        return ResultadoCarga(tuple(cambios), len(lista) - len(cambios), aplicar)
