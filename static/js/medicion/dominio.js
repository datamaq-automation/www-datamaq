// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Medición de terceros: decisiones puras, sin DOM.
 */

/**
 * Hostnames de desarrollo local. Un sitio servido desde aquí no debe enviar tráfico a GA4, Ads o Clarity.
 * @type {readonly string[]}
 */
const HOSTNAMES_LOCALES = Object.freeze(['localhost', '127.0.0.1']);

/**
 * Indica si el hostname corresponde a un entorno de desarrollo local.
 * @param {string} hostname - Valor de `location.hostname`.
 * @returns {boolean} Verdadero si es localhost o 127.0.0.1.
 */
export const esEntornoLocal = (hostname) => HOSTNAMES_LOCALES.includes(hostname);

/**
 * Indica si el dataLayer ya tiene un `gtag('consent', 'default', …)`.
 * Las entradas de `gtag()` son objetos `arguments` (no arrays): se leen por índice.
 * @param {ArrayLike<unknown>} dataLayer - Cola global de gtag.
 * @returns {boolean} Verdadero si algún comando previo fijó el consentimiento por defecto.
 */
export const hayConsentDefault = (dataLayer) => Array.prototype.some.call(dataLayer, (entrada) => {
    const comando = /** @type {{0?: unknown, 1?: unknown} | null} */ (entrada);
    return typeof comando === 'object' && comando !== null && comando[0] === 'consent' && comando[1] === 'default';
});
