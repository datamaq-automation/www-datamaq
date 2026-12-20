// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Progreso de lecciones, puntaje y bloques de código: lógica pura, sin DOM ni almacenamiento.
 */

/**
 * @param {string | null} courseId
 * @returns {string} Clave de localStorage del progreso del curso.
 */
export const claveDeProgreso = (courseId) => `datamaq_course_${courseId}_progress`;

/**
 * Marca o desmarca una lección.
 *
 * @param {readonly string[]} completadas
 * @param {string} lessonId
 * @returns {{ lecciones: string[], completada: boolean }}
 */
export const alternarLeccion = (completadas, lessonId) => {
    const completada = !completadas.includes(lessonId);
    const lecciones = completada ? [...completadas, lessonId] : completadas.filter((id) => id !== lessonId);
    return { lecciones, completada };
};

/**
 * @param {number} parte
 * @param {number} total
 * @returns {number} Porcentaje entero.
 */
export const porcentaje = (parte, total) => Math.round((parte / total) * 100);

const LENGUAJES_DE_SALIDA = ['text', 'output', 'console', 'plain', 'raw', 'log', 'stdout', 'stderr'];
const LENGUAJES_DE_CONSOLA = ['bash', 'sh', 'shell', 'zsh', 'powershell', 'cmd'];

/**
 * @param {readonly string[]} clases - Clases CSS del bloque de código.
 * @returns {string} Lenguaje declarado, en minúsculas; '' si no hay.
 */
export const lenguajeDeClases = (clases) => {
    const langClass = clases.find(c => c.startsWith('language-') || c.startsWith('lang-')) || '';
    return langClass.replace(/^(language-|lang-)/, '').toLowerCase();
};

/**
 * Distingue la salida de una terminal de un comando y del resto del código.
 *
 * @param {string} lang
 * @param {string} rawText - Contenido sin espacios alrededor.
 * @returns {'salida' | 'comando' | 'codigo'}
 */
export const clasificarBloque = (lang, rawText) => {
    const esSalida = LENGUAJES_DE_SALIDA.includes(lang) ||
        rawText.startsWith('Output:') ||
        rawText.startsWith('Completed At:') ||
        rawText.startsWith('HTTP/1.1') ||
        rawText.startsWith('=============================') ||
        (lang === '' && (rawText.includes('INFO:') || rawText.includes('error:') || rawText.includes('WARN:')));
    if (esSalida) {
        return 'salida';
    }
    const esComando = LENGUAJES_DE_CONSOLA.includes(lang) || rawText.startsWith('$ ') || rawText.startsWith('> ');
    return esComando ? 'comando' : 'codigo';
};

/**
 * Quita los símbolos de prompt ($ o >) al copiar un comando.
 *
 * @param {string} texto
 * @returns {string}
 */
export const sinPrompts = (texto) =>
    texto
        .split('\n')
        .map(line => line.replace(/^[\$\>]\s?/, ''))
        .join('\n');
