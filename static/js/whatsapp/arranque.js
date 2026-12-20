// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Módulo de Mensajes Dinámicos de WhatsApp para Campañas SEM y Atribución.
 * Captura parámetros UTM/gclid/gbraid/wbraid/fbclid/li_fat_id, los persiste durante la sesión
 * y actualiza dinámicamente los atributos href de los enlaces wa.me con mensajes contextualizados.
 */

import { warn as logWarn } from '../compartido/logger.js';
import { mensajeDeCampana } from './dominio.js';
import { aplicarAEnlaces } from './vista.js';

/**
 * Clave de almacenamiento de sesión para los datos de campaña de WhatsApp.
 * @type {string}
 */
const STORAGE_KEY = 'dm_whatsapp_campaign_data';

/**
 * Captura y persiste los datos de campaña publicitarios presentes en la URL actual.
 * Si no existen parámetros en la URL, intenta recuperar los datos almacenados previamente en la sesión.
 *
 * @returns {import('../types.js').CampaignData | null} Objeto con los datos de campaña capturados o null si no existen.
 */
export function captureAndPersistCampaign() {
    try {
        const urlParams = new URLSearchParams(window.location.search);
        const utmCampaign = urlParams.get('utm_campaign')?.trim();
        const utmSource = urlParams.get('utm_source')?.trim()?.toLowerCase();
        const utmMedium = urlParams.get('utm_medium')?.trim()?.toLowerCase();
        const utmTerm = urlParams.get('utm_term')?.trim();
        const utmContent = urlParams.get('utm_content')?.trim();
        // gclid, gbraid y wbraid por separado: Google Ads los importa en campos distintos (#115).
        const gclid = urlParams.get('gclid');
        const gbraid = urlParams.get('gbraid');
        const wbraid = urlParams.get('wbraid');
        const fbclid = urlParams.get('fbclid');
        const liFatId = urlParams.get('li_fat_id');

        const hasCampaignParams = utmCampaign || gclid || gbraid || wbraid || fbclid || liFatId || utmSource || utmTerm || utmContent;

        if (hasCampaignParams) {
            /** @type {import('../types.js').CampaignData} */
            const data = {
                utmCampaign: utmCampaign || null,
                utmSource: utmSource || null,
                utmMedium: utmMedium || null,
                utmTerm: utmTerm || null,
                utmContent: utmContent || null,
                gclid: gclid || null,
                gbraid: gbraid || null,
                wbraid: wbraid || null,
                fbclid: fbclid || null,
                liFatId: liFatId || null,
                timestamp: Date.now()
            };
            sessionStorage.setItem(STORAGE_KEY, JSON.stringify(data));
            return data;
        }

        // Si no hay parámetros en la URL actual, intentar recuperar de sessionStorage
        const cached = sessionStorage.getItem(STORAGE_KEY);
        if (cached) {
            return JSON.parse(cached);
        }
    } catch (e) {
        logWarn("[WhatsAppDynamicMessage] No se pudo acceder a sessionStorage:", e);
    }

    return null;
}

/**
 * Genera el texto del mensaje dinámico personalizado para iniciar la conversación por WhatsApp.
 *
 * @param {string} [defaultMessage='¡Hola! Vi el sitio datamaq.com.ar y quiero solicitar una cotización técnica para mi planta.'] - Mensaje predeterminado de respaldo.
 * @returns {string} Mensaje final a inyectar en el query param `text` del enlace de WhatsApp.
 */
export function buildDynamicWhatsAppMessage(defaultMessage = '¡Hola! Vi el sitio datamaq.com.ar y quiero solicitar una cotización técnica para mi planta.') {
    return mensajeDeCampana(captureAndPersistCampaign(), defaultMessage);
}

/**
 * Actualiza los enlaces de WhatsApp (a[href*="wa.me"] y .c-whatsapp-fab) presentes en el DOM.
 * Con campaña, todos llevan el mensaje de atribución. Sin campaña, cada enlace conserva el mensaje
 * propio de su página y solo recibe el predeterminado el que no trae texto.
 *
 * @param {string} [phone='541156297160'] - Número telefónico de WhatsApp de DataMaq con código de país.
 * @returns {void}
 */
export function updateWhatsAppLinks(phone = '541156297160') {
    const campaignMessage = buildDynamicWhatsAppMessage('');
    const message = campaignMessage || buildDynamicWhatsAppMessage();
    const targetUrl = `https://wa.me/${phone}?text=${encodeURIComponent(message)}`;

    aplicarAEnlaces(targetUrl, Boolean(campaignMessage));
}
