// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Cliente de la API del chat propio. El navegador solo habla con este sitio.
 */

/**
 * @typedef {{
 *   id: number,
 *   autor: 'visitante' | 'datamaq',
 *   texto: string,
 *   enviado: number,
 *   opciones: string[],
 *   archivos: { nombre: string, url: string }[],
 *   marca: string
 * }} MensajeChat
 * @typedef {{ conversacion: number | null, mensajes: MensajeChat[] }} Lectura
 * @typedef {{ conversacion: number | null, mensaje: MensajeChat | null, registrada?: boolean, contacto?: string }} Envio
 *   `registrada`: el CRM no respondió, pero la consulta quedó guardada porque la persona dejó un contacto.
 */

const BASE = '/api/chat';

/** Sin plazo, un envío colgado dejaría el mensaje «enviándose» para siempre. El servidor corta antes, a los 6 s. */
const PLAZO_MS = 10000;
/** Incluye subir hasta 10 MB desde un celular. */
const PLAZO_ARCHIVO_MS = 60000;

export class ErrorDeChat extends Error {
    /** @param {number} estado */
    constructor(estado) {
        super(`chat ${estado}`);
        /** El sitio responde, pero el CRM no. */
        this.crmCaido = estado === 502;
    }
}

/**
 * @param {string} ruta
 * @param {RequestInit} [opciones]
 * @param {number} [plazo]
 * @returns {Promise<unknown>}
 */
const pedir = async (ruta, opciones = {}, plazo = PLAZO_MS) => {
    const respuesta = await fetch(`${BASE}${ruta}`, { ...opciones, signal: AbortSignal.timeout(plazo) });
    if (!respuesta.ok) {
        throw new ErrorDeChat(respuesta.status);
    }
    return respuesta.json();
};

/**
 * @param {boolean} completo Trae también lo anterior a los últimos 20.
 * @returns {Promise<Lectura>}
 */
export const leerMensajes = async (completo) =>
    /** @type {Lectura} */ (await pedir(completo ? '/mensajes?completo=true' : '/mensajes'));

/**
 * @param {string} texto
 * @param {Record<string, string>} origen
 * @param {string[]} pendientes Mensajes anteriores que no llegaron.
 * @returns {Promise<Envio>}
 */
export const enviarTexto = async (texto, origen, pendientes) =>
    /** @type {Envio} */ (await pedir('/mensajes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ texto, origen, pendientes }),
    }));

/**
 * @param {File} archivo
 * @param {Record<string, string>} origen
 * @returns {Promise<Envio>}
 */
export const enviarArchivo = async (archivo, origen) =>
    /** @type {Envio} */ (await pedir(`/archivos?${new URLSearchParams({ pagina_origen: origen.pagina_origen ?? '' })}`, {
        method: 'POST',
        headers: { 'Content-Type': archivo.type, 'X-Nombre-Archivo': encodeURIComponent(archivo.name).slice(0, 600) },
        body: archivo,
    }, PLAZO_ARCHIVO_MS));
