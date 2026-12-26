// SPDX-License-Identifier: AGPL-3.0-or-later
/** Si no se carga app.js o algo que importa, el botón del chat lleva a WhatsApp. No es un módulo a propósito. */
window.addEventListener(
    'error',
    (evento) => {
        if (!(evento.target instanceof HTMLScriptElement) || !evento.target.src.includes('/js/app.js')) return;
        /** @type {HTMLElement | null} */
        const boton = document.querySelector('.c-chat-fab');
        boton?.addEventListener('click', () => window.location.assign(`https://wa.me/${boton.dataset.whatsappPhone}`));
    },
    true,
);
