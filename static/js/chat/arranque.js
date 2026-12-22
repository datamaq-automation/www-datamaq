// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Botón de chat de Chatwoot con carga a pedido (decisión 2026-12-20).
 * Antes del clic no se inyecta ningún script de Chatwoot ni se escribe cookie o storage,
 * por el consentimiento fail-closed (decisión 2026-10-25).
 */

import { buildDynamicWhatsAppMessage, captureAndPersistCampaign } from '../whatsapp/arranque.js';
import { warn as logWarn } from '../compartido/logger.js';
import { armarAtributos, conversacionRegistrada, lineaDeLaPagina } from './dominio.js';
import { botonDeChat, cargarSdk, localidadDeLaPagina, rotularComoChat } from './vista.js';

/** Si el widget no quedó listo en este plazo, en modo chat se va a WhatsApp. */
const PLAZO_CARGA_MS = 8000;

/** @type {'inicial' | 'cargando' | 'listo' | 'fallido'} */
let estado = 'inicial';

/**
 * @returns {Record<string, string>}
 */
const atributosDeOrigen = () =>
    armarAtributos(
        window.location.pathname,
        captureAndPersistCampaign()?.utmCampaign,
        localidadDeLaPagina(),
        lineaDeLaPagina(botonDeChat()?.dataset.chatLineas || '{}', window.location.pathname),
    );

/**
 * Evento de medición: solo con consentimiento aceptado.
 * @param {string} nombre
 * @returns {boolean} Si se envió.
 */
const medir = (nombre) => {
    if (window.localStorage.getItem('userConsent') !== 'accepted' || typeof window.gtag !== 'function') {
        return false;
    }
    window.gtag('event', nombre, {
        event_category: 'engagement',
        page_location: window.location.href,
    });
    return true;
};

/**
 * El bot marca el mensaje con el que confirma el registro: se mide una vez por conversación.
 * @param {Event} evento
 * @returns {void}
 */
const alRecibirMensaje = (evento) => {
    const conversacion = conversacionRegistrada(/** @type {CustomEvent} */ (evento).detail);
    if (!conversacion || window.localStorage.getItem('userConsent') !== 'accepted') {
        return;
    }
    const clave = `dm_chat_registrado_${conversacion}`;
    if (!window.sessionStorage.getItem(clave) && medir('chat_lead_registrado')) {
        window.sessionStorage.setItem(clave, '1');
    }
};

/**
 * Abre el chat; la primera vez carga el SDK y abre el widget cuando está listo.
 * @param {HTMLElement} boton
 * @param {'open' | 'toggle'} accion Qué hacer si ya está cargado.
 * @param {(() => void) | null} alFallar Salida a WhatsApp; sin ella (modo whatsapp) solo se reintenta luego.
 * @returns {void}
 */
const abrirChat = (boton, accion, alFallar) => {
    const { chatwootBaseUrl: baseUrl = '', chatwootToken: websiteToken = '' } = boton.dataset;
    if (estado === 'cargando') {
        return;
    }
    if (estado === 'fallido') {
        alFallar?.();
        return;
    }
    if (estado === 'listo') {
        // Con la burbuja del SDK oculta, el botón flotante también cierra: no se mide como apertura.
        window.$chatwoot?.toggle(accion);
        return;
    }
    medir('chat_open');
    estado = 'cargando';
    const fallar = () => {
        clearTimeout(plazo);
        estado = alFallar ? 'fallido' : 'inicial';
        logWarn('[ChatwootLauncher] No se pudo cargar el chat.');
        alFallar?.();
    };
    const plazo = alFallar ? setTimeout(fallar, PLAZO_CARGA_MS) : undefined;
    window.addEventListener('chatwoot:on-message', alRecibirMensaje);
    window.addEventListener('chatwoot:ready', () => {
        if (estado !== 'cargando') {
            return; // Llegó tarde: la persona ya fue a WhatsApp.
        }
        clearTimeout(plazo);
        estado = 'listo';
        // Atributos de la conversación (no del contacto): son los que recibe el bot.
        window.$chatwoot?.setConversationCustomAttributes(atributosDeOrigen());
        window.$chatwoot?.toggle('open');
    }, { once: true });
    cargarSdk(baseUrl, websiteToken, fallar);
};

/**
 * Modo chat: cada enlace de WhatsApp del sitio abre el chat; si no carga, sigue a WhatsApp.
 * @param {HTMLElement} boton
 * @param {(origen: HTMLElement) => void} alIrAWhatsApp
 * @returns {void}
 */
const reemplazarEnlaces = (boton, alIrAWhatsApp) => {
    const telefono = boton.dataset.whatsappPhone;
    /** @type {NodeListOf<HTMLAnchorElement>} */
    const enlaces = document.querySelectorAll(`a[href*="wa.me/${telefono}"]:not([data-canal="whatsapp"])`);
    enlaces.forEach((enlace) => {
        rotularComoChat(enlace, boton.dataset.ctaTexto || '');
        // La medición propia del enlace (onclick) es de WhatsApp: solo corre si termina en WhatsApp.
        const medicionPropia = enlace.onclick;
        enlace.onclick = null;
        enlace.addEventListener('click', (evento) => {
            if (estado === 'fallido') {
                medicionPropia?.call(enlace, evento);
                return;
            }
            evento.preventDefault();
            abrirChat(boton, 'open', () => {
                medicionPropia?.call(enlace, evento);
                alIrAWhatsApp(enlace);
                // Misma pestaña: abrir una nueva después de esperar la bloquearía el navegador.
                window.location.assign(enlace.href);
            });
        });
    });
};

/**
 * Conecta el botón de chat, si la página lo tiene (solo con Chatwoot configurado).
 * @param {(origen: HTMLElement) => void} [alIrAWhatsApp] Medición del clic cuando el chat cae a WhatsApp.
 * @returns {void}
 */
export function initChatwootLauncher(alIrAWhatsApp = () => {}) {
    const boton = botonDeChat();
    if (!boton?.dataset.chatwootBaseUrl || !boton.dataset.chatwootToken) {
        return;
    }
    const modoChat = boton.dataset.ctaCanal === 'chat';
    const irAWhatsApp = () => {
        alIrAWhatsApp(boton);
        const texto = encodeURIComponent(buildDynamicWhatsAppMessage());
        window.location.assign(`https://wa.me/${boton.dataset.whatsappPhone}?text=${texto}`);
    };
    boton.addEventListener('click', () => abrirChat(boton, 'toggle', modoChat ? irAWhatsApp : null));
    if (modoChat) {
        reemplazarEnlaces(boton, alIrAWhatsApp);
    }
}
