// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Menú de navegación en celular: abre y cierra el mismo <nav> que en escritorio es la barra.
 */

/** Oculta los botones flotantes mientras el menú está abierto (regla en Flotantes.css). */
const CLASE_ABIERTO = 'offcanvas-open';

/**
 * @returns {void}
 */
export function initMenuCelular() {
    /** @type {HTMLButtonElement | null} */
    const boton = document.querySelector('[data-component="menu-celular"]');
    const menu = document.getElementById(boton?.getAttribute('aria-controls') || '');
    if (!boton || !menu) return;

    /**
     * @param {boolean} abierto
     * @returns {void}
     */
    const pintar = (abierto) => {
        boton.setAttribute('aria-expanded', String(abierto));
        menu.classList.toggle('is-abierto', abierto);
        document.body.classList.toggle(CLASE_ABIERTO, abierto);
    };
    const estaAbierto = () => boton.getAttribute('aria-expanded') === 'true';

    boton.addEventListener('click', () => pintar(!estaAbierto()));
    // Un ancla de la misma página no recarga: sin esto el menú quedaría encima del destino.
    menu.addEventListener('click', (evento) => {
        if (evento.target instanceof Element && evento.target.closest('a')) pintar(false);
    });
    document.addEventListener('keydown', (evento) => {
        if (evento.key === 'Escape' && estaAbierto()) {
            pintar(false);
            boton.focus();
        }
    });
    // Tocar afuera o salir con Tab también lo cierra.
    const cerrarSiEsAfuera = (/** @type {Event} */ evento) => {
        const destino = evento.target;
        if (estaAbierto() && destino instanceof Node && !menu.contains(destino) && !boton.contains(destino)) {
            pintar(false);
        }
    };
    document.addEventListener('pointerdown', cerrarSiEsAfuera);
    document.addEventListener('focusin', cerrarSiEsAfuera);
}
