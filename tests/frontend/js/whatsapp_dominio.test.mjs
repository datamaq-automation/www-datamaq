// tests/frontend/js/whatsapp_dominio.test.mjs — node --test de la redacción del mensaje, sin DOM.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { cargar } from './cargar.mjs';

const { mensajeDeCampana } = await cargar('whatsapp/dominio.js');

test('sin datos de campaña se usa el mensaje recibido', () => {
    assert.equal(mensajeDeCampana(null, 'base'), 'base');
});

test('un clic de Google sin campaña tiene su propio texto', () => {
    assert.match(mensajeDeCampana(/** @type {any} */ ({ gclid: 'x' }), 'base'), /anuncio en Google/);
});
