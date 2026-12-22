// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Cliente HTTP y WebSocket para la API del asistente DataMaq.
 */

/**
 * @typedef {{ clave: string, etiqueta: string }} OpcionAsistente
 * @typedef {{
 *   id: string,
 *   estado: string,
 *   mensaje: string,
 *   clave?: string,
 *   opciones?: OpcionAsistente[],
 *   motivo_derivacion?: string | null,
 *   fue_entendido?: boolean
 * }} TurnoAsistente
 */

const BASE = '/api/asistente';

/**
 * @returns {Promise<TurnoAsistente>}
 */
export async function iniciarConversacion() {
    const res = await fetch(`${BASE}/conversaciones`, { method: 'POST' });
    if (!res.ok) {
        throw new Error(`Error iniciando conversación (${res.status})`);
    }
    return /** @type {Promise<TurnoAsistente>} */ (res.json());
}

/**
 * @param {string} sesionId
 * @param {string} texto
 * @returns {Promise<TurnoAsistente>}
 */
export async function enviarMensajeTexto(sesionId, texto) {
    const res = await fetch(`${BASE}/conversaciones/${encodeURIComponent(sesionId)}/mensajes`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ texto }),
    });
    if (!res.ok) {
        throw new Error(`Error enviando mensaje (${res.status})`);
    }
    return /** @type {Promise<TurnoAsistente>} */ (res.json());
}

/**
 * @param {string} sesionId
 * @param {Blob} wavBlob
 * @returns {Promise<TurnoAsistente>}
 */
export async function enviarAudioWav(sesionId, wavBlob) {
    const form = new FormData();
    form.append('audio', wavBlob, 'consulta.wav');
    const res = await fetch(`${BASE}/conversaciones/${encodeURIComponent(sesionId)}/audio`, {
        method: 'POST',
        body: form,
    });
    if (!res.ok) {
        throw new Error(`Error enviando audio (${res.status})`);
    }
    return /** @type {Promise<TurnoAsistente>} */ (res.json());
}

/**
 * @param {string} sesionId
 * @param {{ nombre: string, email?: string, celular?: string, empresa?: string, pagina?: string }} datos
 * @returns {Promise<{ registrado: boolean, estado: string, mensaje: string }>}
 */
export async function enviarContactoAsistente(sesionId, datos) {
    const res = await fetch(`${BASE}/conversaciones/${encodeURIComponent(sesionId)}/contacto`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(datos),
    });
    if (!res.ok) {
        throw new Error(`Error enviando contacto (${res.status})`);
    }
    return /** @type {Promise<{ registrado: boolean, estado: string, mensaje: string }>} */ (res.json());
}

/**
 * Abre WebSocket para recibir respuestas en tiempo real de operadores en Chatwoot.
 * @param {string} sesionId
 * @param {(payload: { tipo?: string, contenido?: string }) => void} alMensaje
 * @returns {WebSocket | null}
 */
export function conectarWebSocketAsistente(sesionId, alMensaje) {
    if (typeof WebSocket === 'undefined') {
        return null;
    }
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(`${proto}//${window.location.host}${BASE}/conversaciones/${encodeURIComponent(sesionId)}/ws`);
    ws.addEventListener('message', (ev) => {
        try {
            const data = /** @type {{ tipo?: string, contenido?: string }} */ (JSON.parse(String(ev.data)));
            if (data.tipo === 'operador' && data.contenido) {
                alMensaje(data);
            }
        } catch (_) {
            // Ignorar tramas no JSON
        }
    });
    return ws;
}
