// tests/frontend/js/formularios.test.mjs — node --test del armado del payload del formulario.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { cargar } from './cargar.mjs';

const { armarPayload, generarClaveEnvio } = await cargar('formularios/dominio.js');

const contexto = {
    campaignData: null, captchaToken: null, zonaElegida: '', dataset: { localidad: 'Pilar' },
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

test('la clave de envío es un UUID v4', () => {
    assert.match(generarClaveEnvio(), /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
});

test('equipo y lugar van al detalle, sin ocupar distribuidora ni tarifa', () => {
    const datos = armarPayload(leer({ equipo: 'Split', lugar: 'Oficina' }), contexto);
    assert.equal(datos.comment, '[Tipo de equipo: Split | Lugar: Oficina]');
    assert.equal(datos.distribuidora, null);
});
