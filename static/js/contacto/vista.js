// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Enlaces de contacto del documento.
 */

/**
 * Reconstituye las direcciones a partir de data-u y data-d, para que no estén en texto plano.
 *
 * @param {(usuario: string, dominio: string) => string} armar
 * @returns {void}
 */
export function ensamblarCorreos(armar) {
    /** @type {NodeListOf<HTMLAnchorElement>} */
    const protectedElements = document.querySelectorAll('.js-email-protect');
    protectedElements.forEach((el) => {
        const u = el.getAttribute('data-u');
        const d = el.getAttribute('data-d');
        if (u && d) {
            const email = armar(u, d);
            el.setAttribute('href', `mailto:${email}`);
            const displaySpan = el.querySelector('.js-email-display');
            if (displaySpan) {
                displaySpan.textContent = email;
            }
        }
    });
}

/**
 * Avisa los clics en los enlaces mailto:.
 *
 * @param {(link: HTMLAnchorElement) => void} alClic
 * @returns {void}
 */
export function alClicEnCorreo(alClic) {
    const links = /** @type {NodeListOf<HTMLAnchorElement>} */ (document.querySelectorAll('a[href^="mailto:"]'));
    links.forEach((link) => link.addEventListener('click', () => alClic(link)));
}

/**
 * Avisa los clics en los enlaces tel:.
 *
 * @param {(link: HTMLAnchorElement) => void} alClic
 * @returns {void}
 */
export function alClicEnTelefono(alClic) {
    const links = /** @type {NodeListOf<HTMLAnchorElement>} */ (document.querySelectorAll('a[href^="tel:"]'));
    links.forEach((link) => link.addEventListener('click', () => alClic(link)));
}

/**
 * @param {HTMLElement} link
 * @param {string} porDefecto
 * @returns {string} Zona de la página donde está el enlace.
 */
export const zonaDelEnlace = (link, porDefecto) =>
    link.closest('footer') ? 'Footer' : (link.closest('.c-contact') ? 'Página de Contacto' : porDefecto);
