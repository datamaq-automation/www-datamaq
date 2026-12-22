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
    // La burbuja flotante del SDK quedaría sobre el FAB de WhatsApp: el único botón es el propio.
    // Debe fijarse antes de run(), que es cuando el SDK lee los ajustes (sdk.js, runSDK).
    window.chatwootSettings = { hideMessageBubble: true, position: 'right', type: 'standard' };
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

/**
 * En modo chat, el texto que nombraba a WhatsApp pasa a nombrar el chat. Los demás botones quedan igual.
 * @param {HTMLElement} enlace
 * @param {string} texto
 * @returns {void}
 */
export const rotularComoChat = (enlace, texto) => {
    if (!/whatsapp/i.test(enlace.textContent || '')) {
        return;
    }
    const plantilla = /** @type {HTMLTemplateElement | null} */ (document.querySelector('template[data-chat-cta-icono]'));
    const icono = plantilla ? [plantilla.content.cloneNode(true)] : [];
    enlace.replaceChildren(...icono, document.createTextNode(` ${texto}`));
};
