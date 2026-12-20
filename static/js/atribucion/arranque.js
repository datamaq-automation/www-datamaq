// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Módulo de Atribución de Tráfico (First-Touch Attribution B2B).
 * Analiza parámetros UTM, Google Ads (gclid, gbraid, wbraid), Referrers y Redes Sociales
 * para clasificar el origen del prospecto.
 * Sin consentimiento explícito (`userConsent !== 'accepted'`), persiste solo en sessionStorage.
 * Con consentimiento (`userConsent === 'accepted'`), habilita persistencia de 30 días en localStorage.
 */

import { clasificarOrigen, registroVigente } from './dominio.js';

/**
 * Clave de almacenamiento de sesión para la atribución de tráfico.
 * @type {string}
 */
const SESSION_STORAGE_KEY = 'dm_traffic_source';

/**
 * Clave de almacenamiento local persistente (ventana de 30 días, solo con consentimiento).
 * @type {string}
 */
export const ATTRIBUTION_STORAGE_KEY = 'dm_attribution_v1';

/**
 * Verifica si el usuario otorgó consentimiento explícito para almacenamiento persistente.
 * Fail-closed: ante ausencia o error de acceso a localStorage devuelve false.
 * @returns {boolean}
 */
function hasAttributionConsent() {
    try {
        return localStorage.getItem('userConsent') === 'accepted';
    } catch (_) {
        return false;
    }
}

/**
 * Elimina el registro persistente de atribución en localStorage (al revocar o rechazar consentimiento).
 * @returns {void}
 */
export function clearPersistentAttribution() {
    try {
        localStorage.removeItem(ATTRIBUTION_STORAGE_KEY);
    } catch (_) {}
}

/**
 * Devuelve el document.referrer crudo, sin clasificar, solo para auditoría.
 * No se usa para reclasificar la atribución en tiempo real: sirve para medir
 * después, con datos reales, si conviene escribir una regla de clasificación nueva.
 * @returns {string | null}
 */
export function getRawReferrer() {
    try {
        return document.referrer || null;
    } catch (_) {
        return null;
    }
}

/**
 * Recupera el registro persistente de atribución si hay consentimiento y aún está vigente.
 * @returns {import('../types.js').AttributionRecord | null}
 */
export function getAttributionRecord() {
    if (!hasAttributionConsent()) {
        return null;
    }
    try {
        const raw = localStorage.getItem(ATTRIBUTION_STORAGE_KEY);
        if (!raw) return null;
        /** @type {import('../types.js').AttributionRecord} */
        const parsed = JSON.parse(raw);
        if (registroVigente(parsed, Date.now())) {
            return parsed;
        }
    } catch (_) {}
    return null;
}

/**
 * Obtiene la fuente de atribución first-touch del visitante.
 * Prioriza parámetros activos en URL (nueva campaña), luego atribución de sesión,
 * luego atribución persistida en localStorage (30 días) y finalmente evalúa referrer.
 *
 * @returns {string} Texto descriptivo de la fuente de atribución.
 */
export function getAttributionSource() {
    const urlParams = new URLSearchParams(window.location.search);
    const referrer = document.referrer ? document.referrer.toLowerCase() : '';
    const utmSource = urlParams.get('utm_source')?.toLowerCase();
    const utmMedium = urlParams.get('utm_medium')?.toLowerCase();
    const utmCampaign = urlParams.get('utm_campaign');
    const utmTerm = urlParams.get('utm_term');
    const utmContent = urlParams.get('utm_content');
    const gclid = urlParams.get('gclid');
    const gbraid = urlParams.get('gbraid');
    const wbraid = urlParams.get('wbraid');
    const hasGoogleClickId = Boolean(gclid || gbraid || wbraid);

    const hasActiveCampaignParams = Boolean(hasGoogleClickId || utmSource || utmMedium || utmCampaign || utmTerm || utmContent);

    // 1. Si no hay parámetros nuevos de campaña en la URL, intentar recuperar atribución previa
    if (!hasActiveCampaignParams) {
        try {
            const sessionCached = sessionStorage.getItem(SESSION_STORAGE_KEY);
            if (sessionCached) {
                return sessionCached;
            }
        } catch (_) {}

        const persistentRecord = getAttributionRecord();
        if (persistentRecord && persistentRecord.source) {
            try {
                sessionStorage.setItem(SESSION_STORAGE_KEY, persistentRecord.source);
            } catch (_) {}
            return persistentRecord.source;
        }
    }

    const source = clasificarOrigen({
        utmSource,
        utmMedium,
        utmCampaign,
        hasGoogleClickId,
        referrer,
        hostname: window.location.hostname,
    });

    // Persistir en sessionStorage (atribución de sesión actual, sin almacenamiento persistente)
    try {
        sessionStorage.setItem(SESSION_STORAGE_KEY, source);
    } catch (_) {}

    // Persistir en localStorage (ventana de 30 días) exclusivamente con consentimiento aceptado
    if (hasAttributionConsent()) {
        try {
            /** @type {import('../types.js').AttributionRecord} */
            const record = {
                source,
                timestamp: Date.now(),
                landingPage: window.location.pathname,
                utmCampaign: utmCampaign || null,
                utmSource: utmSource || null,
                utmMedium: utmMedium || null,
                utmTerm: utmTerm || null,
                utmContent: utmContent || null,
                gclid: gclid || null,
                gbraid: gbraid || null,
                wbraid: wbraid || null,
            };
            localStorage.setItem(ATTRIBUTION_STORAGE_KEY, JSON.stringify(record));
        } catch (_) {}
    }

    return source;
}
