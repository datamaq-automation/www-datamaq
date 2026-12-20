// tests/frontend/js/chat.test.mjs — node --test de los dominios del chat y del chatbot.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { cargar } from './cargar.mjs';

const { armarAtributos } = await cargar('chat/dominio.js');
const { PASOS_NECESIDAD, PASOS_ZONA, armarPayload } = await cargar('chatbot/dominio.js');

const contexto = { record: null, consent: 'denied', pageLocation: null, trafficSource: 'directo' };
const datos = {
    necesidad: 'N', equipos: '', zona: 'Z', name: 'X', phone: '1', company: '', email: '', honeypot: '',
    qualified: true, rejectionReason: null,
};

test('los atributos del chat omiten lo que no hay', () => {
    assert.deepEqual(armarAtributos('/casos', null, undefined), { pagina_origen: '/casos' });
    assert.deepEqual(armarAtributos('/', 'c', 'Pilar'), { pagina_origen: '/', utm_campaign: 'c', localidad: 'Pilar' });
});

test('el payload calificado no lleva motivo de descarte y el descartado sí', () => {
    assert.equal(armarPayload(datos, contexto).qualificationStatus, undefined);
    assert.equal(armarPayload(datos, contexto).comment, '[Chatbot asistido] Necesidad: N | Zona: Z');
    const descartado = armarPayload({ ...datos, qualified: false }, contexto);
    assert.equal(descartado.qualificationStatus, 'descartado');
    assert.equal(descartado.rejectionReason, 'fuera_de_alcance');
});

test('las opciones fuera de alcance declaran su motivo', () => {
    for (const opcion of [...PASOS_NECESIDAD, ...PASOS_ZONA]) {
        assert.equal(Boolean(opcion.reason), !opcion.qualified, opcion.id);
    }
});
