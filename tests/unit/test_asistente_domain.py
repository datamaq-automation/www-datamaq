"""tests/unit/test_asistente_domain.py — Tests unitarios del dominio del asistente."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import math

from src.domain.asistente.entities import Conversacion, contacto_recibido, responder, resumen
from src.domain.asistente.services.dialogo import IndiceFaq, clasificar, extraer, normalizar
from src.domain.asistente.services.espectro import extraer_mfcc
from src.domain.asistente.services.habla import normalizar_amplitud, recortar_silencios
from src.domain.asistente.services.hmm import ClasificadorHMM, entrenar_hmm_izquierda_derecha
from src.domain.asistente.value_objects import (
    MARCA_CORREO,
    MARCA_TELEFONO,
    CatalogoDataMaq,
    PreguntaFrecuente,
    SenalAudio,
    TarifaPlan,
)


def _catalogo_prueba() -> CatalogoDataMaq:
    return CatalogoDataMaq(
        planes=(
            TarifaPlan(id="instalacion-hardware", nombre="Instalación Powermeter", precio="A cotizar"),
            TarifaPlan(id="consultoria-energia", nombre="Consultoría Energética", precio="A cotizar"),
        )
    )


def test_normalizar_enmascara_correo_y_telefono() -> None:
    n = normalizar("Hola, mi mail es juan@planta.com.ar y cel +54 11 5555-1234")
    assert MARCA_CORREO in n.enmascarado
    assert MARCA_TELEFONO in n.enmascarado
    assert "juan@planta.com.ar" not in n.enmascarado


def test_extraer_slots_datamaq_y_clasificar() -> None:
    cat = _catalogo_prueba()
    n = normalizar("Tengo multa por coseno fi en Edenor, suministro T3 MT en Pilar")
    slots = extraer(n, cat)
    assert slots.servicio == "factor_potencia"
    assert slots.tarifa == "T3_MT"
    assert slots.zona == "pilar"
    assert clasificar(n, slots) == "factor_potencia"


def test_dialogo_completo_hasta_cierre_y_t1() -> None:
    cat = _catalogo_prueba()
    conv = Conversacion()
    paso1 = responder(
        conv,
        normalizar("Quiero instalar Powermeter en T2 en Garín"),
        extraer(normalizar("Quiero instalar Powermeter en T2 en Garín"), cat),
        "powermeter",
        cat,
    )
    assert paso1.conversacion.estado == "confirmacion"
    assert paso1.respuesta.clave == "confirmar_resumen"
    assert "Garin" in resumen(paso1.conversacion.slots)

    paso2 = responder(paso1.conversacion, normalizar("si"), extraer(normalizar("si"), cat), "otro", cat)
    assert paso2.conversacion.estado == "contacto"
    assert paso2.respuesta.clave == "pedir_contacto"
    assert paso2.respuesta.parametros["precio"] == "A cotizar"

    paso3 = contacto_recibido(paso2.conversacion)
    assert paso3.conversacion.estado == "cierre"
    assert paso3.respuesta.clave == "cierre_derivacion"


def test_dialogo_aviso_t1_y_derivacion_persona() -> None:
    cat = _catalogo_prueba()
    conv = Conversacion()
    n_t1 = normalizar("Multa de factor de potencia en T1 en Tigre")
    p1 = responder(conv, n_t1, extraer(n_t1, cat), "factor_potencia", cat)
    p2 = responder(p1.conversacion, normalizar("confirmo"), extraer(normalizar("confirmo"), cat), "otro", cat)
    assert p2.respuesta.clave == "aviso_t1"

    p_persona = responder(
        Conversacion(),
        normalizar("pasame con un asesor humano"),
        extraer(normalizar("pasame con un asesor humano"), cat),
        "persona",
        cat,
    )
    assert p_persona.conversacion.estado == "derivada"
    assert p_persona.respuesta.clave == "derivar_persona"


def test_indice_faq_encuentra_consulta_relevante() -> None:
    indice = IndiceFaq(
        [
            PreguntaFrecuente(id="factor_potencia", formas=("multas por factor de potencia coseno fi",)),
            PreguntaFrecuente(id="xubio", formas=("integracion api rest con erp xubio",)),
        ],
        umbral=0.35,
    )
    hit = indice.buscar(normalizar("como elimino las multas de coseno fi"))
    assert hit is not None
    assert hit.id == "factor_potencia"


def test_audio_mfcc_y_hmm_clasificacion() -> None:
    frecuencia = 8000
    muestras_a = tuple(0.5 * math.sin(2.0 * math.pi * 440.0 * i / frecuencia) for i in range(1600))
    muestras_b = tuple(0.5 * math.sin(2.0 * math.pi * 1200.0 * i / frecuencia) for i in range(1600))
    senal_a = normalizar_amplitud(recortar_silencios(SenalAudio(muestras=muestras_a, frecuencia_muestreo=frecuencia)))
    senal_b = normalizar_amplitud(recortar_silencios(SenalAudio(muestras=muestras_b, frecuencia_muestreo=frecuencia)))
    mfcc_a = extraer_mfcc(senal_a)
    mfcc_b = extraer_mfcc(senal_b)
    assert len(mfcc_a) > 0 and len(mfcc_b) > 0

    modelo = ClasificadorHMM(
        modelos={
            "powermeter": entrenar_hmm_izquierda_derecha("powermeter", [mfcc_a, mfcc_a]),
            "xubio": entrenar_hmm_izquierda_derecha("xubio", [mfcc_b, mfcc_b]),
        }
    )
    pred = modelo.predecir_con_confianza(mfcc_a)
    assert pred.etiqueta == "powermeter"
    assert 0.0 <= pred.confianza <= 1.0
