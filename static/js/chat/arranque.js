// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Botón de chat de Chatwoot con carga a pedido (decisión 2026-12-20).
 * Antes del clic no se inyecta ningún script de Chatwoot ni se escribe cookie o storage,
 * por el consentimiento fail-closed (decisión 2026-10-25).
 */

import { captureAndPersistCampaign } from '../whatsapp/arranque.js';
import { warn as logWarn } from '../compartido/logger.js';
import { armarAtributos } from './dominio.js';
import { botonDeChat, cargarSdk, localidadDeLaPagina } from './vista.js';

/** @type {'inicial' | 'cargando' | 'listo'} */
let estado = 'inicial';

/**
 * @returns {Record<string, string>}
 */
const atributosDeOrigen = () =>
    armarAtributos(window.location.pathname, captureAndPersistCampaign()?.utmCampaign, localidadDeLaPagina());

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
 * Abre el chat; la primera vez carga el SDK y abre el widget cuando está listo.
 * @param {string} baseUrl
 * @param {string} websiteToken
 * @returns {void}
 */
const abrirChat = (baseUrl, websiteToken) => {
    if (estado === 'cargando') {
        return;
    }
    if (estado === 'listo') {
        // Con la burbuja del SDK oculta, este botón también cierra: no se mide como apertura.
        window.$chatwoot?.toggle('toggle');
        return;
    }
    registrarApertura();
    estado = 'cargando';
    window.addEventListener('chatwoot:ready', () => {
        estado = 'listo';
        window.$chatwoot?.setCustomAttributes(atributosDeOrigen());
        window.$chatwoot?.toggle('open');
    }, { once: true });
    cargarSdk(baseUrl, websiteToken, () => {
        estado = 'inicial';
        logWarn('[ChatwootLauncher] No se pudo cargar el SDK del chat.');
    });
};

/**
 * Conecta el botón de chat, si la página lo tiene (solo con Chatwoot configurado).
 * @returns {void}
 */
export function initChatwootLauncher() {
    const boton = botonDeChat();
    const baseUrl = boton?.dataset.chatwootBaseUrl;
    const websiteToken = boton?.dataset.chatwootToken;
    if (!boton || !baseUrl || !websiteToken) {
        return;
    }
    boton.addEventListener('click', () => abrirChat(baseUrl, websiteToken));
}
