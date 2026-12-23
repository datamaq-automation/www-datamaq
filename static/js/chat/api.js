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
 * @typedef {{ conversacion: number, mensaje: MensajeChat | null }} Envio
 */

const BASE = '/api/chat';

/** Sin plazo, un envío colgado dejaría el mensaje «enviándose» para siempre. */
const PLAZO_MS = 20000;

/**
 * @param {string} ruta
 * @param {RequestInit} [opciones]
 * @returns {Promise<unknown>}
 */
const pedir = async (ruta, opciones = {}) => {
    const respuesta = await fetch(`${BASE}${ruta}`, { ...opciones, signal: AbortSignal.timeout(PLAZO_MS) });
    if (!respuesta.ok) {
        throw new Error(`chat ${respuesta.status}`);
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
 * @returns {Promise<Envio>}
 */
export const enviarTexto = async (texto, origen) =>
    /** @type {Envio} */ (await pedir('/mensajes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ texto, origen }),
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
    }));
