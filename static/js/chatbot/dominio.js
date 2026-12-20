// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Chatbot de calificación: opciones y armado del payload, sin DOM, red ni almacenamiento.
 */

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
 * Datos del payload de POST /api/v1/contact, con el contexto ya leído.
 *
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
 * @param {{
 *   record: import('../types.js').AttributionRecord | null,
 *   consent: string,
 *   pageLocation: string | null,
 *   trafficSource: string,
 * }} contexto
 * @returns {Record<string, unknown>}
 */
export function armarPayload(datos, contexto) {
    const { record } = contexto;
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
        pageLocation: contexto.pageLocation,
        trafficSource: contexto.trafficSource,
        leadSource: 'chatbot_asistido',
        servicioInteres: datos.necesidad,
        cookieConsent: contexto.consent,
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
