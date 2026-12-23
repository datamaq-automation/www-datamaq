// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Chat de Chatwoot: lógica pura, sin DOM.
 */

/**
 * Atributos de origen que se pasan al CRM al abrir el chat (mismos campos que FR-16).
 *
 * @param {string} pagina
 * @param {string | null | undefined} campana
 * @param {string | null | undefined} localidad
 * @param {string | null | undefined} [linea]
 * @returns {Record<string, string>}
 */
export const armarAtributos = (pagina, campana, localidad, linea) => {
    /** @type {Record<string, string>} */
    const atributos = { pagina_origen: pagina };
    if (campana) {
        atributos.utm_campaign = campana;
    }
    if (localidad) {
        atributos.localidad = localidad;
    }
    if (linea) {
        atributos.linea = linea;
    }
    return atributos;
};

/**
 * Línea de servicio de la página, según el mapa que manda el servidor.
 * @param {string} mapa JSON `{ "/ruta": "linea" }`.
 * @param {string} pagina
 * @returns {string | undefined}
 */
export const lineaDeLaPagina = (mapa, pagina) => {
    try {
        return JSON.parse(mapa)[pagina.replace(/(.)\/$/, '$1')];
    } catch {
        return undefined;
    }
};

/**
 * @param {unknown} mensaje Mensaje que entrega el evento `chatwoot:on-message`.
 * @returns {string | null} Id de la conversación si ese mensaje confirma que la consulta quedó registrada.
 */
export const conversacionRegistrada = (mensaje) => {
    const datos = /** @type {{ conversation_id?: number, content_attributes?: { datamaq_evento?: string } } | null} */ (mensaje);
    return datos?.content_attributes?.datamaq_evento === 'consulta_registrada' ? String(datos.conversation_id) : null;
};

/** Lo mismo que valida el servidor: avisar antes evita subir 10 MB para nada. */
const TIPOS_DE_ARCHIVO = ['image/jpeg', 'image/png', 'image/webp', 'application/pdf'];
const TAMANO_MAXIMO = 10 * 1024 * 1024;

/**
 * @param {{ type: string, size: number }} archivo
 * @returns {boolean}
 */
export const archivoAdmitido = (archivo) =>
    TIPOS_DE_ARCHIVO.includes(archivo.type) && archivo.size > 0 && archivo.size <= TAMANO_MAXIMO;

/**
 * Separa los enlaces de un texto para mostrarlos sin interpretar HTML.
 * @param {string} texto
 * @returns {{ texto: string, enlace: boolean }[]}
 */
export const partesConEnlaces = (texto) =>
    texto
        .split(/(https?:\/\/[^\s<>"]*[^\s<>".,;:!?)])/)
        .map((parte, i) => ({ texto: parte, enlace: i % 2 === 1 }))
        .filter((parte) => parte.texto);

/**
 * Cada cuánto preguntar por respuestas: seguido mientras se conversa y espaciado si no pasa nada.
 * @param {number} sinNovedadesMs Tiempo desde el último mensaje.
 * @returns {number}
 */
export const esperaEntreLecturas = (sinNovedadesMs) => {
    if (sinNovedadesMs < 60000) {
        return 2500;
    }
    return sinNovedadesMs < 600000 ? 8000 : 30000;
};
