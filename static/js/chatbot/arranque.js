// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Widget chatbot determinístico de calificación inicial (#185 / #187).
 * Opera 100% por botones en el cliente ($0 API, sin LLM, sin precios públicos).
 * Prospectos fuera de alcance se registran silenciosamente con qualificationStatus='descartado'.
 */

import { getAttributionRecord, getAttributionSource } from '../atribucion/arranque.js';
import * as logger from '../compartido/logger.js';
import { PASOS_EQUIPOS, PASOS_NECESIDAD, PASOS_ZONA, armarPayload } from './dominio.js';
import { pintarDescarte, pintarFormulario, pintarOpciones } from './vista.js';

/**
 * Emite eventos de conversión GA4 únicamente cuando el prospecto calificó y fue enviado.
 * @param {boolean} qualified
 * @returns {void}
 */
export function emitirEventoCalificacion(qualified) {
    if (!qualified || typeof window === 'undefined' || typeof window.gtag !== 'function') {
        return;
    }
    window.gtag('event', 'generate_lead', {
        event_category: 'lead',
        event_label: 'chatbot_asistido',
    });
    window.gtag('event', 'generate_lead_industrial', {
        event_category: 'lead',
        event_label: 'chatbot_asistido',
    });
}

/**
 * Construye el payload compatible con POST /api/v1/contact.
 * @param {{
 *   necesidad: string,
 *   equipos: string,
 *   zona: string,
 *   name: string,
 *   phone: string,
 *   company: string,
 *   email: string,
 *   honeypot: string,
 *   qualified: boolean,
 *   rejectionReason: string | null,
 * }} datos
 * @returns {Record<string, unknown>}
 */
export function construirPayloadChatbot(datos) {
    const record = getAttributionRecord();
    let consent = 'denied';
    try {
        consent = localStorage.getItem('userConsent') || 'denied';
    } catch (_) {
        consent = 'denied';
    }

    return armarPayload(datos, {
        record,
        consent,
        pageLocation: typeof window !== 'undefined' ? window.location.href : null,
        trafficSource: getAttributionSource(),
    });
}

/**
 * Envía un descarte silencioso al backend sin mostrar errores bloqueantes al usuario.
 * @param {string} apiUrl
 * @param {{necesidad: string, equipos: string, zona: string, rejectionReason: string}} info
 * @returns {Promise<void>}
 */
async function registrarDescarteSilencioso(apiUrl, info) {
    if (!apiUrl) {
        return;
    }
    try {
        const payload = construirPayloadChatbot({
            necesidad: info.necesidad,
            equipos: info.equipos,
            zona: info.zona,
            name: 'Prospecto descartado (chatbot)',
            phone: '',
            company: '',
            email: '',
            honeypot: '',
            qualified: false,
            rejectionReason: info.rejectionReason,
        });
        await fetch(apiUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
    } catch (err) {
        logger.warn('[ChatbotWidget] No se pudo registrar descarte silencioso:', err);
    }
}

/**
 * Inicializa el widget chatbot determinístico cuando el FAB asistido está presente.
 * @param {string} apiUrl
 * @returns {void}
 */
export function initChatbotWidget(apiUrl) {
    /** @type {HTMLButtonElement | null} */
    const fab = document.querySelector('[data-component="chatbot-fab"]');
    /** @type {HTMLElement | null} */
    const widget = document.getElementById('dm-chatbot-widget');
    /** @type {HTMLElement | null} */
    const body = document.getElementById('dm-chatbot-body');
    /** @type {HTMLElement | null} */
    const closeBtn = document.getElementById('dm-chatbot-close');

    if (!fab || !widget || !body || !closeBtn) {
        return;
    }

    const estado = {
        paso: 1,
        necesidad: '',
        equipos: '',
        zona: '',
    };

    /** @returns {void} */
    const abrir = () => {
        widget.classList.remove('tw:hidden');
        fab.setAttribute('aria-expanded', 'true');
        renderPaso();
    };

    /** @returns {void} */
    const cerrar = () => {
        widget.classList.add('tw:hidden');
        fab.setAttribute('aria-expanded', 'false');
    };

    /** @param {string} mensaje @returns {void} */
    const renderDescarte = (mensaje) => {
        pintarDescarte(body, mensaje, () => {
            estado.paso = 1;
            estado.necesidad = '';
            estado.equipos = '';
            estado.zona = '';
            renderPaso();
        });
    };

    /** @param {FormData} fd @returns {Promise<void>} */
    const enviar = async (fd) => {
        const payload = construirPayloadChatbot({
            necesidad: estado.necesidad,
            equipos: estado.equipos,
            zona: estado.zona,
            name: String(fd.get('name') || ''),
            phone: String(fd.get('phone') || ''),
            company: String(fd.get('company') || ''),
            email: String(fd.get('email') || ''),
            honeypot: String(fd.get('website_url_hp') || ''),
            qualified: true,
            rejectionReason: null,
        });
        try {
            const res = await fetch(apiUrl, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });
            if (res.ok) {
                emitirEventoCalificacion(true);
                body.innerHTML =
                    '<p class="tw:text-sm tw:font-semibold tw:text-emerald-400">¡Recibimos tu consulta! Agustín Bustos revisará tu requerimiento a la brevedad.</p>';
            } else {
                body.innerHTML =
                    '<p class="tw:text-xs tw:text-amber-400">No pudimos enviar el formulario. Por favor reintentá desde /contact.</p>';
            }
        } catch (err) {
            logger.error('[ChatbotWidget] Error enviando lead calificado:', err);
        }
    };

    /** @returns {void} */
    const renderPaso = () => {
        body.innerHTML = '';

        if (estado.paso === 1) {
            pintarOpciones(body, 'Paso 1/4 · ¿Qué necesitás resolver en tu planta? (Valores a cotizar)', PASOS_NECESIDAD, (op) => {
                estado.necesidad = op.label;
                if (!op.qualified) {
                    void registrarDescarteSilencioso(apiUrl, {
                        necesidad: op.label,
                        equipos: '',
                        zona: '',
                        rejectionReason: op.reason || 'fuera_de_alcance',
                    });
                    renderDescarte(
                        'Actualmente DataMaq no ejecuta obras en Media Tensión ni bancos de capacitores / factor de potencia. Nos enfocamos en bajada de datos de producción a PC local o ERP, retrofit IoT sin cambiar PLC y baja tensión.'
                    );
                    return;
                }
                estado.paso = 2;
                renderPaso();
            });
            return;
        }

        if (estado.paso === 2) {
            pintarOpciones(body, 'Paso 2/4 · ¿Qué máquinas, PLC o destino de datos tenés?', PASOS_EQUIPOS, (op) => {
                estado.equipos = op.label;
                estado.paso = 3;
                renderPaso();
            });
            return;
        }

        if (estado.paso === 3) {
            pintarOpciones(body, 'Paso 3/4 · ¿En qué zona está la planta?', PASOS_ZONA, (op) => {
                estado.zona = op.label;
                if (!op.qualified) {
                    void registrarDescarteSilencioso(apiUrl, {
                        necesidad: estado.necesidad,
                        equipos: estado.equipos,
                        zona: op.label,
                        rejectionReason: op.reason || 'fuera_de_zona',
                    });
                    renderDescarte(
                        'Nuestra cobertura presencial en planta se concentra en Zona Norte del GBA y AMBA. Si el proyecto es fuera de esa área, podés dejarnos tu consulta general desde /contact.'
                    );
                    return;
                }
                estado.paso = 4;
                renderPaso();
            });
            return;
        }

        pintarFormulario(body, (fd) => void enviar(fd));
    };

    fab.addEventListener('click', () => {
        if (widget.classList.contains('tw:hidden')) {
            abrir();
        } else {
            cerrar();
        }
    });
    closeBtn.addEventListener('click', cerrar);
}
