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
