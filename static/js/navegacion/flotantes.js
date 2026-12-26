// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview En celular, el botón flotante cede el lugar mientras tiene un campo o un botón debajo.
 */

const CONTROLES = 'main input:not([type="hidden"]), main select, main textarea, main button, main [data-cta], main [class*="btn-"]';

/**
 * Observa solo el rincón que ocupa el flotante: no hace falta medir en cada desplazamiento.
 * La regla que lo oculta está en Flotantes.css, y no rige con el aviso de cookies a la vista: en la primera visita el
 * botón faltaría al abrir casi todas las páginas.
 * @returns {void}
 */
export const initFlotantes = () => {
    /** @type {HTMLElement | null} */
    const flotantes = document.querySelector('.c-flotantes');
    const controles = document.querySelectorAll(CONTROLES);
    if (!flotantes || !controles.length || typeof IntersectionObserver !== 'function') {
        return;
    }
    const enCelular = window.matchMedia('(max-width: 767.98px)');
    /** @type {IntersectionObserver | undefined} */
    let observador;
    let rincon = '';

    const vigilar = () => {
        const caja = flotantes.getBoundingClientRect();
        const margenes = [caja.top, window.innerWidth - caja.right, window.innerHeight - caja.bottom, caja.left];
        const nuevo = enCelular.matches && caja.height ? margenes.map((m) => `${-Math.floor(m)}px`).join(' ') : '';
        if (nuevo === rincon) {
            return;
        }
        rincon = nuevo;
        observador?.disconnect();
        document.body.classList.remove('flotante-cede');
        if (!nuevo) {
            return;
        }
        /** @type {Set<Element>} */
        const debajo = new Set();
        observador = new IntersectionObserver((entradas) => {
            entradas.forEach(({ target, isIntersecting }) => (isIntersecting ? debajo.add(target) : debajo.delete(target)));
            document.body.classList.toggle('flotante-cede', debajo.size > 0);
        }, { rootMargin: nuevo });
        controles.forEach((control) => observador?.observe(control));
    };

    vigilar();
    window.addEventListener('resize', vigilar);
    // El aviso de cookies sube y baja al flotante.
    new MutationObserver(vigilar).observe(document.body, { attributeFilter: ['class', 'style'] });
};
