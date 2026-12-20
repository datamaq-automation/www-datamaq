// tests/frontend/js/cargar.mjs — Importa módulos de static/js desde node --test (el package.json del repo es commonjs).
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after } from 'node:test';
import { pathToFileURL } from 'node:url';

const copia = fs.mkdtempSync(path.join(os.tmpdir(), 'arbol-js-'));
fs.cpSync(new URL('../../../static/js', import.meta.url), copia, { recursive: true });
fs.writeFileSync(path.join(copia, 'package.json'), '{"type": "module"}');
after(() => fs.rmSync(copia, { recursive: true, force: true }));

/** Importa un módulo por su ruta relativa a static/js, por ejemplo 'atribucion/dominio.js'. */
export const cargar = (relativa) => import(pathToFileURL(path.join(copia, relativa)).href);
