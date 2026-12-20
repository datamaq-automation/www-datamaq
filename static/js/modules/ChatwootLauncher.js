// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Botón de chat de Chatwoot con carga a pedido (decisión 2026-12-20).
 * Antes del clic no se inyecta ningún script de Chatwoot ni se escribe cookie o storage,
 * por el consentimiento fail-closed (decisión 2026-10-25).
 */

import { captureAndPersistCampaign } from './WhatsAppDynamicMessage.js';
import { warn as logWarn } from '../compartido/logger.js';

/** @type {'inicial' | 'cargando' | 'listo'} */
let estado = 'inicial';

/**
 * Atributos de origen que se pasan al CRM al abrir el chat (mismos campos que FR-16).
 * @returns {Record<string, string>}
 */
const atributosDeOrigen = () => {
    /** @type {Record<string, string>} */
    const atributos = { pagina_origen: window.location.pathname };
    const campana = captureAndPersistCampaign()?.utmCampaign;
    if (campana) {
        atributos.utm_campaign = campana;
    }
    const localidad = document.querySelector('[data-localidad]')?.getAttribute('data-localidad');
    if (localidad) {
        atributos.localidad = localidad;
    }
    return atributos;
};

/**
 * Evento de medición: solo con consentimiento aceptado.
 * @returns {void}
 */
const registrarApertura = () => {
    if (window.localStorage.getItem('userConsent') !== 'accepted') {
        return;
    }
    if (typeof window.gtag === 'function') {
        window.gtag('event', 'chat_open', {
            event_category: 'engagement',
            page_location: window.location.href,
        });
    }
};

/**
 * Inyecta el SDK del servidor configurado y arranca el widget.
 * @param {string} baseUrl
 * @param {string} websiteToken
 * @returns {void}
 */
const cargarSdk = (baseUrl, websiteToken) => {
    const script = document.createElement('script');
    script.src = `${baseUrl}/packs/js/sdk.js`;
    script.async = true;
    script.onload = () => {
        window.chatwootSDK?.run({ websiteToken, baseUrl });
    };
    script.onerror = () => {
        estado = 'inicial';
        script.remove();
        logWarn('[ChatwootLauncher] No se pudo cargar el SDK del chat.');
    };
    document.head.appendChild(script);
};

/**
 * Abre el chat; la primera vez carga el SDK y abre el widget cuando está listo.
 * @param {string} baseUrl
 * @param {string} websiteToken
 * @returns {void}
 */
const abrirChat = (baseUrl, websiteToken) => {
    if (estado === 'cargando') {
        return;
    }
    registrarApertura();
    if (estado === 'listo') {
        window.$chatwoot?.toggle('open');
        return;
    }
    estado = 'cargando';
    window.addEventListener('chatwoot:ready', () => {
        estado = 'listo';
        window.$chatwoot?.setCustomAttributes(atributosDeOrigen());
        window.$chatwoot?.toggle('open');
    }, { once: true });
    cargarSdk(baseUrl, websiteToken);
};

/**
 * Conecta el botón de chat, si la página lo tiene (solo con Chatwoot configurado).
 * @returns {void}
 */
export function initChatwootLauncher() {
    const boton = /** @type {HTMLElement | null} */ (document.querySelector('[data-component="chatwoot-launcher"]'));
    const baseUrl = boton?.dataset.chatwootBaseUrl;
    const websiteToken = boton?.dataset.chatwootToken;
    if (!boton || !baseUrl || !websiteToken) {
        return;
    }
    boton.addEventListener('click', () => abrirChat(baseUrl, websiteToken));
}
