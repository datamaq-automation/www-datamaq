// tests/frontend/js/whatsapp_dynamic_message.test.mjs — node --test del mensaje de WhatsApp por campaña (datamaq#268).
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { cargar } from './cargar.mjs';

const { buildDynamicWhatsAppMessage } = await cargar('whatsapp/arranque.js');

const DEFECTO = 'Mensaje por defecto de la página.';

function conUrl(search) {
    globalThis.window = { location: { search } };
    globalThis.sessionStorage = { setItem: () => {}, getItem: () => null };
}

test('sin parámetros de campaña devuelve el mensaje de la página', () => {
    conUrl('');
    assert.equal(buildDynamicWhatsAppMessage(DEFECTO), DEFECTO);
});

test('una serie de LinkedIn se resuelve por prefijo, con cualquier número', () => {
    conUrl('?utm_source=linkedin&utm_medium=social&utm_campaign=anatomia-reemplazo-112');
    assert.match(buildDynamicWhatsAppMessage(DEFECTO), /reemplazo de equipos/);
});

test('una campaña de la tabla usa su texto', () => {
    conUrl('?utm_campaign=manifiesto');
    assert.match(buildDynamicWhatsAppMessage(DEFECTO), /manifiesto de DataMaq/);
});

test('una campaña desconocida con medio social no se vuelve un texto vacío', () => {
    conUrl('?utm_source=instagram&utm_medium=social&utm_campaign=algo-nuevo');
    const mensaje = buildDynamicWhatsAppMessage(DEFECTO);
    assert.match(mensaje, /publicación sobre Algo Nuevo/);
});
