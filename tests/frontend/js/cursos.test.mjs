// tests/frontend/js/cursos.test.mjs — node --test de la lógica de lecciones, sin DOM.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { cargar } from './cargar.mjs';

const { alternarLeccion, clasificarBloque, lenguajeDeClases, porcentaje, sinPrompts } = await cargar('cursos/dominio.js');

test('alternar marca y desmarca sin mutar la lista', () => {
    const lista = ['a'];
    assert.deepEqual(alternarLeccion(lista, 'b'), { lecciones: ['a', 'b'], completada: true });
    assert.deepEqual(alternarLeccion(lista, 'a'), { lecciones: [], completada: false });
    assert.deepEqual(lista, ['a']);
});

test('el porcentaje es entero', () => {
    assert.equal(porcentaje(1, 3), 33);
});

test('los bloques se distinguen entre salida, comando y código', () => {
    assert.equal(clasificarBloque(lenguajeDeClases(['language-Bash']), 'ls'), 'comando');
    assert.equal(clasificarBloque('', 'INFO: listo'), 'salida');
    assert.equal(clasificarBloque('python', 'print(1)'), 'codigo');
    assert.equal(sinPrompts('$ ls\n> cd'), 'ls\ncd');
});
