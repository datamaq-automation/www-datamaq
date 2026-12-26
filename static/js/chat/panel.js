// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Panel de chat propio: solo DOM. El texto ajeno entra siempre como texto, nunca como HTML.
 */

import { partesConEnlaces } from './dominio.js';

/** @typedef {import('./api.js').MensajeChat} MensajeChat */

/**
 * @template {Element} T
 * @param {ParentNode} raiz
 * @param {string} selector
 * @returns {T}
 */
const buscar = (raiz, selector) => {
    const elemento = raiz.querySelector(selector);
    if (!elemento) {
        throw new Error(`Falta ${selector} en el panel de chat`);
    }
    return /** @type {T} */ (elemento);
};

/**
 * @param {HTMLElement} panel
 */
export const elementosDelPanel = (panel) => ({
    panel,
    cerrar: /** @type {HTMLButtonElement} */ (buscar(panel, '[data-chat-cerrar]')),
    mensajes: /** @type {HTMLElement} */ (buscar(panel, '[data-chat-mensajes]')),
    opciones: /** @type {HTMLElement} */ (buscar(panel, '[data-chat-opciones]')),
    error: /** @type {HTMLElement} */ (buscar(panel, '[data-chat-error]')),
    whatsapp: /** @type {HTMLAnchorElement} */ (buscar(panel, '[data-chat-whatsapp]')),
    form: /** @type {HTMLFormElement} */ (buscar(panel, '[data-chat-form]')),
    campo: /** @type {HTMLTextAreaElement} */ (buscar(panel, '[data-chat-campo]')),
    archivo: /** @type {HTMLInputElement} */ (buscar(panel, '[data-chat-archivo]')),
});

/**
 * @param {string} url
 * @param {string} texto
 * @returns {HTMLAnchorElement}
 */
const crearEnlace = (url, texto) => {
    const enlace = document.createElement('a');
    enlace.href = url;
    enlace.target = '_blank';
    enlace.rel = 'noopener noreferrer';
    enlace.textContent = texto;
    return enlace;
};

/**
 * @param {number} segundos
 * @returns {string}
 */
const hora = (segundos) =>
    new Date(segundos * 1000).toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit', hour12: false });

/**
 * @param {MensajeChat} mensaje
 * @param {'enviando' | 'enviado'} estado
 * @returns {HTMLElement}
 */
export const crearBurbuja = (mensaje, estado) => {
    const propia = mensaje.autor === 'visitante';
    const burbuja = document.createElement('div');
    burbuja.className = `c-chat__burbuja${propia ? ' c-chat__burbuja--propia' : ''}`;
    const autor = document.createElement('span');
    autor.className = 'tw:sr-only';
    autor.textContent = propia ? 'Vos: ' : 'DataMaq: ';
    burbuja.append(autor);
    for (const parte of partesConEnlaces(mensaje.texto)) {
        burbuja.append(parte.enlace ? crearEnlace(parte.texto, parte.texto) : parte.texto);
    }
    for (const archivo of mensaje.archivos) {
        burbuja.append(archivo.url ? crearEnlace(archivo.url, `📎 ${archivo.nombre}`) : `📎 ${archivo.nombre}`);
    }
    const pie = document.createElement('span');
    pie.className = 'c-chat__pie';
    pie.textContent = hora(mensaje.enviado) + (propia ? { enviando: ' 🕓', enviado: ' ✓' }[estado] : '');
    burbuja.append(pie);
    return burbuja;
};

/**
 * Deja la burbuja con un botón para volver a intentar el envío.
 * @param {HTMLElement} burbuja
 * @param {string} texto
 * @param {() => void} alReintentar
 * @returns {void}
 */
export const marcarFallida = (burbuja, texto, alReintentar) => {
    const boton = document.createElement('button');
    boton.type = 'button';
    boton.className = 'c-chat__reintentar';
    boton.textContent = texto;
    boton.addEventListener('click', alReintentar, { once: true });
    burbuja.querySelector('.c-chat__pie')?.remove();
    burbuja.append(boton);
};

/**
 * @param {HTMLElement} burbuja
 * @param {boolean} permitido
 * @returns {void}
 */
export const permitirReintento = (burbuja, permitido) => {
    const boton = burbuja.querySelector('button');
    if (boton) {
        boton.disabled = !permitido;
    }
};

/**
 * La consulta quedó guardada por otro camino: el mensaje deja de pedir un reintento.
 * @param {HTMLElement} burbuja
 * @returns {void}
 */
export const marcarRecibida = (burbuja) => {
    burbuja.querySelector('.c-chat__reintentar')?.remove();
};

/**
 * Agrupa las burbujas seguidas del mismo autor: solo la primera lleva la punta.
 * @param {HTMLElement} contenedor
 * @returns {void}
 */
export const agrupar = (contenedor) => {
    /** @type {boolean | null} */
    let anterior = null;
    contenedor.querySelectorAll('.c-chat__burbuja').forEach((burbuja) => {
        const propia = burbuja.classList.contains('c-chat__burbuja--propia');
        burbuja.classList.toggle('c-chat__burbuja--primera', propia !== anterior);
        anterior = propia;
    });
};

/**
 * @param {HTMLElement} contenedor
 * @param {string[]} opciones
 * @param {(texto: string) => void} alElegir
 * @returns {void}
 */
export const pintarOpciones = (contenedor, opciones, alElegir) => {
    contenedor.replaceChildren(...opciones.map((texto) => {
        const boton = document.createElement('button');
        boton.type = 'button';
        boton.className = 'c-chat__opcion';
        boton.textContent = texto;
        boton.addEventListener('click', () => alElegir(texto));
        return boton;
    }));
};

/**
 * Hace crecer el campo con el texto, hasta el máximo del CSS.
 * @param {HTMLTextAreaElement} campo
 * @returns {void}
 */
export const ajustarAlto = (campo) => {
    campo.style.height = 'auto';
    campo.style.height = `${campo.scrollHeight}px`;
};
