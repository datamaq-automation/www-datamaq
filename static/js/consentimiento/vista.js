// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Banner de cookies en el documento.
 */

/**
 * Con el banner a la vista queda poca pantalla y el botón flotante caería sobre la acción principal.
 * Mientras esa acción se ve, el flotante cede el lugar (regla en Flotantes.css, solo en celular).
 * @param {number} altoBanner
 * @returns {void}
 */
const vigilarAccionPrincipal = (altoBanner) => {
    const accion = document.querySelector('main [data-cta], main .tw\\:btn-primary');
    if (!accion || typeof IntersectionObserver !== 'function') {
        return;
    }
    new IntersectionObserver(
        ([entrada]) => document.body.classList.toggle('accion-principal-a-la-vista', entrada.isIntersecting),
        { rootMargin: `0px 0px -${altoBanner}px 0px` },
    ).observe(accion);
};

/**
 * Muestra el banner y publica su alto real: los botones flotantes se apoyan sobre él, y ese alto
 * cambia con el ancho de la pantalla y el tamaño de letra.
 * @param {HTMLElement} banner
 * @returns {void}
 */
export const mostrarBanner = (banner) => {
    banner.classList.add('is-visible');
    document.body.classList.add('has-consent-banner');
    const publicarAlto = () => {
        document.body.style.setProperty('--cookie-banner-visible-height', `${banner.offsetHeight}px`);
    };
    publicarAlto();
    if (typeof ResizeObserver === 'function') {
        new ResizeObserver(publicarAlto).observe(banner);
    }
    vigilarAccionPrincipal(banner.offsetHeight);
};

/**
 * @param {HTMLElement} banner
 * @returns {void}
 */
export const ocultarBanner = (banner) => {
    banner.classList.remove('is-visible');
    document.body.classList.remove('has-consent-banner');
};
