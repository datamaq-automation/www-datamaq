"""src/domain/asistente/entities.py — Entidades y máquina de diálogo del asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from dataclasses import dataclass, field, replace

from src.domain.asistente.value_objects import (
    _NO,
    _SI,
    FALLOS_PARA_DERIVAR,
    CatalogoDataMaq,
    Opcion,
    Respuesta,
    Slots,
    TextoNormalizado,
)

_OPCIONES_SERVICIO: tuple[Opcion, ...] = (
    Opcion("factor_potencia", "Factor de potencia (cos φ)"),
    Opcion("potencia_contratada", "Potencia contratada / Demanda"),
    Opcion("powermeter", "Instalación Powermeter IoT"),
    Opcion("planos", "Planos eléctricos AEA"),
    Opcion("predios", "Sub-medición para predios"),
    Opcion("xubio", "Integración con Xubio"),
    Opcion("cursos", "Capacitación In-Company"),
)

_OPCIONES_TARIFA: tuple[Opcion, ...] = (
    Opcion("T2", "T2 (Mediana demanda)"),
    Opcion("T3_BT", "T3 BT (Gran demanda Baja Tensión)"),
    Opcion("T3_MT", "T3 MT (Gran demanda Media Tensión)"),
    Opcion("T1", "T1 (Pequeña demanda)"),
)

_TITULOS_SERVICIO: dict[str, str] = {op.clave: op.etiqueta for op in _OPCIONES_SERVICIO}


@dataclass(frozen=True, slots=True)
class Conversacion:
    """Estado inmutable de una conversación del asistente."""

    estado: str = "saludo"
    slots: Slots = field(default_factory=Slots)
    fallos: int = 0
    motivo_derivacion: str | None = None
    mensajes: int = 0


@dataclass(frozen=True, slots=True)
class Paso:
    """Resultado de avanzar un turno de conversación."""

    conversacion: Conversacion
    respuesta: Respuesta


def _combinar(actuales: Slots, nuevos: Slots) -> Slots:
    return Slots(
        servicio=nuevos.servicio or actuales.servicio,
        tarifa=nuevos.tarifa or actuales.tarifa,
        zona=nuevos.zona or actuales.zona,
        contacto=nuevos.contacto or actuales.contacto,
    )


def resumen(slots: Slots) -> str:
    """Formatea un resumen legible de los slots capturados."""
    partes: list[str] = []
    if slots.servicio:
        partes.append(_TITULOS_SERVICIO.get(slots.servicio, slots.servicio))
    if slots.tarifa:
        partes.append(f"tarifa {slots.tarifa.replace('_', ' ')}")
    if slots.zona:
        partes.append(f"en {slots.zona.title()}")
    return ", ".join(partes) if partes else "consulta técnica"


def _derivar(conv: Conversacion, motivo: str, clave: str) -> Paso:
    nueva = replace(conv, estado="derivada", motivo_derivacion=motivo)
    return Paso(conversacion=nueva, respuesta=Respuesta(clave=clave))


def _siguiente_pregunta(conv: Conversacion) -> Paso:
    faltantes = conv.slots.faltantes()
    if not faltantes:
        nueva = replace(conv, estado="confirmacion", fallos=0)
        return Paso(
            conversacion=nueva,
            respuesta=Respuesta(
                clave="confirmar_resumen",
                parametros={"resumen": resumen(conv.slots)},
                opciones=(Opcion("si", "Sí, confirmar"), Opcion("no", "Corregir datos")),
            ),
        )
    siguiente = faltantes[0]
    nueva = replace(conv, estado="consulta")
    if siguiente == "servicio":
        return Paso(
            conversacion=nueva,
            respuesta=Respuesta(clave="preguntar_servicio", opciones=_OPCIONES_SERVICIO),
        )
    if siguiente == "tarifa":
        return Paso(
            conversacion=nueva,
            respuesta=Respuesta(clave="preguntar_tarifa", opciones=_OPCIONES_TARIFA),
        )
    return Paso(
        conversacion=nueva,
        respuesta=Respuesta(clave="preguntar_zona"),
    )


def _sin_avance(conv: Conversacion) -> Paso:
    fallos = conv.fallos + 1
    if fallos >= FALLOS_PARA_DERIVAR:
        return _derivar(conv, "no_entiende", "derivar_no_entiende")
    faltantes = conv.slots.faltantes()
    campo = faltantes[0] if faltantes else "servicio"
    nueva = replace(conv, estado="consulta", fallos=fallos)
    opciones: tuple[Opcion, ...] = ()
    if campo == "servicio":
        opciones = _OPCIONES_SERVICIO
    elif campo == "tarifa":
        opciones = _OPCIONES_TARIFA
    return Paso(
        conversacion=nueva,
        respuesta=Respuesta(clave=f"aclarar_{campo}", opciones=opciones),
    )


def _confirmacion(conv: Conversacion, palabras: set[str], catalogo: CatalogoDataMaq) -> Paso:
    if palabras & _SI:
        if conv.slots.tarifa == "T1":
            nueva = replace(conv, estado="contacto", fallos=0)
            return Paso(conversacion=nueva, respuesta=Respuesta(clave="aviso_t1"))
        precio = catalogo.precio_de(
            "instalacion-hardware" if conv.slots.servicio == "powermeter" else "consultoria-energia"
        )
        nueva = replace(conv, estado="contacto", fallos=0)
        return Paso(
            conversacion=nueva,
            respuesta=Respuesta(clave="pedir_contacto", parametros={"precio": precio}),
        )
    if palabras & _NO:
        reiniciada = replace(conv, estado="consulta", slots=Slots(), fallos=0)
        return Paso(
            conversacion=reiniciada,
            respuesta=Respuesta(clave="preguntar_servicio", opciones=_OPCIONES_SERVICIO),
        )
    fallos = conv.fallos + 1
    if fallos >= FALLOS_PARA_DERIVAR:
        return _derivar(conv, "no_entiende", "derivar_no_entiende")
    return Paso(
        conversacion=replace(conv, fallos=fallos),
        respuesta=Respuesta(
            clave="confirmar_resumen",
            parametros={"resumen": resumen(conv.slots)},
            opciones=(Opcion("si", "Sí, confirmar"), Opcion("no", "Corregir datos")),
        ),
    )


def contacto_recibido(conv: Conversacion) -> Paso:
    """Marca el cierre de captura de contacto para derivación."""
    nueva = replace(conv, estado="cierre", fallos=0, motivo_derivacion=conv.motivo_derivacion or "calificado")
    return Paso(conversacion=nueva, respuesta=Respuesta(clave="cierre_derivacion"))


def _turno_por_estado(
    actualizada: Conversacion,
    con_slots: Conversacion,
    palabras: set[str],
    nuevos: Slots,
    avanzo: bool,
    intencion: str,
    catalogo: CatalogoDataMaq,
) -> Paso:
    if actualizada.estado == "confirmacion" and not avanzo:
        return _confirmacion(con_slots, palabras, catalogo)
    if actualizada.estado == "contacto":
        clave = "cierre_derivacion" if nuevos.contacto else "pedir_contacto"
        return (
            contacto_recibido(con_slots)
            if nuevos.contacto
            else Paso(conversacion=con_slots, respuesta=Respuesta(clave=clave))
        )
    if avanzo:
        return _siguiente_pregunta(replace(con_slots, fallos=0))
    if actualizada.estado == "saludo" and intencion in {"saludo", "otro"} and len(palabras) <= 3:
        return Paso(
            conversacion=replace(con_slots, estado="consulta"),
            respuesta=Respuesta(clave="saludo", opciones=_OPCIONES_SERVICIO),
        )
    return _sin_avance(con_slots)


def responder(
    conv: Conversacion,
    texto: TextoNormalizado,
    nuevos: Slots,
    intencion: str,
    catalogo: CatalogoDataMaq,
) -> Paso:
    """Avanza un turno de la máquina de diálogo según intención, slots y estado actual."""
    actualizada = replace(conv, mensajes=conv.mensajes + 1)
    if intencion == "persona" or actualizada.estado == "derivada":
        return _derivar(actualizada, "pide_persona", "derivar_persona")
    if actualizada.estado == "cierre":
        return Paso(conversacion=actualizada, respuesta=Respuesta(clave="cierre_derivacion"))

    palabras = set(texto.palabras)
    combinados = _combinar(actualizada.slots, nuevos)
    avanzo = combinados != actualizada.slots
    return _turno_por_estado(
        actualizada, replace(actualizada, slots=combinados), palabras, nuevos, avanzo, intencion, catalogo
    )
