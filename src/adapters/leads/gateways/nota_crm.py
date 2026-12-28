"""src/adapters/leads/gateways/nota_crm.py — La consulta del formulario como nota privada de Chatwoot."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re

from src.domain.leads.entities import ConsultaParaCrm

_MARKDOWN = re.compile(r"([\\`*_\[\]()<>#|~!])")
_LISTA = re.compile(r"^([-+=])", re.MULTILINE)
_NUMERADA = re.compile(r"^(\d+)([.)])", re.MULTILINE)


def sin_nulos(valor: str) -> str:
    """PostgreSQL, la base de Chatwoot, los rechaza: esa consulta fallaría siempre."""
    return valor.replace("\x00", "")


def como_texto(valor: str) -> str:
    """Lo que escribió el visitante, sin que Chatwoot lo interprete.

    También en una nota privada ejecuta plantillas Liquid (`{{ }}`, `{% %}`) y avisa a quien se mencione con `mention://`.
    """
    limpio = "\n".join(linea.strip() for linea in sin_nulos(valor).splitlines())
    limpio = re.sub(r"\{(?=[{%])", "{ ", limpio)
    limpio = re.sub(r"(?i)mention:(?=/)", "mention: ", limpio)
    limpio = _MARKDOWN.sub(r"\\\1", limpio)
    limpio = _NUMERADA.sub(r"\1\\\2", limpio)
    return _LISTA.sub(r"\\\1", limpio)


def _sin_parametros(direccion: str | None) -> str:
    """Los parámetros de campaña pueden traer identificadores de clic (`gclid`)."""
    return (direccion or "").split("?", 1)[0]


def nota_de_consulta(consulta: ConsultaParaCrm) -> str:
    """La ve el equipo, nunca el visitante."""
    campos = (
        ("Nombre", consulta.nombre),
        ("Empresa", consulta.empresa),
        ("Correo", consulta.email),
        ("Teléfono", consulta.telefono),
        ("Servicio", consulta.servicio),
        ("Página", _sin_parametros(consulta.pagina)),
        ("Origen", _sin_parametros(consulta.origen)),
    )
    lineas = ["Consulta del formulario de la web."]
    if not consulta.email:
        lineas.insert(0, "Contestar por teléfono: no dejó correo, y lo que se escriba acá no le llega.")
    lineas += [f"{rotulo}: {como_texto(valor)}" for rotulo, valor in campos if valor and valor.strip()]
    return "\n".join([*lineas, "", "Mensaje:", como_texto(consulta.mensaje)])
