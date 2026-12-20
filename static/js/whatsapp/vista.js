// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Enlaces de WhatsApp presentes en el DOM.
 */

/**
 * Con campaña, todos los enlaces llevan el mensaje de atribución. Sin campaña, cada enlace conserva
 * el mensaje propio de su página y solo recibe el predeterminado el que no trae texto.
 *
 * @param {string} targetUrl
 * @param {boolean} hayCampana
 * @returns {void}
 */
export function aplicarAEnlaces(targetUrl, hayCampana) {
    /** @type {NodeListOf<HTMLAnchorElement>} */
    const whatsappElements = document.querySelectorAll('a[href*="wa.me"], a.c-whatsapp-fab');
    whatsappElements.forEach((el) => {
        const tieneMensajePropio = /[?&]text=[^&#]/.test(el.getAttribute('href') || '');
        if (hayCampana || !tieneMensajePropio) {
            el.setAttribute('href', targetUrl);
        }
    });
}
