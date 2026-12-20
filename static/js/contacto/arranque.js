// SPDX-License-Identifier: AGPL-3.0-or-later
import { getAttributionSource, getRawReferrer } from '../atribucion/arranque.js';
import { captureAndPersistCampaign } from '../whatsapp/arranque.js';
import { debug as logDebug, warn as logWarn, error as logError } from '../compartido/logger.js';
import { armarCorreo, clasificarCopia, correoDeHref, telefonoDeHref } from './dominio.js';
import { alClicEnCorreo, alClicEnTelefono, ensamblarCorreos, zonaDelEnlace } from './vista.js';

/**
 * @fileoverview Módulo de Telemetría para Contacto Directo (Email y Teléfono).
 * Captura clics en enlaces `mailto:` y `tel:`, así como eventos de copia al portapapeles
 * de los datos de contacto corporativo de DataMaq, garantizando atribución y alerta en tiempo real.
 */

/**
 * Timestamp del último evento de copia enviado para evitar ráfagas o duplicados.
 * @type {number}
 */
let lastCopyEventTime = 0;

/**
 * Cooldown mínimo entre eventos de copia idénticos (milisegundos).
 * @type {number}
 */
const COPY_DEBOUNCE_MS = 3000;

/**
 * Emite la baliza first-party y notifica a analítica ante una interacción con datos de contacto.
 *
 * @param {import('../types.js').DirectContactAction} action - Tipo de acción ('email_click', 'email_copy', 'phone_click', 'phone_copy').
 * @param {string} targetValue - Correo o teléfono objetivo.
 * @param {string} elementName - Identificador descriptivo del elemento en el DOM.
 * @returns {void}
 */
export function sendDirectContactTelemetry(action, targetValue, elementName, landingSlug = null, ctaElement = null) {
    const attribution = getAttributionSource();
    const consent = localStorage.getItem('userConsent') || 'pending';
    const campaignData = captureAndPersistCampaign();

    /** @type {import('../types.js').DirectContactPayload} */
    const payloadObj = {
        action,
        targetValue,
        pageLocation: window.location.href,
        trafficSource: attribution,
        element: elementName,
        cookieConsent: consent,
        utmSource: campaignData?.utmSource || null,
        utmMedium: campaignData?.utmMedium || null,
        utmCampaign: campaignData?.utmCampaign || null,
        gclid: campaignData?.gclid || null,
        gbraid: campaignData?.gbraid || null,
        wbraid: campaignData?.wbraid || null,
        rawReferrer: getRawReferrer(),
        landingSlug: landingSlug,
        ctaElement: ctaElement
    };

    // 1. GA4: Disparo nativo si hay consentimiento otorgado
    if (typeof window.gtag === 'function') {
        try {
            window.gtag('event', 'direct_contact', {
                contact_action: action,
                contact_target: targetValue,
                event_category: 'engagement',
                page_location: window.location.href,
                transport_type: 'beacon'
            });
        } catch (_) {}
    }

    if (window.dataLayer && typeof window.dataLayer.push === 'function') {
        try {
            window.dataLayer.push({
                event: 'direct_contact',
                contact_action: action,
                contact_target: targetValue
            });
        } catch (_) {}
    }

    // 2. Microsoft Clarity: Indexación personalizada para filtrar sesiones de alta intención
    if (typeof window.clarity === 'function') {
        try {
            window.clarity('set', 'lead_intent', action);
            window.clarity('set', 'traffic_source', attribution);
        } catch (_) {}
    }

    // 3. Telemetría First-Party: Envío directo a FastAPI backend -> Telegram & MySQL
    const payload = JSON.stringify(payloadObj);
    try {
        logDebug('[DirectContactTracker] Enviando payload', payloadObj);
        if (navigator.sendBeacon) {
            navigator.sendBeacon('/api/v1/events/direct-contact', new Blob([payload], { type: 'application/json' }));
        } else {
            fetch('/api/v1/events/direct-contact', {
                method: 'POST',
                body: payload,
                headers: { 'Content-Type': 'application/json' },
                keepalive: true,
            }).catch(() => {});
        }
    } catch (e) {
        logWarn('[DirectContactTracker] Error al enviar telemetría', e);
    }
}

/**
 * Inicializa la protección y ensamblado dinámico de correos en el DOM.
 * @returns {void}
 */
export function initEmailProtection() {
    try {
        ensamblarCorreos(armarCorreo);
    } catch (e) {
        logError('[EmailProtector] Error al inicializar protección de email:', e);
    }
}

/**
 * Inicializa los listeners de eventos para clics en mailto:, tel: y copias al portapapeles.
 * @returns {void}
 */
export function initDirectContactTracking() {
    try {
        // A. Interceptar clics en enlaces mailto:
        alClicEnCorreo((link) => {
            const email = correoDeHref(link.getAttribute('href') || '');
            const context = zonaDelEnlace(link, 'Enlace Mail');
            sendDirectContactTelemetry('email_click', email, context, link.getAttribute('data-landing'), link.getAttribute('data-cta'));
        });

        // B. Interceptar clics en enlaces tel:
        alClicEnTelefono((link) => {
            const phone = telefonoDeHref(link.getAttribute('href') || '');
            const context = zonaDelEnlace(link, 'Enlace Teléfono');
            sendDirectContactTelemetry('phone_click', phone, context, link.getAttribute('data-landing'), link.getAttribute('data-cta'));
        });

        // C. Interceptar copia de texto al portapapeles (email o teléfono de DataMaq)
        document.addEventListener('copy', () => {
            try {
                const selection = window.getSelection()?.toString().trim().toLowerCase();
                if (!selection) return;

                const now = Date.now();
                if (now - lastCopyEventTime < COPY_DEBOUNCE_MS) return;

                const copia = clasificarCopia(selection);
                if (copia) {
                    lastCopyEventTime = now;
                    sendDirectContactTelemetry(copia.accion, copia.valor, 'Selección y Copia de Texto');
                }
            } catch (_) {}
        });
    } catch (e) {
        logError('[DirectContactTracker] Fallo al inicializar tracking de contacto directo:', e);
    }
}
