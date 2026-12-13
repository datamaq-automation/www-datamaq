// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Módulo de Atribución de Tráfico (First-Touch Attribution B2B).
 * Analiza parámetros UTM, Google Ads (gclid, gbraid, wbraid), Referrers y Redes Sociales
 * para clasificar el origen del prospecto.
 * Sin consentimiento explícito (`userConsent !== 'accepted'`), persiste solo en sessionStorage.
 * Con consentimiento (`userConsent === 'accepted'`), habilita persistencia de 30 días en localStorage.
 */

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
 * Ventana de vigencia para atribución B2B (30 días en milisegundos).
 * @type {number}
 */
const ATTRIBUTION_WINDOW_MS = 30 * 24 * 60 * 60 * 1000;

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
        if (parsed && typeof parsed.timestamp === 'number' && (Date.now() - parsed.timestamp < ATTRIBUTION_WINDOW_MS)) {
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

    let source = '';

    // A. Google Ads (SEM / PPC)
    if (hasGoogleClickId || utmMedium === 'cpc' || utmMedium === 'ppc' || utmSource === 'google_ads' || utmSource === 'adwords') {
        source = '🎯 Google Ads (SEM)';
        if (utmCampaign) {
            source += ` — Campaña: ${utmCampaign}`;
        }
    }
    // B. Redes Sociales (Meta, LinkedIn, Instagram, X/Twitter, TikTok)
    else if (
        utmMedium === 'social' ||
        ['linkedin', 'facebook', 'instagram', 'twitter', 'x', 'tiktok'].includes(utmSource || '') ||
        referrer.includes('linkedin.com') ||
        referrer.includes('facebook.com') ||
        referrer.includes('instagram.com') ||
        referrer.includes('t.co') ||
        referrer.includes('x.com') ||
        referrer.includes('l.wl.co')
    ) {
        let platform = 'Social';
        if (utmSource?.includes('linkedin') || referrer.includes('linkedin') || referrer.includes('l.wl.co')) platform = 'LinkedIn';
        else if (utmSource?.includes('facebook') || referrer.includes('facebook')) platform = 'Facebook';
        else if (utmSource?.includes('instagram') || referrer.includes('instagram')) platform = 'Instagram';
        else if (utmSource?.includes('twitter') || utmSource?.includes('x') || referrer.includes('t.co') || referrer.includes('x.com')) platform = 'X (Twitter)';

        source = `📱 Redes Sociales (${platform})`;
        if (utmCampaign) {
            source += ` — Campaña: ${utmCampaign}`;
        }
    }
    // C. Búsqueda Orgánica (Google, Bing, DuckDuckGo, Yahoo)
    else if (referrer.includes('google.') || referrer.includes('bing.') || referrer.includes('duckduckgo.') || referrer.includes('yahoo.')) {
        let searchEngine = 'Google';
        if (referrer.includes('bing.')) searchEngine = 'Bing';
        else if (referrer.includes('duckduckgo.')) searchEngine = 'DuckDuckGo';
        else if (referrer.includes('yahoo.')) searchEngine = 'Yahoo';

        source = `🔍 Búsqueda Orgánica (${searchEngine})`;
    }
    // D. Enlace Referido Externo
    else if (referrer && !referrer.includes(window.location.hostname)) {
        try {
            const refHost = new URL(referrer).hostname.replace('www.', '');
            source = `🔗 Referido desde ${refHost}`;
        } catch (_) {
            source = '🔗 Referido externo';
        }
    }
    // E. Tráfico Directo
    else {
        source = '🌐 Tráfico Directo';
    }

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
