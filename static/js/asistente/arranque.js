// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Orquestador del widget conversacional (texto + audio WAV + Chatwoot WS) de DataMaq.
 */

import {
    conectarWebSocketAsistente,
    enviarAudioWav,
    enviarContactoAsistente,
    enviarMensajeTexto,
    iniciarConversacion,
} from './api.js';
import { crearGrabadorWav } from './audio_wav.js';
import { agregarBurbuja, pintarFormularioContacto, pintarOpciones } from './vista.js';

const CLAVE_SESION = 'dm_asistente_sesion_id';

/**
 * Inicializa el widget conversacional si está presente en el DOM.
 */
export function initAsistenteWidget() {
    /** @type {HTMLButtonElement | null} */
    const fab = document.querySelector('[data-component="asistente-fab"]');
    const panel = document.getElementById('dm-asistente-panel');
    const cerrarBtn = document.getElementById('dm-asistente-cerrar');
    const mensajesEl = document.getElementById('dm-asistente-mensajes');
    const opcionesEl = document.getElementById('dm-asistente-opciones');
    const contactoEl = document.getElementById('dm-asistente-contacto');
    const enviarBtn = document.getElementById('dm-asistente-enviar');
    const inputEl = /** @type {HTMLInputElement | null} */ (document.getElementById('dm-asistente-input'));
    const audioBtn = document.getElementById('dm-asistente-audio');

    if (!fab || !panel || !mensajesEl || !opcionesEl || !contactoEl || !enviarBtn || !inputEl) {
        return;
    }

    /** @type {string | null} */
    let sesionId = sessionStorage.getItem(CLAVE_SESION);
    /** @type {WebSocket | null} */
    let ws = null;
    let grabando = false;
    const grabador = crearGrabadorWav();

    const manejarTurno = (/** @type {import('./api.js').TurnoAsistente} */ turno) => {
        agregarBurbuja(mensajesEl, 'bot', turno.mensaje);
        pintarOpciones(opcionesEl, turno.opciones ?? [], (etiqueta) => {
            void enviarTexto(etiqueta);
        });
        if (turno.estado === 'contacto' || turno.estado === 'derivada') {
            pintarFormularioContacto(contactoEl, async (datos) => {
                if (!sesionId) {
                    return;
                }
                try {
                    const res = await enviarContactoAsistente(sesionId, {
                        ...datos,
                        pagina: window.location.href,
                    });
                    contactoEl.replaceChildren();
                    agregarBurbuja(mensajesEl, 'bot', res.mensaje);
                } catch (_) {
                    agregarBurbuja(mensajesEl, 'bot', 'No se pudo guardar el contacto. Probá por WhatsApp.');
                }
            });
        } else {
            contactoEl.replaceChildren();
        }
    };

    const asegurarSesion = async () => {
        if (!sesionId) {
            const turno = await iniciarConversacion();
            sesionId = turno.id;
            sessionStorage.setItem(CLAVE_SESION, sesionId);
            manejarTurno(turno);
        }
        if (sesionId && !ws) {
            ws = conectarWebSocketAsistente(sesionId, (payload) => {
                if (payload.contenido) {
                    agregarBurbuja(mensajesEl, 'operador', payload.contenido);
                }
            });
        }
    };

    const enviarTexto = async (/** @type {string} */ texto) => {
        const limpio = texto.trim();
        if (!limpio) {
            return;
        }
        agregarBurbuja(mensajesEl, 'usuario', limpio);
        inputEl.value = '';
        try {
            await asegurarSesion();
            if (!sesionId) {
                return;
            }
            const turno = await enviarMensajeTexto(sesionId, limpio);
            manejarTurno(turno);
        } catch (_) {
            agregarBurbuja(mensajesEl, 'bot', 'Error de conexión con el asistente. Podés escribirnos por WhatsApp.');
        }
    };

    const estaAbierto = () => !panel.hasAttribute('hidden');
    // El foco vuelve al botón: si se ocultara con el panel, quien usa teclado perdería su lugar en la página.
    const cerrar = () => {
        panel.setAttribute('hidden', '');
        fab.setAttribute('aria-expanded', 'false');
        fab.focus();
    };

    fab.addEventListener('click', () => {
        if (estaAbierto()) {
            cerrar();
        } else {
            panel.removeAttribute('hidden');
            fab.setAttribute('aria-expanded', 'true');
            inputEl.focus();
            void asegurarSesion().catch(() => {});
        }
    });

    cerrarBtn?.addEventListener('click', cerrar);
    document.addEventListener('keydown', (ev) => {
        if (ev.key === 'Escape' && estaAbierto()) {
            cerrar();
        }
    });

    enviarBtn.addEventListener('click', () => {
        void enviarTexto(inputEl.value);
    });

    inputEl.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter') {
            ev.preventDefault();
            void enviarTexto(inputEl.value);
        }
    });

    audioBtn?.addEventListener('click', async () => {
        if (!grabando) {
            try {
                await asegurarSesion();
                await grabador.iniciar();
                grabando = true;
                audioBtn.classList.add('c-asistente-panel__btn--grabando');
                audioBtn.textContent = 'Detener';
                audioBtn.setAttribute('aria-label', 'Detener grabación');
            } catch (_) {
                agregarBurbuja(mensajesEl, 'bot', 'No pudimos acceder al micrófono.');
            }
            return;
        }
        grabando = false;
        audioBtn.classList.remove('c-asistente-panel__btn--grabando');
        audioBtn.textContent = 'Audio';
        audioBtn.setAttribute('aria-label', 'Grabar audio');
        try {
            const wav = await grabador.detener();
            if (!wav || !sesionId) {
                return;
            }
            agregarBurbuja(mensajesEl, 'usuario', '[Audio enviado]');
            const turno = await enviarAudioWav(sesionId, wav);
            manejarTurno(turno);
        } catch (_) {
            agregarBurbuja(mensajesEl, 'bot', 'No se pudo procesar el audio. Probá escribiendo tu consulta.');
        }
    });
}
