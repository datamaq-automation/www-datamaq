// SPDX-License-Identifier: AGPL-3.0-or-later
import { initCookieManager, revokeConsent } from './consentimiento/arranque.js';
import { loadThirdPartyScripts } from './medicion/arranque.js';
import { FormManager } from './formularios/arranque.js';
import { getAttributionSource, getRawReferrer } from './atribucion/arranque.js';
import { captureAndPersistCampaign, updateWhatsAppLinks } from './whatsapp/arranque.js';
import { initDirectContactTracking, initEmailProtection } from './contacto/arranque.js';
import { initMenuCelular } from './navegacion/arranque.js';
import { initFlotantes } from './navegacion/flotantes.js';
import { initChatbotWidget } from './chatbot/arranque.js';
import { initChatwootLauncher } from './chat/arranque.js';
import * as logger from './compartido/logger.js';

/**
 * @fileoverview Punto de entrada principal y orquestador del frontend de DataMaq.
 * Coordina la inicialización de cookies, tracking analítico, formulario de contacto,
 * telemetría de contacto directo, atribución SEM y enlaces de WhatsApp.
 */

/**
 * Configuración global de la aplicación cliente.
 * @type {import('./types.js').AppConfig}
 */
export const APP_CONFIG = {
    apiUrl: window.APP_CONFIG?.contactApiUrl || '',
};

document.addEventListener("DOMContentLoaded", () => {
    // 0. Actualización dinámica de enlaces de WhatsApp según campañas SEM (UTMs)
    try {
        updateWhatsAppLinks();
    } catch (e) {
        logger.error("[App] Fallo al actualizar enlaces dinámicos de WhatsApp:", e);
    }

    // 0b. Menú de navegación en celular
    try {
        initMenuCelular();
    } catch (e) {
        logger.error("[App] Fallo al inicializar el menú:", e);
    }

    // 0c. Botón flotante
    try {
        initFlotantes();
    } catch (e) {
        logger.error("[App] Fallo al inicializar el botón flotante:", e);
    }

    // 1. Cookies y consentimiento (Fail-closed)
    try {
        initCookieManager(
            document.getElementById('cookie-banner'),
            document.getElementById('accept-cookies'),
            document.getElementById('reject-cookies'),
            loadThirdPartyScripts
        );
    } catch (e) {
        logger.error("[App] Fallo crítico al inicializar CookieManager:", e);
    }

    // 1b. Revocación de consentimiento desde el footer
    try {
        const manageConsentBtn = document.getElementById('manage-consent');
        if (manageConsentBtn) {
            manageConsentBtn.addEventListener('click', revokeConsent);
        }
    } catch (e) {
        logger.error("[App] Fallo al enlazar la revocación de consentimiento:", e);
    }

    // 2. Contact Form Manager (Multi-paso y Single-step)
    try {
        /** @type {NodeListOf<HTMLFormElement>} */
        const contactForms = document.querySelectorAll('.c-contact form, form[data-component="contact-form"]');
        contactForms.forEach((form) => {
            if (APP_CONFIG.apiUrl) {
                new FormManager(form, APP_CONFIG.apiUrl);
            }
        });
    } catch (e) {
        logger.error("[App] Fallo crítico al inicializar FormManager:", e);
    }

    // 2b. Enriquecimiento de sesión en Microsoft Clarity para landings técnicas
    if (typeof window.clarity === 'function') {
        try {
            if (window.location.pathname.includes('/landing/calidad-energia')) {
                window.clarity('set', 'landing_viewed', 'calidad_energia');
                window.clarity('set', 'service_viewed', 'calidad_energia');
            } else if (window.location.pathname.includes('/landing/telemetria-industrial')) {
                window.clarity('set', 'landing_viewed', 'telemetria_industrial');
                window.clarity('set', 'service_viewed', 'telemetria_industrial');
            }
        } catch (_) {}
    }

    // 3a. Protección anti-scraping de correos electrónicos
    try {
        initEmailProtection();
    } catch (e) {
        logger.error("[App] Fallo al inicializar EmailProtector:", e);
    }

    // 3b. Telemetría de Contacto Directo (clics en mailto:, tel: y copias de email/teléfono)
    try {
        initDirectContactTracking();
    } catch (e) {
        logger.error("[App] Fallo crítico al inicializar DirectContactTracker:", e);
    }

    // 3c. Widget Chatbot Determinístico (solo activo cuando CHATBOT_MODO_ASISTIDO=true)
    try {
        initChatbotWidget(APP_CONFIG.apiUrl);
    } catch (e) {
        logger.error("[App] Fallo al inicializar ChatbotWidget:", e);
    }

    // 3d. Botón de chat de Chatwoot (solo si está configurado; no carga nada hasta el clic)
    try {
        initChatwootLauncher(medirClicWhatsApp);
    } catch (e) {
        logger.error("[App] Fallo al inicializar ChatwootLauncher:", e);
    }

    // 3e. Asistente propio (ASISTENTE_HABILITADO): su código se descarga solo si la página lo tiene.
    if (document.querySelector('[data-component="asistente-fab"]')) {
        import('./asistente/arranque.js')
            .then(({ initAsistenteWidget }) => initAsistenteWidget())
            .catch((e) => logger.error("[App] Fallo al inicializar AsistenteWidget:", e));
    }

    // 4. Tracking & Notificaciones WhatsApp (GA4, Google Ads y Notificación Backend a Telegram)
    try {
        /** @type {NodeListOf<HTMLAnchorElement>} */
        const whatsappElements = document.querySelectorAll('a[href*="wa.me"], a.c-whatsapp-fab');
        whatsappElements.forEach((el) => {
            el.addEventListener('click', (evento) => {
                // En modo chat el clic abre el chat (preventDefault): no es un clic a WhatsApp.
                if (!evento.defaultPrevented) medirClicWhatsApp(el);
            });
        });
    } catch (e) {
        logger.error("[App] Fallo crítico al inicializar tracking WhatsApp:", e);
    }

    // El footer llega abierto desde el servidor; en móvil se pliega a acordeón.
    collapseFooterNavOnMobile();

    // 6. Sincronización de accesibilidad ARIA en acordeones de FAQs (ISO 9241-210 / WCAG 2.1 AA)
    initFaqAccordions();
});

/**
 * Cierra los grupos de navegación del footer solo en pantallas angostas (menos de 576 px).
 */
export function collapseFooterNavOnMobile() {
    if (!window.matchMedia('(max-width: 575.98px)').matches) return;
    document.querySelectorAll('details.c-home-footer__nav-group').forEach((details) => {
        details.removeAttribute('open');
    });
}

/**
 * Inicializa y sincroniza dinámicamente el estado aria-expanded en acordeones y FAQs.
 */
export function initFaqAccordions() {
    try {
        /** @type {NodeListOf<HTMLDetailsElement>} */
        const detailsList = document.querySelectorAll('details');
        detailsList.forEach((details) => {
            const summary = details.querySelector('summary');
            if (!summary) return;

            summary.setAttribute('aria-expanded', details.hasAttribute('open') ? 'true' : 'false');
            details.addEventListener('toggle', () => {
                summary.setAttribute('aria-expanded', details.open ? 'true' : 'false');
            });
        });
    } catch (e) {
        logger.error("[App] Fallo al inicializar acordeones FAQ accesibles:", e);
    }
}

/**
 * Mide un clic que termina en WhatsApp: GA4, dataLayer, Clarity, Ads y aviso al backend.
 * @param {HTMLElement} el
 * @returns {void}
 */
export function medirClicWhatsApp(el) {
    // Evento propio de la landing (antes un onclick en la plantilla): sale antes que whatsapp_click.
    const eventoPropio = el.getAttribute('data-evento');
    if (eventoPropio && typeof window.gtag === 'function') {
        window.gtag('event', eventoPropio, {
            event_category: 'lead',
            event_label: el.getAttribute('data-evento-etiqueta') || ''
        });
    }

        // Determinar el botón / elemento específico presionado
        // Prioridad: data-cta > CSS classes > aria-label > default
        let elementName = 'Botón WhatsApp';
        const ctaAttr = el.getAttribute('data-cta');
        const landingAttr = el.getAttribute('data-landing');

        if (ctaAttr) {
            // data-cta presente: usar con landing si está disponible
            elementName = ctaAttr.charAt(0).toUpperCase() + ctaAttr.slice(1); // Capitalizar
            if (landingAttr) {
                elementName += ` (${landingAttr.replace(/-/g, ' ').replace(/\b\w/g, l => l.toUpperCase())})`;
            }
        } else if (el.classList.contains('c-whatsapp-fab') || el.closest('.c-whatsapp-fab')) {
            elementName = 'Botón Flotante (FAB)';
        } else if (el.closest('.c-hero') || el.closest('.hero') || el.closest('[data-section="hero"]')) {
            elementName = 'Hero CTA (Portada / Encabezado)';
        } else if (el.closest('.c-contact') || window.location.pathname.includes('/contact')) {
            elementName = 'Página de Contacto';
        } else if (el.closest('footer')) {
            elementName = 'Footer';
        } else if (el.getAttribute('aria-label')) {
            elementName = el.getAttribute('aria-label') || 'Botón WhatsApp';
        }

        // GA4: Disparo nativo de evento de interacción
        if (typeof window.gtag === 'function') {
            window.gtag('event', 'whatsapp_click', {
                event_category: 'engagement',
                event_label: elementName,
                page_location: window.location.href,
                transport_type: 'beacon'
            });
        }

        if (window.dataLayer && typeof window.dataLayer.push === 'function') {
            window.dataLayer.push({
                event: 'whatsapp_click'
            });
        }

        // Microsoft Clarity: Indexación personalizada para filtrar sesiones de alta intención
        if (typeof window.clarity === 'function') {
            try {
                window.clarity('set', 'lead_intent', 'whatsapp_click');
            } catch (_) {}
        }

        // Google Ads: conversión de WhatsApp
        if (window.APP_CONFIG?.googleAdsWhatsappConversionId
            && window.APP_CONFIG.googleAdsWhatsappConversionId !== "None"
            && typeof window.gtag === 'function') {
            window.gtag('event', 'conversion', {
                send_to: window.APP_CONFIG.googleAdsWhatsappConversionId
            });
        }

        // Notificación instantánea a Backend / Telegram con Atribución y Consentimiento
        const attribution = getAttributionSource();
        const consent = localStorage.getItem('userConsent') || 'pending';
        const campaignData = captureAndPersistCampaign();
        const landingSlug = el.getAttribute('data-landing');
        const ctaElementAttr = el.getAttribute('data-cta');

        /** @type {import('./types.js').WhatsAppClickPayload} */
        const payloadObj = {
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
            ctaElement: ctaElementAttr
        };
        const payload = JSON.stringify(payloadObj);

        if (navigator.sendBeacon) {
            navigator.sendBeacon('/api/v1/events/whatsapp-click', new Blob([payload], { type: 'application/json' }));
        } else {
            fetch('/api/v1/events/whatsapp-click', {
                method: 'POST',
                body: payload,
                headers: { 'Content-Type': 'application/json' },
                keepalive: true
            }).catch(() => {});
        }
}
