// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Consentimiento de cookies: decisión pura, fail-closed.
 */

/**
 * Qué hacer al abrir una página según la decisión guardada.
 *
 * @param {string | null} consent - Valor de `userConsent` en localStorage.
 * @returns {'cargar' | 'preguntar' | 'nada'}
 */
export const accionAlIniciar = (consent) => {
    if (consent === 'accepted') {
        return 'cargar';
    }
    return consent === null ? 'preguntar' : 'nada';
};
