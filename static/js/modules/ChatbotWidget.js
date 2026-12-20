// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Widget chatbot determinístico de calificación inicial (#185 / #187).
 * Opera 100% por botones en el cliente ($0 API, sin LLM, sin precios públicos).
 * Prospectos fuera de alcance se registran silenciosamente con qualificationStatus='descartado'.
 */

import { getAttributionRecord, getAttributionSource } from '../atribucion/arranque.js';
import * as logger from '../compartido/logger.js';

/**
 * Opciones del Paso 1 (Necesidad principal).
 * @type {ReadonlyArray<{id: string, label: string, qualified: boolean, reason?: string}>}
 */
export const PASOS_NECESIDAD = [
    { id: 'datos_produccion', label: 'Bajada de datos de máquinas/PLC a PC local, SQL o ERP', qualified: true },
    { id: 'retrofit_iot', label: 'Retrofit IoT de sensores, pirómetros o balanzas sin cambiar PLC', qualified: true },
    { id: 'montaje_bt', label: 'Montaje o tableros en Baja Tensión / calidad de red', qualified: true },
    { id: 'planos', label: 'Planos eléctricos conforme a obra (BT)', qualified: true },
    {
        id: 'capacitores_fp',
        label: 'Bancos de capacitores / factor de potencia',
        qualified: false,
        reason: 'fuera_alcance_factor_potencia',
    },
    {
        id: 'obra_mt',
        label: 'Obra o mantenimiento en Media Tensión (13,2 / 33 kV)',
        qualified: false,
        reason: 'fuera_alcance_media_tension',
    },
];

/**
 * Opciones del Paso 2 (Máquinas / Destino).
 * @type {ReadonlyArray<{id: string, label: string}>}
 */
export const PASOS_EQUIPOS = [
    { id: 'pc_local_erp', label: 'Inyectoras / Extrusoras / Empaquetadoras → PC local, SQL o ERP' },
    { id: 'plc_modbus', label: 'PLC / Variadores por Modbus RS485 o 4-20 mA' },
    { id: 'tablero_bt', label: 'Tablero BT / Calidad de red / Planos' },
];

/**
 * Opciones del Paso 3 (Zona geográfica).
 * @type {ReadonlyArray<{id: string, label: string, qualified: boolean, reason?: string}>}
 */
export const PASOS_ZONA = [
    { id: 'gba_norte_cercano', label: 'Garín / Escobar / Pilar / Tigre', qualified: true },
    { id: 'gba_norte_corredor', label: 'Campana / San Martín / GBA Norte', qualified: true },
    { id: 'amba_caba', label: 'AMBA / CABA', qualified: true },
    { id: 'fuera_zona', label: 'Fuera de GBA / AMBA', qualified: false, reason: 'fuera_de_zona' },
];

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

    const partes = [
        `[Chatbot asistido] Necesidad: ${datos.necesidad}`,
        datos.equipos ? `Equipos/Destino: ${datos.equipos}` : '',
        datos.zona ? `Zona: ${datos.zona}` : '',
    ].filter(Boolean);

    /** @type {Record<string, unknown>} */
    const payload = {
        name: datos.name,
        phone: datos.phone,
        company: datos.company || null,
        email: datos.email || null,
        geographicLocation: datos.zona || null,
        comment: partes.join(' | '),
        preferredContactChannel: 'whatsapp',
        pageLocation: typeof window !== 'undefined' ? window.location.href : null,
        trafficSource: getAttributionSource(),
        leadSource: 'chatbot_asistido',
        servicioInteres: datos.necesidad,
        cookieConsent: consent,
        website_url_hp: datos.honeypot || '',
        gclid: record?.gclid || null,
        gbraid: record?.gbraid || null,
        wbraid: record?.wbraid || null,
        utmSource: record?.utmSource || null,
        utmMedium: record?.utmMedium || null,
        utmCampaign: record?.utmCampaign || null,
    };

    if (!datos.qualified) {
        payload.qualificationStatus = 'descartado';
        payload.rejectionReason = datos.rejectionReason || 'fuera_de_alcance';
    }
    return payload;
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
        body.innerHTML = '';
        const box = document.createElement('div');
        box.className = 'tw:space-y-3 tw:text-sm tw:text-dm-text-muted';
        const p = document.createElement('p');
        p.className = 'tw:text-white tw:font-semibold';
        p.textContent = 'Gracias por tu consulta.';
        const p2 = document.createElement('p');
        p2.textContent = mensaje;
        const resetBtn = document.createElement('button');
        resetBtn.type = 'button';
        resetBtn.className = 'tw:btn tw:btn-outline tw:text-xs tw:w-full';
        resetBtn.textContent = 'Volver a consultar';
        resetBtn.addEventListener('click', () => {
            estado.paso = 1;
            estado.necesidad = '';
            estado.equipos = '';
            estado.zona = '';
            renderPaso();
        });
        box.append(p, p2, resetBtn);
        body.appendChild(box);
    };

    /** @returns {void} */
    const renderPaso = () => {
        body.innerHTML = '';

        if (estado.paso === 1) {
            const titulo = document.createElement('p');
            titulo.className = 'tw:text-xs tw:font-semibold tw:text-dm-text-0 tw:mb-2';
            titulo.textContent = 'Paso 1/4 · ¿Qué necesitás resolver en tu planta? (Valores a cotizar)';
            body.appendChild(titulo);

            const list = document.createElement('div');
            list.className = 'tw:grid tw:grid-cols-1 tw:gap-2';
            PASOS_NECESIDAD.forEach((op) => {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.dataset.chatbotOption = op.id;
                btn.className =
                    'tw:text-left tw:p-2.5 tw:rounded-xl tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 hover:tw:border-dm-accent-orange tw:text-xs tw:text-white tw:transition-colors';
                btn.textContent = op.label;
                btn.addEventListener('click', () => {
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
                list.appendChild(btn);
            });
            body.appendChild(list);
            return;
        }

        if (estado.paso === 2) {
            const titulo = document.createElement('p');
            titulo.className = 'tw:text-xs tw:font-semibold tw:text-dm-text-0 tw:mb-2';
            titulo.textContent = 'Paso 2/4 · ¿Qué máquinas, PLC o destino de datos tenés?';
            body.appendChild(titulo);

            const list = document.createElement('div');
            list.className = 'tw:grid tw:grid-cols-1 tw:gap-2';
            PASOS_EQUIPOS.forEach((op) => {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.dataset.chatbotOption = op.id;
                btn.className =
                    'tw:text-left tw:p-2.5 tw:rounded-xl tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 hover:tw:border-dm-accent-orange tw:text-xs tw:text-white tw:transition-colors';
                btn.textContent = op.label;
                btn.addEventListener('click', () => {
                    estado.equipos = op.label;
                    estado.paso = 3;
                    renderPaso();
                });
                list.appendChild(btn);
            });
            body.appendChild(list);
            return;
        }

        if (estado.paso === 3) {
            const titulo = document.createElement('p');
            titulo.className = 'tw:text-xs tw:font-semibold tw:text-dm-text-0 tw:mb-2';
            titulo.textContent = 'Paso 3/4 · ¿En qué zona está la planta?';
            body.appendChild(titulo);

            const list = document.createElement('div');
            list.className = 'tw:grid tw:grid-cols-1 tw:gap-2';
            PASOS_ZONA.forEach((op) => {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.dataset.chatbotOption = op.id;
                btn.className =
                    'tw:text-left tw:p-2.5 tw:rounded-xl tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 hover:tw:border-dm-accent-orange tw:text-xs tw:text-white tw:transition-colors';
                btn.textContent = op.label;
                btn.addEventListener('click', () => {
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
                list.appendChild(btn);
            });
            body.appendChild(list);
            return;
        }

        const form = document.createElement('form');
        form.className = 'tw:space-y-2.5';
        form.innerHTML = `
            <p class="tw:text-xs tw:font-semibold tw:text-dm-text-0">Paso 4/4 · Dejanos tus datos para cotizar a medida</p>
            <input type="text" name="website_url_hp" class="tw:hidden" tabindex="-1" autocomplete="off" value="">
            <input type="text" name="name" required placeholder="Nombre y Apellido *" class="tw:w-full tw:px-3 tw:py-2 tw:rounded-lg tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 tw:text-xs tw:text-white">
            <input type="tel" name="phone" required placeholder="Teléfono / WhatsApp *" class="tw:w-full tw:px-3 tw:py-2 tw:rounded-lg tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 tw:text-xs tw:text-white">
            <input type="text" name="company" placeholder="Empresa / Planta" class="tw:w-full tw:px-3 tw:py-2 tw:rounded-lg tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 tw:text-xs tw:text-white">
            <input type="email" name="email" placeholder="Email corporativo (opcional)" class="tw:w-full tw:px-3 tw:py-2 tw:rounded-lg tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 tw:text-xs tw:text-white">
            <button type="submit" class="tw:w-full tw:btn tw:btn-primary tw:text-xs tw:font-bold tw:py-2.5">Enviar consulta calificada</button>
        `;
        form.addEventListener('submit', async (ev) => {
            ev.preventDefault();
            const fd = new FormData(form);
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
        });
        body.appendChild(form);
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
