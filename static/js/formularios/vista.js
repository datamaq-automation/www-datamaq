// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Formulario de contacto: lectura y pintado del DOM.
 */

import { error as logError } from '../compartido/logger.js';

/**
 * El token de Turnstile es de un solo uso: sin reiniciar el widget, el reintento sale rechazado.
 * @param {HTMLFormElement} form
 * @returns {void}
 */
export function reiniciarAntiBot(form) {
    const widget = form.querySelector('.cf-turnstile');
    if (!widget || !window.turnstile) return;
    try {
        window.turnstile.reset(widget);
    } catch (error) {
        logError('[FormManager] No se pudo reiniciar Turnstile:', error);
    }
}

/**
 * @typedef {object} ReferenciasPasos
 * @property {HTMLElement[]} steps
 * @property {HTMLElement[]} stepperItems
 * @property {HTMLElement[]} stepperTriggers
 * @property {HTMLElement | null} progressFill
 * @property {HTMLElement | null} progressText
 * @property {HTMLElement | null} progressBar
 * @property {HTMLButtonElement | null} nextBtn
 * @property {HTMLButtonElement | null} prevBtn
 * @property {string} finalCtaText
 */

/**
 * @param {HTMLFormElement} form
 * @returns {(id: string) => string} Valor del campo con ese id o name; '' si no existe.
 */
export const lectorDeCampos = (form) => (id) => {
    const input = /** @type {HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement | null} */ (
        form.querySelector('#' + id) || form.querySelector(`[name="${id}"]`)
    );
    return input ? input.value : '';
};

/**
 * @param {HTMLFormElement} form
 * @param {(id: string) => string} getVal
 * @returns {string | null} Token de Turnstile.
 */
export function leerCaptcha(form, getVal) {
    const turnstileEl = form.querySelector('[name="cf-turnstile-response"]') || document.querySelector('[name="cf-turnstile-response"]');
    const captchaToken = (turnstileEl instanceof HTMLInputElement || turnstileEl instanceof HTMLTextAreaElement)
        ? turnstileEl.value
        : (getVal('cf-turnstile-response') || null);
    return captchaToken;
}

/**
 * La zona que la persona elige (campo visible) pesa más que el valor fijo de la
 * plantilla (data-localidad). Un input oculto no es una elección.
 *
 * @param {HTMLFormElement} form
 * @returns {string}
 */
export function leerZonaElegida(form) {
    const campoZona = /** @type {HTMLInputElement | HTMLSelectElement | null} */ (
        form.querySelector('#contacto-ubicacion') || form.querySelector('[name="ubicacion"]')
    );
    return campoZona && campoZona.type !== 'hidden' ? campoZona.value : '';
}

/**
 * Visibilidad de paneles, stepper, barra de progreso y botones para el paso indicado.
 *
 * @param {ReferenciasPasos} refs
 * @param {number} index
 * @returns {void}
 */
export function pintarPaso(refs, index) {
    // 1. Alternar visibilidad de paneles
    refs.steps.forEach((panel, i) => {
        if (i === index) {
            panel.classList.remove('is-hidden');
            panel.style.display = 'block';
        } else {
            panel.classList.add('is-hidden');
            panel.style.display = 'none';
        }
    });

    // 2. Sincronizar clases y accesibilidad en el stepper
    refs.stepperItems.forEach((item, i) => {
        const trigger = refs.stepperTriggers[i];
        if (i === index) {
            item.classList.add('is-active');
            item.classList.remove('is-completed');
            trigger?.setAttribute('aria-current', 'step');
        } else if (i < index) {
            item.classList.remove('is-active');
            item.classList.add('is-completed');
            trigger?.removeAttribute('aria-current');
        } else {
            item.classList.remove('is-active');
            item.classList.remove('is-completed');
            trigger?.removeAttribute('aria-current');
        }
    });

    // 3. Sincronizar barra y texto de progreso
    const percent = Math.round(((index + 1) / refs.steps.length) * 100);
    if (refs.progressFill) {
        refs.progressFill.style.width = `${percent}%`;
    }
    if (refs.progressBar) {
        refs.progressBar.setAttribute('aria-valuenow', (index + 1).toString());
    }
    if (refs.progressText) {
        refs.progressText.textContent = `Paso ${index + 1} de ${refs.steps.length}`;
    }

    // 4. Sincronizar botones de acción
    if (refs.prevBtn) {
        if (index === 0) {
            refs.prevBtn.classList.add('tw:hidden');
            refs.prevBtn.style.display = 'none';
        } else {
            refs.prevBtn.classList.remove('tw:hidden');
            refs.prevBtn.style.display = 'inline-flex';
        }
    }

    if (refs.nextBtn) {
        if (index === refs.steps.length - 1) {
            refs.nextBtn.textContent = refs.finalCtaText;
        } else {
            refs.nextBtn.textContent = 'Continuar →';
        }
    }
}

/**
 * @param {HTMLFormElement} form
 * @returns {void}
 */
export function pintarExito(form) {
    form.innerHTML = '<div class="tw:p-6 tw:bg-dm-surface tw:border tw:border-green-500/30 tw:rounded-xl tw:text-center"><p class="tw:text-green-400 tw:font-semibold tw:text-lg tw:mb-2">¡Consulta enviada con éxito!</p><p class="tw:text-dm-text-muted tw:text-sm">Agustín Bustos revisará tu consulta y te responderá en menos de 24 hs.</p></div>';
}

/**
 * @param {HTMLFormElement} form
 * @param {string} mensaje
 * @returns {void}
 */
export function pintarError(form, mensaje) {
    let errorMsg = form.querySelector('.c-contact__error-msg');
    if (!errorMsg) {
        errorMsg = document.createElement('p');
        errorMsg.className = 'c-contact__error-msg tw:text-red-400 tw:text-sm tw:mt-3 tw:text-center';
        form.querySelector('.c-contact__actions')?.appendChild(errorMsg);
    }
    errorMsg.textContent = mensaje;
}
