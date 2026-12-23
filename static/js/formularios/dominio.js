// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Formulario de contacto: clave de envío y armado del payload, sin DOM, red ni almacenamiento.
 */

/**
 * Genera un UUID v4 (RFC 4122) para identificar un envío del formulario.
 * Usa crypto.randomUUID cuando existe y cae a crypto.getRandomValues en navegadores viejos.
 * @returns {string}
 */
export function generarClaveEnvio() {
    if (typeof crypto.randomUUID === 'function') {
        return crypto.randomUUID();
    }
    const bytes = new Uint8Array(new ArrayBuffer(16));
    crypto.getRandomValues(bytes);
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

/**
 * Combina los campos del formulario con el contexto ya leído.
 *
 * @param {(id: string) => string} getVal - Valor de un campo por id o name; '' si no existe.
 * @param {{
 *   campaignData: import('../types.js').CampaignData | null,
 *   captchaToken: string | null,
 *   zonaElegida: string,
 *   camposPropios: string[],
 *   dataset: DOMStringMap,
 *   createdAt: string,
 *   pageLocation: string,
 *   trafficSource: string,
 *   submissionKey: string,
 *   cookieConsent: string,
 * }} contexto
 * @returns {import('../types.js').ContactSubmitPayload} Payload listo para enviar a la API.
 */
export function armarPayload(getVal, contexto) {
    const { campaignData } = contexto;

    const cargo = getVal('contacto-cargo') || getVal('cargo');
    const servicio = getVal('contacto-servicio') || getVal('servicio');
    const tarifa = getVal('contacto-tarifa') || getVal('tarifa');
    const maquinas = getVal('contacto-maquinas') || getVal('maquinas');
    const equipo = getVal('equipo');
    const lugar = getVal('lugar');
    const distribuidora = getVal('contacto-distribuidora') || getVal('distribuidora');
    const potenciaKw = getVal('contacto-potencia') || getVal('potencia') || getVal('potencia_kw') || getVal('potencia_suministro');
    let comment = getVal('contacto-comentario') || getVal('comentario') || getVal('comment');

    /** @type {string[]} */
    const extraDetails = [];
    if (cargo) extraDetails.push(`Cargo: ${cargo}`);
    if (servicio) extraDetails.push(`Servicio de interés: ${servicio}`);
    if (tarifa) extraDetails.push(`Tarifa: ${tarifa}`);
    if (distribuidora) extraDetails.push(`Distribuidora: ${distribuidora}`);
    if (potenciaKw) extraDetails.push(`Potencia: ${potenciaKw} kW`);
    if (equipo) extraDetails.push(`Tipo de equipo: ${equipo}`);
    if (lugar) extraDetails.push(`Lugar: ${lugar}`);
    if (maquinas) extraDetails.push(`Máquinas / Variables: ${maquinas}`);
    extraDetails.push(...contexto.camposPropios);
    if (extraDetails.length > 0) {
        comment = comment ? `[${extraDetails.join(' | ')}]\n${comment}` : `[${extraDetails.join(' | ')}]`;
    }

    const fullName = `${getVal('contacto-nombre') || getVal('nombre') || getVal('name')} ${getVal('contacto-apellido') || getVal('apellido')}`.trim()
        || getVal('contacto-nombre') || getVal('nombre') || getVal('name') || 'Contacto Web';

    /** @type {import('../types.js').ContactSubmitPayload} */
    const data = {
        name: fullName,
        comment: comment || 'Consulta desde formulario web',
        email: getVal('contacto-email') || getVal('email') || null,
        phone: getVal('contacto-telefono') || getVal('telefono') || getVal('phone') || null,
        company: getVal('contacto-empresa') || getVal('empresa') || getVal('company') || null,
        geographicLocation: contexto.zonaElegida || contexto.dataset.localidad || contexto.dataset.industria || getVal('contacto-ubicacion') || getVal('ubicacion') || null,
        createdAt: contexto.createdAt,
        pageLocation: contexto.pageLocation,
        trafficSource: contexto.trafficSource,
        gclid: campaignData?.gclid || null,
        gbraid: campaignData?.gbraid || null,
        wbraid: campaignData?.wbraid || null,
        fbclid: campaignData?.fbclid || null,
        utmSource: campaignData?.utmSource || null,
        utmMedium: campaignData?.utmMedium || null,
        utmCampaign: campaignData?.utmCampaign || null,
        utmTerm: campaignData?.utmTerm || null,
        utmContent: campaignData?.utmContent || null,
        distribuidora: distribuidora || null,
        potenciaKw: potenciaKw || null,
        servicioInteres: servicio || null,
        leadSource: contexto.dataset.leadSource || 'formulario_contacto',
        website_url_hp: getVal('website_url_hp') || null,
        captchaToken: contexto.captchaToken || null,
        submissionKey: contexto.submissionKey,
        cookieConsent: contexto.cookieConsent
    };
    return data;
}

/** Mismo mínimo que `tiene_medio_de_contacto` en src/domain/leads/value_objects.py. */
const DIGITOS_MINIMOS_TELEFONO = 6;

/**
 * Qué falta o está mal antes de enviar. Hace falta un email o un teléfono; con uno alcanza.
 *
 * @template {{ tipo: string, valor: string, requerido: boolean }} C
 * @param {C[]} campos
 * @returns {{ campo: C, mensaje: string }[]} En el orden del formulario; vacío si se puede enviar.
 */
export function validarCampos(campos) {
    const vacio = (/** @type {C} */ c) => !c.valor.trim();
    const medios = campos.filter((c) => c.tipo === 'email' || c.tipo === 'tel');
    const sinContacto = medios.length > 0 && medios.every(vacio);
    /** @type {{ campo: C, mensaje: string }[]} */
    const errores = [];
    for (const campo of campos) {
        if (sinContacto && campo === medios[0]) {
            errores.push({
                campo,
                mensaje: medios.length > 1 ? 'Dejanos un email o un teléfono para poder responderte.' : 'Completá este dato para poder responderte.',
            });
        } else if (vacio(campo)) {
            if (campo.requerido) errores.push({ campo, mensaje: 'Completá este dato.' });
        } else if (campo.tipo === 'email' && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(campo.valor.trim())) {
            errores.push({ campo, mensaje: 'Revisá el email: tiene que ser como nombre@empresa.com.' });
        } else if (campo.tipo === 'tel' && campo.valor.replace(/\D/g, '').length < DIGITOS_MINIMOS_TELEFONO) {
            errores.push({ campo, mensaje: 'Revisá el teléfono: le faltan números.' });
        }
    }
    return errores;
}
