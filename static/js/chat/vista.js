// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Chat de Chatwoot: botón e inyección del SDK.
 */

/**
 * Inyecta el SDK del servidor configurado y arranca el widget.
 * @param {string} baseUrl
 * @param {string} websiteToken
 * @param {() => void} alFallar
 * @returns {void}
 */
export const cargarSdk = (baseUrl, websiteToken, alFallar) => {
    const script = document.createElement('script');
    script.src = `${baseUrl}/packs/js/sdk.js`;
    script.async = true;
    script.onload = () => {
        window.chatwootSDK?.run({ websiteToken, baseUrl });
    };
    script.onerror = () => {
        script.remove();
        alFallar();
    };
    document.head.appendChild(script);
};

/**
 * @returns {HTMLElement | null} El botón de chat, si la página lo tiene.
 */
export const botonDeChat = () => /** @type {HTMLElement | null} */ (document.querySelector('[data-component="chatwoot-launcher"]'));

/**
 * @returns {string | null | undefined} Localidad declarada por la página.
 */
export const localidadDeLaPagina = () => document.querySelector('[data-localidad]')?.getAttribute('data-localidad');
