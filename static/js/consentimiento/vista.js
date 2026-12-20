// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Banner de cookies en el documento.
 */

/**
 * @param {HTMLElement} banner
 * @returns {void}
 */
export const mostrarBanner = (banner) => {
    banner.classList.add('is-visible');
    document.body.classList.add('has-consent-banner');
};

/**
 * @param {HTMLElement} banner
 * @returns {void}
 */
export const ocultarBanner = (banner) => {
    banner.classList.remove('is-visible');
    document.body.classList.remove('has-consent-banner');
};
