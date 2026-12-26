// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Chat propio: abre el panel, manda lo que escribe la persona y trae las respuestas.
 * Se descarga recién con el primer clic en un botón de chat.
 */

import { enviarArchivo, enviarTexto, ErrorDeChat, leerMensajes } from './api.js';
import { archivoAdmitido, esperaEntreLecturas } from './dominio.js';
import { agrupar, ajustarAlto, crearBurbuja, elementosDelPanel, marcarFallida, marcarRecibida, permitirReintento, pintarOpciones } from './panel.js';

/** @typedef {import('./api.js').MensajeChat} MensajeChat */
/** @typedef {import('./api.js').Envio} Envio */
/** @typedef {{ texto: string, desde: number }} Pendiente */

/** Diferencia tolerada entre el reloj del celular y el del CRM. */
const DESFASE_S = 120;

/**
 * @param {HTMLElement} panel
 * @param {{
 *   boton: HTMLElement,
 *   origen: () => Record<string, string>,
 *   alRegistrar: (conversacion: number) => void
 * }} opciones
 * @returns {{ alternar: () => void, abrir: () => void }}
 */
export const crearConversacion = (panel, { boton, origen, alRegistrar }) => {
    const ui = elementosDelPanel(panel);
    const textos = panel.dataset;
    const enCelular = window.matchMedia('(max-width: 767.98px)');
    /** @type {Set<number>} */
    const vistos = new Set();
    /** Burbujas que no se enviaron, con su texto y su hora. Mientras quede alguna, el aviso y WhatsApp siguen a la vista. @type {Map<HTMLElement, Pendiente>} */
    const fallidas = new Map();
    /** Las que se guardaron sin el CRM. Pueden llegar igual, más tarde. @type {Map<HTMLElement, Pendiente>} */
    const registradas = new Map();
    /** Contacto de una consulta que se guardó sin el CRM: lo que se escriba después también se puede guardar. */
    let contactoRegistrado = '';
    /** Los textos salen de a uno: si el primero falla, el que sigue lo lleva como pendiente. @type {Promise<unknown>} */
    let ultimoTexto = Promise.resolve();
    let enviosEnCurso = 0;
    let ultimaNovedad = Date.now();
    let historialLeido = false;
    /** @type {ReturnType<typeof setTimeout> | undefined} */
    let proximaLectura;
    /** @type {HTMLElement} */
    let volverA = boton;

    const abierto = () => !panel.hidden;
    const irAlFinal = () => { ui.mensajes.scrollTop = ui.mensajes.scrollHeight; };

    /**
     * Al recuperarse borra solo su propio aviso: el de un archivo no admitido sigue hasta la próxima acción.
     * @param {boolean} falla
     */
    const mostrarFalla = (falla) => {
        const aviso = textos.errorConexion ?? '';
        if (falla) {
            // Si ya se explicó por qué no salió un mensaje, eso dice más que «sin conexión».
            ui.error.textContent = (fallidas.size && ui.error.textContent) || aviso;
        } else if (ui.error.textContent === aviso || (!fallidas.size && ui.error.textContent === textos.errorCaido)) {
            ui.error.textContent = '';
        }
        ui.whatsapp.hidden = !falla && !fallidas.size;
    };

    /**
     * El CRM no responde, pero la consulta quedó guardada: ya no hace falta reintentar los mensajes que incluyó.
     * @param {HTMLElement[]} incluidas
     */
    const avisarRegistrada = (incluidas) => {
        incluidas.forEach((burbuja) => {
            marcarRecibida(burbuja);
            const pendiente = fallidas.get(burbuja);
            if (pendiente) {
                registradas.set(burbuja, pendiente);
            }
            fallidas.delete(burbuja);
        });
        ui.mensajes.append(crearBurbuja({
            id: 0,
            autor: 'datamaq',
            texto: textos.registrada ?? '',
            enviado: Date.now() / 1000,
            opciones: [],
            archivos: [],
            marca: '',
        }, 'enviado'));
    };

    /**
     * El CRM recibió el mensaje, pero contestó tarde: reintentarlo lo mandaría dos veces, y ya se ve la copia que llegó.
     * @param {MensajeChat} m
     */
    const quitarDemorada = (m) => {
        if (m.autor !== 'visitante' || !m.texto) {
            return;
        }
        for (const grupo of [fallidas, registradas]) {
            const demorada = [...grupo].find(([, { texto, desde }]) => texto === m.texto && m.enviado > desde - DESFASE_S);
            if (demorada) {
                grupo.delete(demorada[0]);
                demorada[0].remove();
                return;
            }
        }
    };

    /** @param {number | null} conversacion @param {MensajeChat[]} mensajes */
    const mostrar = (conversacion, mensajes) => {
        const nuevos = mensajes.filter((m) => !vistos.has(m.id));
        if (!nuevos.length) {
            return;
        }
        nuevos.forEach((m) => {
            vistos.add(m.id);
            quitarDemorada(m);
            ui.mensajes.append(crearBurbuja(m, 'enviado'));
            // Lo que ya estaba en el historial se midió cuando pasó.
            if (historialLeido && m.marca === 'consulta_registrada' && conversacion) {
                alRegistrar(conversacion);
            }
        });
        const ultimo = mensajes[mensajes.length - 1];
        pintarOpciones(ui.opciones, ultimo.autor === 'datamaq' ? ultimo.opciones : [], mandarTexto);
        ultimaNovedad = Date.now();
        agrupar(ui.mensajes);
        irAlFinal();
    };

    const leer = async () => {
        clearTimeout(proximaLectura);
        // Con un envío en curso se espera: su mensaje llegaría por los dos lados y se vería repetido.
        if (!enviosEnCurso && !document.hidden) {
            try {
                const { conversacion, mensajes } = await leerMensajes(!historialLeido);
                if (!enviosEnCurso) {
                    mostrar(conversacion, mensajes);
                    if (!historialLeido && !mensajes.length) {
                        pintarOpciones(ui.opciones, JSON.parse(textos.opcionesIniciales || '[]'), mandarTexto);
                        agrupar(ui.mensajes);
                        irAlFinal();
                    }
                    historialLeido = true;
                }
                mostrarFalla(false);
            } catch {
                mostrarFalla(true);
            }
        }
        programar();
    };

    const programar = () => {
        clearTimeout(proximaLectura);
        if (abierto()) {
            proximaLectura = setTimeout(leer, esperaEntreLecturas(Date.now() - ultimaNovedad));
        }
    };

    /**
     * Muestra el mensaje al instante y lo confirma cuando responde el servidor.
     * @param {{ texto: string, archivo?: string }} contenido
     * @param {() => Promise<Envio & { incluidas?: HTMLElement[] }>} enviar
     */
    const mandar = async ({ texto, archivo }, enviar) => {
        /** @type {MensajeChat} */
        const provisorio = {
            id: 0,
            autor: 'visitante',
            texto,
            enviado: Date.now() / 1000,
            opciones: [],
            archivos: archivo ? [{ nombre: archivo, url: '' }] : [],
            marca: '',
        };
        ui.error.textContent = '';
        const burbuja = crearBurbuja(provisorio, 'enviando');
        ui.mensajes.append(burbuja);
        pintarOpciones(ui.opciones, [], mandarTexto);
        agrupar(ui.mensajes);
        irAlFinal();
        enviosEnCurso += 1;
        try {
            const { mensaje, registrada, contacto, incluidas = [] } = await enviar();
            if (mensaje) {
                vistos.add(mensaje.id);
            }
            const enviada = crearBurbuja(mensaje ?? provisorio, 'enviado');
            burbuja.replaceWith(enviada);
            if (registrada) {
                contactoRegistrado = contacto ?? '';
                registradas.set(enviada, { texto, desde: provisorio.enviado });
                avisarRegistrada(incluidas);
            }
            mostrarFalla(false);
        } catch (error) {
            fallidas.set(burbuja, { texto, desde: provisorio.enviado });
            ui.error.textContent = (error instanceof ErrorDeChat && error.sinChat && textos.errorCaido) || '';
            marcarFallida(burbuja, textos.errorEnvio ?? '', () => {
                fallidas.delete(burbuja);
                burbuja.remove();
                mandar({ texto, archivo }, enviar);
            });
            ui.whatsapp.hidden = false;
        } finally {
            enviosEnCurso -= 1;
            ultimaNovedad = Date.now();
            agrupar(ui.mensajes);
            irAlFinal();
            // Tras una falla se lee enseguida: puede que el mensaje sí haya llegado.
            if (fallidas.has(burbuja) && abierto()) {
                leer();
            } else {
                programar();
            }
        }
    };

    /** @param {string} texto */
    const mandarTexto = (texto) => {
        mandar({ texto }, () => {
            const envio = ultimoTexto.then(async () => {
                const incluidas = [...fallidas].filter(([, { texto: anterior }]) => anterior).slice(-5);
                const burbujas = incluidas.map(([burbuja]) => burbuja);
                // Este envío ya las lleva: reintentarlas mientras tanto las registraría dos veces.
                burbujas.forEach((burbuja) => permitirReintento(burbuja, false));
                try {
                    const pendientes = incluidas.map(([, { texto: anterior }]) => anterior);
                    return { ...await enviarTexto(texto, origen(), pendientes, contactoRegistrado), incluidas: burbujas };
                } finally {
                    burbujas.forEach((burbuja) => permitirReintento(burbuja, true));
                }
            });
            // Una vuelta más, para que el siguiente encuentre anotada la falla de este.
            ultimoTexto = envio.catch(() => undefined).then(() => new Promise((listo) => { setTimeout(listo); }));
            return envio;
        });
    };

    /** El teclado del celular achica la parte visible, no la página: el panel sigue a la parte visible. */
    const seguirTeclado = () => {
        const vista = window.visualViewport;
        if (vista && enCelular.matches) {
            panel.style.setProperty('--chat-alto', `${vista.height}px`);
            panel.style.top = `${vista.offsetTop}px`;
        } else {
            panel.style.removeProperty('--chat-alto');
            panel.style.top = '';
        }
    };

    const ocultar = () => {
        if (!abierto()) {
            return;
        }
        panel.hidden = true;
        clearTimeout(proximaLectura);
        boton.setAttribute('aria-expanded', 'false');
        document.documentElement.classList.remove('con-chat-abierto');
        volverA.focus();
    };

    /** En celular, abrir agrega una entrada al historial: así «atrás» cierra el chat y no abandona la página. */
    const cerrar = () => {
        if (window.history.state?.chat) {
            window.history.back();
        }
        ocultar();
    };

    const abrir = () => {
        if (abierto()) {
            return;
        }
        volverA = document.activeElement instanceof HTMLElement && document.activeElement !== document.body
            ? document.activeElement : boton;
        panel.hidden = false;
        boton.setAttribute('aria-expanded', 'true');
        document.documentElement.classList.add('con-chat-abierto');
        panel.setAttribute('aria-modal', String(enCelular.matches));
        if (enCelular.matches) {
            window.history.pushState({ chat: true }, '');
        }
        seguirTeclado();
        // En celular no se enfoca el campo: abriría el teclado y taparía el aviso y lo ya conversado.
        (enCelular.matches ? ui.mensajes : ui.campo).focus();
        irAlFinal();
        ultimaNovedad = Date.now();
        leer();
    };

    ui.cerrar.addEventListener('click', cerrar);
    window.addEventListener('popstate', ocultar);
    window.visualViewport?.addEventListener('resize', seguirTeclado);
    window.visualViewport?.addEventListener('scroll', seguirTeclado);
    document.addEventListener('visibilitychange', () => {
        if (!document.hidden && abierto()) {
            leer();
        }
    });
    panel.addEventListener('keydown', (evento) => {
        if (evento.key === 'Escape') {
            cerrar();
        } else if (evento.key === 'Tab' && enCelular.matches) {
            retenerFoco(evento, panel);
        }
    });
    ui.form.addEventListener('submit', (evento) => {
        evento.preventDefault();
        const texto = ui.campo.value.trim();
        if (texto) {
            ui.campo.value = '';
            ajustarAlto(ui.campo);
            ui.campo.focus();
            mandarTexto(texto);
        }
    });
    ui.campo.addEventListener('input', () => ajustarAlto(ui.campo));
    ui.campo.addEventListener('keydown', (evento) => {
        if (evento.key === 'Enter' && !evento.shiftKey && !evento.isComposing) {
            evento.preventDefault();
            ui.form.requestSubmit();
        }
    });
    ui.archivo.addEventListener('change', () => {
        const archivo = ui.archivo.files?.[0];
        ui.archivo.value = '';
        if (!archivo) {
            return;
        }
        const admitido = archivoAdmitido(archivo);
        ui.error.textContent = admitido ? '' : textos.errorArchivo ?? '';
        if (admitido) {
            mandar({ texto: '', archivo: archivo.name }, () => enviarArchivo(archivo, origen()));
        }
    });

    return { abrir, alternar: () => (abierto() ? cerrar() : abrir()) };
};

/**
 * A pantalla completa, Tab no puede llevar a lo que quedó tapado.
 * @param {KeyboardEvent} evento
 * @param {HTMLElement} panel
 * @returns {void}
 */
const retenerFoco = (evento, panel) => {
    /** @type {HTMLElement[]} */
    const enfocables = [...panel.querySelectorAll(/** @type {'button'} */ ('button, a[href], input, textarea, [tabindex="0"]'))]
        .filter((e) => e.getClientRects().length > 0);
    const [primero] = enfocables;
    const ultimo = enfocables[enfocables.length - 1];
    if (evento.shiftKey && document.activeElement === primero) {
        evento.preventDefault();
        ultimo.focus();
    } else if (!evento.shiftKey && document.activeElement === ultimo) {
        evento.preventDefault();
        primero.focus();
    }
};
