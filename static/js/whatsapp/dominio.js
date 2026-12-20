// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Mensajes de WhatsApp por campaña: lógica pura, sin DOM ni almacenamiento.
 */

/**
 * Tabla de equivalencias de mensajes para campañas SEM, redes sociales y piezas de contenido de DataMaq.
 * @type {import('../types.js').CampaignMapping}
 */
export const CAMPAIGN_MAPPING = {
    // Servicios y Obras Industriales B2B (Épico #31)
    'obras-montaje-tgbt': 'Vi su propuesta de Montaje Electromecánico en Baja Tensión y Tableros TGBT y quiero solicitar presupuesto para mi planta.',
    'auditoria-calidad-red-csc': 'Me interesa solicitar una auditoría de calidad de red bajo norma IEEE 519 y recategorización CSC para mi planta.',
    'smartplus-transformadores-ti': 'Quisiera solicitar cotización por la instalación y puesta en marcha de medidores SmartPlus y transformadores de intensidad.',

    // Campañas SEM y landings técnicas existentes
    'mantenimiento-amba': 'Vi el anuncio de Mantenimiento Eléctrico e Industrial en AMBA y quiero más información.',
    'mantenimiento-industrial': 'Vi el anuncio de Mantenimiento Eléctrico Industrial y quiero solicitar una inspección.',
    'calidad-energia': 'Me interesa solicitar una auditoría de calidad de red (armónicos IEEE 519) y optimización de potencia contratada para mi planta.',
    'telemetria-industrial': 'Me interesa digitalizar máquinas con telemetría industrial Powermeter sin cambiar mis PLCs.',
    'adquisicion-datos-produccion': 'Quiero consultar por bajada de datos de producción de máquinas/PLC a PC local o ERP sin parar la línea.',
    'bajada-datos-pc-local': 'Quiero consultar por bajada de datos de producción de máquinas/PLC a PC local o ERP sin parar la línea.',
    'retrofit-iot': 'Vi el anuncio de Retrofit IoT y Adquisición de Datos de Producción y quiero más información.',
    'habilitaciones-electricas': 'Vi el anuncio de Relevamientos y Documentación Eléctrica Industrial y quiero asesoramiento.',
    'planos-electricos': 'Vi la propuesta de Planos y Relevamientos Eléctricos y quiero solicitar presupuesto para mi planta.',
    'planos-electricos-b2b': 'Vi la propuesta de Planos y Relevamientos Eléctricos y quiero solicitar presupuesto para mi planta.',
    'eficiencia-energetica': 'Vi su propuesta de Gestión de la Energía alineada a ISO 50001 (sin certificación) y me interesa solicitar una auditoría técnica para mi planta.',

    // Piezas de redes sociales y contenido orgánico (Issue #58 — Tratamiento en usted, sin montos ni promesas de ahorro)
    'manifiesto': 'Vi el manifiesto de DataMaq en redes y quería consultarle sobre telemetría y eficiencia energética para mi planta.',
    'ep01-desempeno': 'Vi su video sobre energía y potencia (Episodio 1) y quería consultarle para revisar los puntos de la factura eléctrica.',
    'ep01': 'Vi su video sobre energía y potencia (Episodio 1) y quería consultarle para revisar los puntos de la factura eléctrica.',
    'ep02-medicion': 'Vi su video sobre medición de demanda (Episodio 2) y quería consultarle sobre la medición de demanda en mi planta.',
    'ep02': 'Vi su video sobre medición de demanda (Episodio 2) y quería consultarle sobre la medición de demanda en mi planta.',
    'ep03-degradacion': 'Vi su video de auditoría energética (Episodio 3) y quería consultarle para revisar mi factura eléctrica.',
    'ep03': 'Vi su video de auditoría energética (Episodio 3) y quería consultarle para revisar mi factura eléctrica.',
    'ep04-costo': 'Vi su video sobre potencia contratada y costos (Episodio 4) y me gustaría revisar los puntos de la factura de mi planta.',
    'ep04': 'Vi su video sobre potencia contratada y costos (Episodio 4) y me gustaría revisar los puntos de la factura de mi planta.',
    'ep05-control': 'Vi su video sobre control de consumo por máquina (Episodio 5) y me interesa digitalizar tableros en planta.',
    'ep05': 'Vi su video sobre control de consumo por máquina (Episodio 5) y me interesa digitalizar tableros en planta.',
    'ep06-criterio': 'Vi la publicación de Agustín Bustos (Episodio 6) y quería coordinar una consulta técnica en planta.',
    'ep06': 'Vi la publicación de Agustín Bustos (Episodio 6) y quería coordinar una consulta técnica en planta.',
    'bio-instagram': 'Vi su perfil en Instagram y quería consultarle sobre telemetría y eficiencia energética para mi planta.'
};

/**
 * Series de publicaciones: el `utm_campaign` llega como `<serie>-<NN>` y el mensaje
 * depende solo de la serie, sin una entrada por número (datamaq#264).
 * @type {Readonly<Record<string, string>>}
 */
const SERIES_MAPPING = {
    'anatomia-reemplazo': 'Vi su publicación sobre reemplazo de equipos y quiero consultar por mi planta.',
    'tecnica': 'Vi su publicación técnica y tengo una consulta.',
    'oficio': 'Vi su publicación en LinkedIn y quiero hacerle una consulta.',
    'trayectoria': 'Vi su publicación en LinkedIn y quiero hacerle una consulta.'
};

/**
 * Formatea automáticamente cualquier slug de campaña desconocido.
 * Reemplaza guiones y guiones bajos por espacios y capitaliza cada término.
 *
 * @param {string | null | undefined} slug - Nombre técnico o slug de la campaña.
 * @returns {string} Nombre formateado en formato título legible.
 */
function formatCampaignName(slug) {
    if (!slug) return '';
    return slug
        .replace(/[-_]+/g, ' ')
        .split(' ')
        .map(word => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
        .join(' ');
}

/**
 * Redacta el mensaje que corresponde a los datos de una campaña.
 *
 * @param {import('../types.js').CampaignData | null} campaignData
 * @param {string} defaultMessage - Se devuelve si no hay campaña reconocible.
 * @returns {string}
 */
export function mensajeDeCampana(campaignData, defaultMessage) {
    if (!campaignData) {
        return defaultMessage;
    }

    const { utmCampaign, utmSource, utmMedium, gclid, gbraid, wbraid, fbclid, liFatId } = campaignData;

    // 1. Coincidencia exacta o normalizada en tabla de campañas
    const normalizedCampaign = utmCampaign ? utmCampaign.toLowerCase().trim().replace(/_/g, '-') : null;
    if (normalizedCampaign && CAMPAIGN_MAPPING[normalizedCampaign]) {
        return `¡Hola! ${CAMPAIGN_MAPPING[normalizedCampaign]}`;
    }

    const serie = normalizedCampaign?.match(/^(.+)-\d+$/)?.[1];
    if (serie && Object.hasOwn(SERIES_MAPPING, serie)) {
        return `¡Hola! ${SERIES_MAPPING[serie]}`;
    }

    // 2. Campaña con formateo inteligente automático
    if (utmCampaign) {
        const formatted = formatCampaignName(utmCampaign);
        const esRedSocial = utmMedium === 'social' || utmSource === 'instagram' || utmSource === 'linkedin';
        if (esRedSocial) {
            return `¡Hola! Vi su publicación sobre ${formatted} y quiero más información.`;
        }
        return `¡Hola! Vi el anuncio de ${formatted} y quiero más información.`;
    }

    // 3. Fallbacks por plataforma pagada u orgánica sin utm_campaign explícito
    if (gclid || gbraid || wbraid || utmSource === 'google' || utmSource === 'google_ads') {
        return '¡Hola! Vi su anuncio en Google y quiero pedir más información.';
    }
    if (fbclid || utmSource === 'facebook' || utmSource === 'instagram' || utmSource === 'meta') {
        if (utmMedium === 'social') {
            return '¡Hola! Vi su publicación en redes sociales y quería hacer una consulta sobre mi planta.';
        }
        return '¡Hola! Vi su anuncio en redes sociales y quiero pedir más información.';
    }
    if (liFatId || utmSource === 'linkedin') {
        if (utmMedium === 'social') {
            return '¡Hola! Vi su publicación en LinkedIn y quería hacer una consulta sobre mi planta.';
        }
        return '¡Hola! Vi su anuncio en LinkedIn y me gustaría solicitar información sobre sus servicios.';
    }

    return defaultMessage;
}
