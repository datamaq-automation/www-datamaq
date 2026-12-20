// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Atribución de tráfico: lógica pura, sin DOM ni almacenamiento.
 */

/**
 * Ventana de vigencia para atribución B2B (30 días en milisegundos).
 * @type {number}
 */
const ATTRIBUTION_WINDOW_MS = 30 * 24 * 60 * 60 * 1000;

/**
 * @param {import('../types.js').AttributionRecord | null} registro
 * @param {number} ahora
 * @returns {boolean} Verdadero si el registro persistido sigue dentro de la ventana.
 */
export function registroVigente(registro, ahora) {
    return Boolean(registro && typeof registro.timestamp === 'number' && (ahora - registro.timestamp < ATTRIBUTION_WINDOW_MS));
}

/**
 * Clasifica el origen de una visita.
 *
 * @param {object} visita
 * @param {string | undefined} visita.utmSource - En minúsculas.
 * @param {string | undefined} visita.utmMedium - En minúsculas.
 * @param {string | null} visita.utmCampaign
 * @param {boolean} visita.hasGoogleClickId
 * @param {string} visita.referrer - En minúsculas.
 * @param {string} visita.hostname
 * @returns {string} Texto descriptivo de la fuente de atribución.
 */
export function clasificarOrigen({ utmSource, utmMedium, utmCampaign, hasGoogleClickId, referrer, hostname }) {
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
    else if (referrer && !referrer.includes(hostname)) {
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

    return source;
}
