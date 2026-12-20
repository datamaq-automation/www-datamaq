// tests/frontend/js/atribucion.test.mjs — node --test de la clasificación de origen.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { cargar } from './cargar.mjs';

const { clasificarOrigen, registroVigente } = await cargar('atribucion/dominio.js');

const visita = (extra = {}) => ({
    utmSource: undefined,
    utmMedium: undefined,
    utmCampaign: null,
    hasGoogleClickId: false,
    referrer: '',
    hostname: 'datamaq.com.ar',
    ...extra,
});

test('un identificador de clic de Google es SEM, con su campaña', () => {
    assert.equal(clasificarOrigen(visita({ hasGoogleClickId: true, utmCampaign: 'pilar' })), '🎯 Google Ads (SEM) — Campaña: pilar');
});

test('un referrer de LinkedIn es red social', () => {
    assert.equal(clasificarOrigen(visita({ referrer: 'https://www.linkedin.com/feed' })), '📱 Redes Sociales (LinkedIn)');
});

test('un buscador es orgánico y otro dominio es referido', () => {
    assert.equal(clasificarOrigen(visita({ referrer: 'https://www.bing.com/' })), '🔍 Búsqueda Orgánica (Bing)');
    assert.equal(clasificarOrigen(visita({ referrer: 'https://www.ejemplo.com/a' })), '🔗 Referido desde ejemplo.com');
});

test('sin datos, o con referrer propio, es tráfico directo', () => {
    assert.equal(clasificarOrigen(visita()), '🌐 Tráfico Directo');
    assert.equal(clasificarOrigen(visita({ referrer: 'https://datamaq.com.ar/casos' })), '🌐 Tráfico Directo');
});

test('un registro vence a los 30 días', () => {
    const dia = 24 * 60 * 60 * 1000;
    assert.equal(registroVigente({ timestamp: 0 }, 29 * dia), true);
    assert.equal(registroVigente({ timestamp: 0 }, 30 * dia), false);
    assert.equal(registroVigente(null, 0), false);
});
