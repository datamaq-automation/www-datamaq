// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Renderizado DOM seguro del widget del asistente DataMaq.
 */

/**
 * Agrega una burbuja de mensaje al contenedor de mensajes.
 * @param {HTMLElement} contenedor
 * @param {'bot' | 'usuario' | 'operador'} autor
 * @param {string} texto
 */
export function agregarBurbuja(contenedor, autor, texto) {
    const div = document.createElement('div');
    div.className = `c-asistente-msg c-asistente-msg--${autor}`;
    div.textContent = texto;
    contenedor.appendChild(div);
    contenedor.scrollTop = contenedor.scrollHeight;
}

/**
 * Pinta chips interactivos de opciones sugeridas por el bot.
 * @param {HTMLElement} contenedor
 * @param {import('./api.js').OpcionAsistente[]} opciones
 * @param {(etiqueta: string) => void} alElegir
 */
export function pintarOpciones(contenedor, opciones, alElegir) {
    contenedor.replaceChildren();
    for (const op of opciones) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'c-asistente-chip';
        btn.textContent = op.etiqueta;
        btn.addEventListener('click', () => alElegir(op.etiqueta));
        contenedor.appendChild(btn);
    }
}

/**
 * Pinta un formulario compacto de captura de contacto cuando el asistente deriva/cierra.
 * @param {HTMLElement} contenedor
 * @param {(datos: { nombre: string, email: string, celular: string, empresa: string }) => void} alEnviar
 */
export function pintarFormularioContacto(contenedor, alEnviar) {
    contenedor.replaceChildren();
    const form = document.createElement('form');
    form.className = 'c-asistente-contacto';

    const crearInput = (nombre, placeholder, requerido) => {
        const input = document.createElement('input');
        input.name = nombre;
        input.placeholder = placeholder;
        input.required = requerido;
        return input;
    };

    const inNombre = crearInput('nombre', 'Tu nombre *', true);
    const inContacto = crearInput('contacto', 'Teléfono o WhatsApp *', true);
    const inEmail = crearInput('email', 'Email (opcional)', false);
    const inEmpresa = crearInput('empresa', 'Empresa / Planta (opcional)', false);

    const btn = document.createElement('button');
    btn.type = 'submit';
    btn.className = 'c-asistente-panel__btn c-asistente-panel__btn--enviar';
    btn.textContent = 'Enviar datos de contacto';

    form.append(inNombre, inContacto, inEmail, inEmpresa, btn);
    form.addEventListener('submit', (ev) => {
        ev.preventDefault();
        alEnviar({
            nombre: inNombre.value.trim(),
            celular: inContacto.value.trim(),
            email: inEmail.value.trim(),
            empresa: inEmpresa.value.trim(),
        });
    });
    contenedor.appendChild(form);
}
