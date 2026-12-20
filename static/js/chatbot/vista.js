// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Chatbot de calificación: construcción del panel.
 */

const CLASE_OPCION =
    'tw:text-left tw:p-2.5 tw:rounded-xl tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 hover:tw:border-dm-accent-orange tw:text-xs tw:text-white tw:transition-colors';

/**
 * Un paso del chatbot: título y un botón por opción.
 *
 * @template {{ id: string, label: string }} T
 * @param {HTMLElement} body
 * @param {string} titulo
 * @param {ReadonlyArray<T>} opciones
 * @param {(opcion: T) => void} alElegir
 * @returns {void}
 */
export function pintarOpciones(body, titulo, opciones, alElegir) {
    const encabezado = document.createElement('p');
    encabezado.className = 'tw:text-xs tw:font-semibold tw:text-dm-text-0 tw:mb-2';
    encabezado.textContent = titulo;
    body.appendChild(encabezado);

    const list = document.createElement('div');
    list.className = 'tw:grid tw:grid-cols-1 tw:gap-2';
    opciones.forEach((op) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.dataset.chatbotOption = op.id;
        btn.className = CLASE_OPCION;
        btn.textContent = op.label;
        btn.addEventListener('click', () => alElegir(op));
        list.appendChild(btn);
    });
    body.appendChild(list);
}

/**
 * Respuesta a una consulta fuera de alcance, con botón para empezar de nuevo.
 *
 * @param {HTMLElement} body
 * @param {string} mensaje
 * @param {() => void} alVolver
 * @returns {void}
 */
export function pintarDescarte(body, mensaje, alVolver) {
    body.innerHTML = '';
    const box = document.createElement('div');
    box.className = 'tw:space-y-3 tw:text-sm tw:text-dm-text-muted';
    const p = document.createElement('p');
    p.className = 'tw:text-white tw:font-semibold';
    p.textContent = 'Gracias por tu consulta.';
    const p2 = document.createElement('p');
    p2.textContent = mensaje;
    const resetBtn = document.createElement('button');
    resetBtn.type = 'button';
    resetBtn.className = 'tw:btn tw:btn-outline tw:text-xs tw:w-full';
    resetBtn.textContent = 'Volver a consultar';
    resetBtn.addEventListener('click', alVolver);
    box.append(p, p2, resetBtn);
    body.appendChild(box);
}

/**
 * Último paso: formulario de datos de contacto.
 *
 * @param {HTMLElement} body
 * @param {(datos: FormData) => void} alEnviar
 * @returns {void}
 */
export function pintarFormulario(body, alEnviar) {
    const form = document.createElement('form');
    form.className = 'tw:space-y-2.5';
    form.innerHTML = `
        <p class="tw:text-xs tw:font-semibold tw:text-dm-text-0">Paso 4/4 · Dejanos tus datos para cotizar a medida</p>
        <input type="text" name="website_url_hp" class="tw:hidden" tabindex="-1" autocomplete="off" value="">
        <input type="text" name="name" required placeholder="Nombre y Apellido *" class="tw:w-full tw:px-3 tw:py-2 tw:rounded-lg tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 tw:text-xs tw:text-white">
        <input type="tel" name="phone" required placeholder="Teléfono / WhatsApp *" class="tw:w-full tw:px-3 tw:py-2 tw:rounded-lg tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 tw:text-xs tw:text-white">
        <input type="text" name="company" placeholder="Empresa / Planta" class="tw:w-full tw:px-3 tw:py-2 tw:rounded-lg tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 tw:text-xs tw:text-white">
        <input type="email" name="email" placeholder="Email corporativo (opcional)" class="tw:w-full tw:px-3 tw:py-2 tw:rounded-lg tw:bg-dm-bg-0 tw:border tw:border-dm-border-0 tw:text-xs tw:text-white">
        <button type="submit" class="tw:w-full tw:btn tw:btn-primary tw:text-xs tw:font-bold tw:py-2.5">Enviar consulta calificada</button>
        `;
    form.addEventListener('submit', (ev) => {
        ev.preventDefault();
        alEnviar(new FormData(form));
    });
    body.appendChild(form);
}
