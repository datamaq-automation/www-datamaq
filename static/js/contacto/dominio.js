// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Contacto directo (correo y teléfono): lógica pura, sin DOM.
 */

/**
 * @param {string} usuario
 * @param {string} dominio
 * @returns {string}
 */
export const armarCorreo = (usuario, dominio) => `${usuario}@${dominio}`;

/**
 * @param {string} href - href de un enlace mailto:.
 * @returns {string}
 */
export const correoDeHref = (href) => href.replace('mailto:', '').split('?')[0].trim() || 'info@datamaq.com.ar';

/**
 * @param {string} href - href de un enlace tel:.
 * @returns {string}
 */
export const telefonoDeHref = (href) => href.replace('tel:', '').trim() || '+54 11 5629 7160';

/**
 * Reconoce si un texto copiado es un dato de contacto de DataMaq.
 *
 * @param {string} seleccion - En minúsculas y sin espacios alrededor.
 * @returns {{ accion: 'email_copy' | 'phone_copy', valor: string } | null}
 */
export const clasificarCopia = (seleccion) => {
    if (seleccion.includes('datamaq.com.ar') || seleccion.includes('info@datamaq')) {
        return { accion: 'email_copy', valor: 'info@datamaq.com.ar' };
    }
    if (seleccion.includes('56297160') || seleccion.includes('5629 7160') || seleccion.includes('5629-7160')) {
        return { accion: 'phone_copy', valor: '+54 11 5629 7160' };
    }
    return null;
};
