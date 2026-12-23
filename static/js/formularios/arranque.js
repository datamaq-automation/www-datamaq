// SPDX-License-Identifier: AGPL-3.0-or-later
import { getAttributionSource } from '../atribucion/arranque.js';
import { captureAndPersistCampaign } from '../whatsapp/arranque.js';
import { error as logError, info as logInfo } from '../compartido/logger.js';
import { armarPayload, generarClaveEnvio, validarCampos } from './dominio.js';
import {
    enfocarParaAnunciar,
    lectorDeCampos,
    leerCampos,
    leerCaptcha,
    leerCamposPropios,
    leerZonaElegida,
    pintarError,
    pintarErroresDeCampos,
    pintarExito,
    pintarPaso,
    reiniciarAntiBot,
} from './vista.js';

/**
 * @fileoverview Gestión del formulario multi-paso de contacto comercial y cotización de DataMaq.
 * Soporta navegación bidireccional (avanzar, retroceder, clics en stepper),
 * sincronización de barra de progreso y envío resiliente de leads con tipado estricto.
 */

/**
 * Decisión guardada por el banner de cookies. Si no se puede leer, cuenta como sin decidir.
 * @returns {string}
 */
function leerConsentimiento() {
    try {
        return localStorage.getItem('userConsent') || 'pending';
    } catch (_) {
        return 'pending';
    }
}

/**
 * Notifica la conversión a analítica; solo se llama tras una respuesta satisfactoria.
 *
 * @param {HTMLFormElement} form
 * @returns {void}
 */
function notificarConversion(form) {
    // GA4: evento de conversión nativo (solo si hay consentimiento de cookies)
    if (typeof window.gtag === 'function') {
        window.gtag('event', 'generate_lead', {
            event_category: 'lead',
            lead_source: 'formulario_contacto',
            transport_type: 'beacon'
        });
    }

    // GA4: evento propio de la landing (data-lead-event), además de generate_lead y solo
    // con respuesta correcta. Un onsubmit en la plantilla no sirve: el botón queda
    // deshabilitado al enviar y el evento submit del formulario no se produce.
    const leadEvent = form.dataset.leadEvent;
    if (leadEvent && typeof window.gtag === 'function') {
        window.gtag('event', leadEvent, {
            event_category: 'lead',
            event_label: form.dataset.leadEventLabel || '',
            transport_type: 'beacon'
        });
    }

    if (window.dataLayer && typeof window.dataLayer.push === 'function') {
        window.dataLayer.push({
            event: 'generate_lead',
            lead_source: 'formulario_contacto'
        });
    }

    // Microsoft Clarity: Indexación personalizada para filtrar sesiones de alta intención
    if (typeof window.clarity === 'function') {
        try {
            window.clarity('set', 'lead_intent', 'form_submit');
            window.clarity('set', 'lead_status', 'submitted');
        } catch (_) {}
    }

    // Google Ads: evento de conversión (requiere GOOGLE_ADS_CONVERSION_ID en consola)
    if (window.APP_CONFIG?.googleAdsConversionId
        && window.APP_CONFIG.googleAdsConversionId !== "None"
        && typeof window.gtag === 'function') {
        window.gtag('event', 'conversion', {
            send_to: window.APP_CONFIG.googleAdsConversionId
        });
    }
}

export class FormManager {
    /**
     * @param {HTMLFormElement} formElement - Elemento del formulario de contacto.
     * @param {string} apiUrl - URL del endpoint backend para el envío de leads.
     */
    constructor(formElement, apiUrl) {
        /** @type {HTMLFormElement} */
        this.form = formElement;
        /** @type {string} */
        this.apiUrl = apiUrl;
        /**
         * Clave de envío: una por instancia del formulario, reutilizada en todos los reintentos
         * para que el servidor deduplique (decisión 2026-11-23).
         * @type {string}
         */
        this.submissionKey = generarClaveEnvio();
        /** @type {HTMLElement | Document} */
        this.container = this.form.closest('.c-contact') || document;
        
        /** @type {HTMLElement[]} */
        this.steps = Array.from(this.form.querySelectorAll('.c-contact__step-panel'));
        /** @type {HTMLElement[]} */
        this.stepperItems = Array.from(this.container.querySelectorAll('.c-contact__stepper-item'));
        /** @type {HTMLElement[]} */
        this.stepperTriggers = Array.from(this.container.querySelectorAll('.c-contact__stepper-trigger'));
        /** @type {HTMLElement | null} */
        this.progressFill = this.container.querySelector('.c-contact__progress-fill');
        /** @type {HTMLElement | null} */
        this.progressText = this.container.querySelector('.c-contact__progress-text');
        /** @type {HTMLElement | null} */
        this.progressBar = this.container.querySelector('.c-contact__progress');
        
        /** @type {HTMLButtonElement | null} */
        this.nextBtn = this.form.querySelector('.c-contact__btn--next') || this.form.querySelector('.c-contact__actions button:last-child');
        /** @type {HTMLButtonElement | null} */
        this.prevBtn = this.form.querySelector('.c-contact__btn--prev');
        
        /** @type {number} */
        this.currentStep = 0;
        /** @type {number} */
        this.maxReachedStep = 0;
        /** @type {string} */
        this.finalCtaText = 'Solicitar Diagnóstico y Cotización';

        this.init();
    }

    /**
     * Inicializa los listeners de eventos y el estado visual inicial del formulario.
     * @returns {void}
     */
    init() {
        if (this.nextBtn) {
            this.nextBtn.addEventListener('click', () => this.handleNextOrSubmit());
        }

        if (this.prevBtn) {
            this.prevBtn.addEventListener('click', () => this.handlePrev());
        }

        // El envío va por fetch. Sin esto, si la validación lo frena, el navegador recargaría la página.
        this.form.addEventListener('submit', (evento) => evento.preventDefault());

        // Habilitar clics en los indicadores del stepper (eliminación de Dead Clicks)
        this.stepperTriggers.forEach((trigger, idx) => {
            trigger.addEventListener('click', () => this.handleStepperClick(idx));
        });

        // Asegurar estado visual inicial consistente
        this.showStep(0);
    }

    /**
     * Maneja el avance al siguiente paso o el envío final del formulario si está en el último paso.
     * @returns {void}
     */
    handleNextOrSubmit() {
        if (this.currentStep < this.steps.length - 1) {
            this.irAPaso(this.currentStep + 1);
        } else if (this.validar()) {
            this.submitForm();
        }
    }

    /**
     * Maneja el retroceso al paso anterior.
     * @returns {void}
     */
    handlePrev() {
        if (this.currentStep > 0) {
            this.irAPaso(this.currentStep - 1);
        }
    }

    /**
     * Permite la navegación directa por clics en los nodos del stepper.
     * @param {number} index - Índice del paso objetivo.
     * @returns {void}
     */
    handleStepperClick(index) {
        // Permitir saltar a pasos previos ya visitados o al siguiente inmediato
        if (index <= this.maxReachedStep + 1) {
            this.irAPaso(index);
        }
    }

    /**
     * Cambia de paso por pedido de la persona y anuncia el nuevo llevando el foco a su título.
     * @param {number} index
     * @returns {void}
     */
    irAPaso(index) {
        this.showStep(index);
        enfocarParaAnunciar(this.steps[index]?.querySelector('.c-contact__step-title') ?? null);
    }

    /**
     * Marca lo que falta y muestra el paso donde está el primer error.
     * @returns {boolean} Si se puede enviar.
     */
    validar() {
        const campos = leerCampos(this.form);
        const errores = validarCampos(campos);
        const paso = errores.length ? this.steps.findIndex((s) => s.contains(errores[0].campo.elemento)) : -1;
        if (paso >= 0 && paso !== this.currentStep) {
            this.showStep(paso);
        }
        pintarErroresDeCampos(campos, errores);
        return errores.length === 0;
    }

    /**
     * Muestra el paso especificado y sincroniza clases de accesibilidad y barra de progreso.
     * @param {number} index - Índice del paso a visualizar.
     * @returns {void}
     */
    showStep(index) {
        if (index < 0 || index >= this.steps.length) return;

        this.maxReachedStep = Math.max(this.maxReachedStep, index);

        pintarPaso(this, index);

        this.currentStep = index;
    }

    /**
     * Recolecta y estructura los datos de todos los campos del formulario multi-paso,
     * combinándolos con la información de atribución y campañas publicitarias.
     *
     * @returns {import('../types.js').ContactSubmitPayload} Payload validado listo para enviar a la API.
     */
    collectData() {
        const getVal = lectorDeCampos(this.form);
        const campaignData = captureAndPersistCampaign();
        return armarPayload(getVal, {
            campaignData,
            captchaToken: leerCaptcha(this.form, getVal),
            zonaElegida: leerZonaElegida(this.form),
            camposPropios: leerCamposPropios(this.form),
            dataset: this.form.dataset,
            createdAt: new Date().toISOString(),
            pageLocation: window.location.href,
            trafficSource: getAttributionSource(),
            submissionKey: this.submissionKey,
            cookieConsent: leerConsentimiento()
        });
    }

    /**
     * Envía de forma asíncrona los datos del lead al backend mediante fetch POST.
     * Notifica conversiones a GA4 y Google Ads tras una respuesta satisfactoria.
     *
     * @returns {Promise<void>}
     */
    async submitForm() {
        const payload = this.collectData();

        const submitBtn = this.nextBtn;
        const originalBtnText = submitBtn ? submitBtn.textContent : this.finalCtaText;

        try {
            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.textContent = 'Enviando...';
            }
            if (this.prevBtn) {
                this.prevBtn.disabled = true;
            }

            const response = await fetch(this.apiUrl, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (response.ok) {
                logInfo('[FormManager] Formulario enviado con éxito.');
                pintarExito(this.form);
                notificarConversion(this.form);
            } else {
                throw new Error(`Error del servidor: ${response.status}`);
            }
        } catch (error) {
            logError('[FormManager] Error al enviar formulario:', error);
            reiniciarAntiBot(this.form);
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.textContent = originalBtnText;
            }
            if (this.prevBtn) {
                this.prevBtn.disabled = false;
            }
            // En modo chat el botón de chat trae su propio texto.
            const textoDeChat = this.form.ownerDocument?.querySelector('[data-component="chatwoot-launcher"]')?.getAttribute('data-texto-error-envio');
            pintarError(this.form, textoDeChat || 'Hubo un inconveniente al enviar la consulta. Podés escribirnos directo por WhatsApp al +54 11 5629 7160.');
        }
    }
}
