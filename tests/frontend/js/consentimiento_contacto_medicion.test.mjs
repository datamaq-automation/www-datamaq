// tests/frontend/js/consentimiento_contacto_medicion.test.mjs — node --test de los dominios de consentimiento, contacto y medición.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { cargar } from './cargar.mjs';

const { accionAlIniciar } = await cargar('consentimiento/dominio.js');
const { armarCorreo, clasificarCopia, correoDeHref, telefonoDeHref } = await cargar('contacto/dominio.js');
const { esEntornoLocal, hayConsentDefault } = await cargar('medicion/dominio.js');

test('sin decisión se pregunta, aceptado se carga y rechazado no hace nada', () => {
    assert.equal(accionAlIniciar(null), 'preguntar');
    assert.equal(accionAlIniciar('accepted'), 'cargar');
    assert.equal(accionAlIniciar('rejected'), 'nada');
});

test('el correo y el teléfono se leen del href', () => {
    assert.equal(armarCorreo('info', 'datamaq.com.ar'), 'info@datamaq.com.ar');
    assert.equal(correoDeHref('mailto:a@b.com?subject=x'), 'a@b.com');
    assert.equal(telefonoDeHref('tel:+5411'), '+5411');
});

test('solo se registra la copia de un dato de contacto propio', () => {
    assert.equal(clasificarCopia('info@datamaq.com.ar')?.accion, 'email_copy');
    assert.equal(clasificarCopia('11 5629-7160')?.accion, 'phone_copy');
    assert.equal(clasificarCopia('otra cosa'), null);
});

test('localhost es entorno local y el consent default se detecta en el dataLayer', () => {
    assert.equal(esEntornoLocal('localhost'), true);
    assert.equal(esEntornoLocal('datamaq.com.ar'), false);
    assert.equal(hayConsentDefault([{ 0: 'consent', 1: 'default' }]), true);
    assert.equal(hayConsentDefault([{ 0: 'consent', 1: 'update' }]), false);
});
