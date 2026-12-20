// tests/frontend/js/whatsapp_dynamic_message.test.mjs — node --test del mensaje de WhatsApp por campaña (datamaq#268).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test } from 'node:test';

// El módulo importa './logger.js' y el package.json es commonjs: se carga como data URL, como en las pruebas de Python.
const fuente = fs
    .readFileSync(new URL('../../../static/js/modules/WhatsAppDynamicMessage.js', import.meta.url), 'utf8')
    .replace("import { warn as logWarn } from '../compartido/logger.js';", 'const logWarn = () => {};');
const { buildDynamicWhatsAppMessage } = await import(
    'data:text/javascript;base64,' + Buffer.from(fuente).toString('base64')
);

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
