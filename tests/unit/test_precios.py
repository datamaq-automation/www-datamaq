"""tests/unit/test_precios.py — Reglas de la lista de precios. Los importes son inventados (111,11 y similares)."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

import pytest

from src.application.precios.use_cases.cargar_lista import COLUMNAS, CargarLista, leer_lista
from src.application.precios.use_cases.consultar_precio import ConsultarPrecio, formatear_importe
from src.domain.precios.entities import A_COTIZAR, PrecioInvalidoError, PrecioVenta
from src.domain.precios.ports import PreciosRepository

HOY = date(2030, 6, 15)
ENCABEZADO = ",".join(COLUMNAS)
FILA = "item-prueba,Ítem inventado,unidad,111.11,2030-01-01,,"


class ListaEnMemoria(PreciosRepository):
    def __init__(self, *precios: PrecioVenta) -> None:
        self.filas: list[PrecioVenta] = list(precios)

    async def ultimo(self, codigo: str, fecha: date) -> PrecioVenta | None:
        candidatos = [p for p in self.filas if p.codigo == codigo and p.vigente_desde <= fecha]
        return max(reversed(candidatos), key=lambda p: p.vigente_desde, default=None)

    async def agregar(self, precios: Sequence[PrecioVenta]) -> None:
        self.filas.extend(precios)


def _precio(
    importe: str = "111.11", desde: date = date(2030, 1, 1), hasta: date | None = None, publicable: bool = True
) -> PrecioVenta:
    return PrecioVenta("item-prueba", "Ítem inventado", "unidad", Decimal(importe), desde, "Prueba", hasta, publicable)


@pytest.mark.asyncio
async def test_precio_vigente_y_publicable() -> None:
    respuesta = await ConsultarPrecio(ListaEnMemoria(_precio())).ejecutar("item-prueba", HOY)
    assert respuesta.texto == "$111,11 por unidad"
    assert respuesta.precio is not None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lista",
    [
        ListaEnMemoria(),
        ListaEnMemoria(_precio(hasta=date(2030, 6, 14))),
        ListaEnMemoria(_precio(desde=date(2030, 6, 16))),
        ListaEnMemoria(_precio(publicable=False)),
        # Vencido el último, no revive el anterior.
        ListaEnMemoria(_precio(), _precio("222.22", date(2030, 2, 1), date(2030, 3, 1))),
    ],
    ids=["sin precio", "vencido", "futuro", "no publicable", "el anterior no revive"],
)
async def test_sin_precio_que_mostrar_es_a_cotizar(lista: ListaEnMemoria) -> None:
    respuesta = await ConsultarPrecio(lista).ejecutar("item-prueba", HOY)
    assert respuesta.texto == A_COTIZAR
    assert respuesta.precio is None


@pytest.mark.asyncio
async def test_lo_no_publicable_solo_se_ve_puertas_adentro() -> None:
    consulta = ConsultarPrecio(ListaEnMemoria(_precio(publicable=False)))
    assert (await consulta.ejecutar("item-prueba", HOY, uso_interno=True)).precio is not None


def test_formato_en_pesos() -> None:
    assert formatear_importe(Decimal("1111111")) == "$1.111.111"
    assert formatear_importe(Decimal("1111.10")) == "$1.111,10"


def test_publicable_es_no_por_defecto() -> None:
    assert leer_lista([ENCABEZADO, FILA], "Prueba")[0].publicable is False


@pytest.mark.parametrize(
    ("lineas", "mensaje"),
    [
        ([ENCABEZADO], "vacía"),
        ([ENCABEZADO + ",costo", FILA + ",1"], "columnas"),
        ([ENCABEZADO, FILA + ",sobra"], "línea 2"),
        ([ENCABEZADO, FILA, FILA], "línea 3: el código está repetido"),
        ([ENCABEZADO, FILA.replace("111.11", '"1.111,11"')], "línea 2: el importe «1.111,11»"),
        ([ENCABEZADO, FILA.replace("111.11", "0")], "mayor que cero"),
        ([ENCABEZADO, FILA.replace("111.11", "NaN")], "el importe «NaN»"),
        ([ENCABEZADO, FILA.replace("111.11", "x")], "el importe «x»"),
        ([ENCABEZADO, FILA.replace("2030-01-01", "01/01/2030")], "AAAA-MM-DD"),
        ([ENCABEZADO, FILA.replace("2030-01-01,", "2030-01-01,2029-01-01")], "anterior"),
        ([ENCABEZADO, FILA + "quizás"], "publicable"),
        ([ENCABEZADO, FILA.replace("unidad", " ")], "falta unidad"),
    ],
)
def test_una_lista_con_errores_no_se_lee(lineas: list[str], mensaje: str) -> None:
    with pytest.raises(PrecioInvalidoError, match=mensaje):
        leer_lista(lineas, "Prueba")


@pytest.mark.parametrize(
    "importe", ["15.000", "15,000", "1.500.000", "15,00", "15.", ".15", "-15", "1e3", "1_500", "$15", ""]
)
def test_un_importe_que_admite_dos_lecturas_se_rechaza(importe: str) -> None:
    """«15.000» son quince mil en una planilla argentina y quince para Python: no se interpreta, se pide de nuevo."""
    fila = FILA.replace("111.11", f'"{importe}"')
    with pytest.raises(PrecioInvalidoError) as error:
        leer_lista([ENCABEZADO, FILA.replace("item-prueba", "item-bueno"), fila], "Prueba")
    assert str(error.value).startswith(f"línea 3: el importe «{importe}»")


@pytest.mark.parametrize(("importe", "leido"), [("15000", "15000"), ("15.00", "15"), ("15.5", "15.5")])
def test_importe_con_punto_decimal(importe: str, leido: str) -> None:
    assert leer_lista([ENCABEZADO, FILA.replace("111.11", importe)], "Prueba")[0].importe == Decimal(leido)


@pytest.mark.asyncio
async def test_simular_no_guarda_y_repetir_la_lista_no_duplica() -> None:
    lista = ListaEnMemoria()
    precios = leer_lista([ENCABEZADO, FILA], "Prueba")
    simulado = await CargarLista(lista).ejecutar(precios)
    assert (len(simulado.cambios), simulado.aplicado, lista.filas) == (1, False, [])

    await CargarLista(lista).ejecutar(precios, aplicar=True)
    repetido = await CargarLista(lista).ejecutar(leer_lista([ENCABEZADO, FILA], "Otra"), aplicar=True)
    assert (len(repetido.cambios), repetido.sin_cambios, len(lista.filas)) == (0, 1, 1)
