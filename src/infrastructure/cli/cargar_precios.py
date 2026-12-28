"""src/infrastructure/cli/cargar_precios.py — Carga una lista de precios de venta desde un CSV."""
# SPDX-License-Identifier: AGPL-3.0-or-later

#
#   python3 -m src.infrastructure.cli.cargar_precios lista.csv --autor "Nombre"             # simula
#   python3 -m src.infrastructure.cli.cargar_precios lista.csv --autor "Nombre" --aplicar   # guarda
#
# El CSV no va en el repositorio. Los importes salen por pantalla y nunca al registro.

import argparse
import asyncio
import sys
from pathlib import Path

from src.application.precios.use_cases.cargar_lista import CambioPrecio, ResultadoCarga, leer_lista
from src.application.precios.use_cases.consultar_precio import formatear_importe
from src.domain.precios.entities import PrecioInvalidoError, PrecioVenta
from src.infrastructure.composicion.leads import cerrar_persistencia
from src.infrastructure.composicion.precios import crear_cargar_lista


def _renglon(cambio: CambioPrecio) -> str:
    nuevo = cambio.nuevo
    antes = formatear_importe(cambio.anterior.importe) if cambio.anterior else "sin precio"
    hasta = f" hasta {nuevo.vigente_hasta}" if nuevo.vigente_hasta else ""
    visible = "PUBLICABLE" if nuevo.publicable else "no publicable"
    ahora = f"{formatear_importe(nuevo.importe)} por {nuevo.unidad}"
    return f"  {nuevo.codigo}: {antes} -> {ahora}, desde {nuevo.vigente_desde}{hasta}, {visible}"


def _informe(resultado: ResultadoCarga) -> str:
    cierre = "Guardado." if resultado.aplicado else "Simulación: no se guardó nada. Para guardar, agregá --aplicar."
    renglones = [_renglon(cambio) for cambio in resultado.cambios]
    return "\n".join(
        [f"Cambios: {len(resultado.cambios)}. Sin cambios: {resultado.sin_cambios}.", *renglones, cierre, ""]
    )


async def _correr(lista: list[PrecioVenta], aplicar: bool) -> ResultadoCarga:
    try:
        return await crear_cargar_lista().ejecutar(lista, aplicar=aplicar)
    finally:
        await cerrar_persistencia()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carga precios de venta. Sin --aplicar, solo simula.")
    parser.add_argument("archivo", type=Path, help="CSV en UTF-8")
    parser.add_argument("--autor", required=True, help="quién aprobó la lista")
    parser.add_argument("--aplicar", action="store_true", help="guarda los cambios")
    args = parser.parse_args(argv)
    try:
        lista = leer_lista(args.archivo.read_text(encoding="utf-8-sig").splitlines(), args.autor)
    except (OSError, UnicodeDecodeError, PrecioInvalidoError) as error:
        sys.stderr.write(f"No se cargó nada: {error}\n")
        return 1
    sys.stdout.write(_informe(asyncio.run(_correr(lista, bool(args.aplicar)))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
