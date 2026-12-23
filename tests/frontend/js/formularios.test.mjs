// tests/frontend/js/formularios.test.mjs — node --test del armado del payload del formulario.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { cargar } from './cargar.mjs';

const { armarPayload, generarClaveEnvio } = await cargar('formularios/dominio.js');

const contexto = {
    campaignData: null, captchaToken: null, zonaElegida: '', camposPropios: [], dataset: { localidad: 'Pilar' },
    createdAt: 'f', pageLocation: 'u', trafficSource: 'directo', submissionKey: 'k', cookieConsent: 'pending',
};
const leer = (/** @type {Record<string, string>} */ campos) => (/** @type {string} */ id) => campos[id] || '';

test('sin campos quedan los valores por defecto', () => {
    const datos = armarPayload(leer({}), contexto);
    assert.equal(datos.name, 'Contacto Web');
    assert.equal(datos.comment, 'Consulta desde formulario web');
    assert.equal(datos.geographicLocation, 'Pilar');
    assert.equal(datos.leadSource, 'formulario_contacto');
});

test('los detalles se anteponen al comentario y la zona elegida pesa más', () => {
    const datos = armarPayload(leer({ cargo: 'Jefe', potencia: '80', comentario: 'hola' }), { ...contexto, zonaElegida: 'Tigre' });
    assert.equal(datos.comment, '[Cargo: Jefe | Potencia: 80 kW]\nhola');
    assert.equal(datos.geographicLocation, 'Tigre');
});

test('los campos propios de una landing van al comentario con su nombre', () => {
    const datos = armarPayload(leer({ comentario: 'hola' }), { ...contexto, camposPropios: ['Tipo de Proyecto: TGBT'] });
    assert.equal(datos.comment, '[Tipo de Proyecto: TGBT]\nhola');
});

test('la clave de envío es un UUID v4', () => {
    assert.match(generarClaveEnvio(), /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
});

test('equipo y lugar van al detalle, sin ocupar distribuidora ni tarifa', () => {
    const datos = armarPayload(leer({ equipo: 'Split', lugar: 'Oficina' }), contexto);
    assert.equal(datos.comment, '[Tipo de equipo: Split | Lugar: Oficina]');
    assert.equal(datos.distribuidora, null);
});

const { validarCampos } = await cargar('formularios/dominio.js');
const campo = (/** @type {string} */ tipo, /** @type {string} */ valor, requerido = false) => ({ tipo, valor, requerido });

test('sin email ni teléfono el error va al primero de los dos y nombra ambos', () => {
    const campos = [campo('text', 'Ana'), campo('email', ' '), campo('tel', '')];
    const errores = validarCampos(campos);
    assert.equal(errores.length, 1);
    assert.equal(errores[0].campo, campos[1]);
    assert.match(errores[0].mensaje, /email.*teléfono/i);
});

test('con un solo medio de contacto alcanza', () => {
    assert.deepEqual(validarCampos([campo('email', 'a@b.co'), campo('tel', '')]), []);
    assert.deepEqual(validarCampos([campo('email', ''), campo('tel', '11 5555-0000')]), []);
});

test('un medio mal escrito se avisa aunque el otro esté bien', () => {
    const campos = [campo('email', 'a@b'), campo('tel', '11 5555-0000')];
    assert.deepEqual(validarCampos(campos).map((e) => e.campo), [campos[0]]);
    assert.equal(validarCampos([campo('tel', '123')]).length, 1);
});

test('los obligatorios vacíos dan un error cada uno, sin repetir el del contacto', () => {
    const campos = [campo('text', '', true), campo('tel', '', true)];
    assert.deepEqual(validarCampos(campos).map((e) => e.campo), campos);
});

test('un formulario sin medios de contacto no exige lo que no pregunta', () => {
    assert.deepEqual(validarCampos([campo('text', '')]), []);
});
