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
 * @returns {Record<string, string>}
 */
export const armarAtributos = (pagina, campana, localidad) => {
    /** @type {Record<string, string>} */
    const atributos = { pagina_origen: pagina };
    if (campana) {
        atributos.utm_campaign = campana;
    }
    if (localidad) {
        atributos.localidad = localidad;
    }
    return atributos;
};
