// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Grabador de audio PCM 16-bit mono WAV en el navegador sin dependencias externas.
 */

const TASA_DESTINO = 8000;

/**
 * Remuestrea un arreglo Float32 a la tasa destino mediante interpolación lineal.
 * @param {Float32Array} muestras
 * @param {number} origenHz
 * @param {number} destinoHz
 * @returns {Float32Array}
 */
function remuestrear(muestras, origenHz, destinoHz) {
    if (origenHz === destinoHz) {
        return muestras;
    }
    const factor = origenHz / destinoHz;
    const largo = Math.max(1, Math.floor(muestras.length / factor));
    const salida = new Float32Array(largo);
    for (let i = 0; i < largo; i += 1) {
        const pos = i * factor;
        const idx = Math.floor(pos);
        const frac = pos - idx;
        const a = muestras[idx] ?? 0;
        const b = muestras[idx + 1] ?? a;
        salida[i] = a + (b - a) * frac;
    }
    return salida;
}

/**
 * Codifica muestras Float32 [-1, 1] como Blob WAV PCM 16-bit mono.
 * @param {Float32Array} muestras
 * @param {number} tasaHz
 * @returns {Blob}
 */
export function codificarWavPcm16(muestras, tasaHz) {
    const bytesDatos = muestras.length * 2;
    const buffer = new ArrayBuffer(44 + bytesDatos);
    const view = new DataView(buffer);

    const escribirTexto = (offset, texto) => {
        for (let i = 0; i < texto.length; i += 1) {
            view.setUint8(offset + i, texto.charCodeAt(i));
        }
    };

    escribirTexto(0, 'RIFF');
    view.setUint32(4, 36 + bytesDatos, true);
    escribirTexto(8, 'WAVE');
    escribirTexto(12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, tasaHz, true);
    view.setUint32(28, tasaHz * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    escribirTexto(36, 'data');
    view.setUint32(40, bytesDatos, true);

    let offset = 44;
    for (let i = 0; i < muestras.length; i += 1) {
        const s = Math.max(-1, Math.min(1, muestras[i] ?? 0));
        view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
        offset += 2;
    }
    return new Blob([buffer], { type: 'audio/wav' });
}

/**
 * Crea un grabador de micrófono que devuelve un Blob WAV al detenerse.
 * @returns {{ iniciar: () => Promise<void>, detener: () => Promise<Blob | null> }}
 */
export function crearGrabadorWav() {
    /** @type {MediaStream | null} */
    let stream = null;
    /** @type {AudioContext | null} */
    let ctx = null;
    /** @type {ScriptProcessorNode | null} */
    let procesador = null;
    /** @type {Float32Array[]} */
    let bloques = [];
    let tasaOrigen = TASA_DESTINO;

    return {
        async iniciar() {
            if (!navigator.mediaDevices?.getUserMedia) {
                throw new Error('Grabación de audio no soportada en este navegador.');
            }
            bloques = [];
            stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            const AudioCtx = window.AudioContext;
            ctx = new AudioCtx();
            tasaOrigen = ctx.sampleRate || TASA_DESTINO;
            const fuente = ctx.createMediaStreamSource(stream);
            procesador = ctx.createScriptProcessor(4096, 1, 1);
            procesador.onaudioprocess = (ev) => {
                const canal = ev.inputBuffer.getChannelData(0);
                bloques.push(new Float32Array(canal));
            };
            fuente.connect(procesador);
            procesador.connect(ctx.destination);
        },

        async detener() {
            if (procesador) {
                procesador.disconnect();
                procesador = null;
            }
            if (ctx) {
                await ctx.close();
                ctx = null;
            }
            if (stream) {
                stream.getTracks().forEach((t) => t.stop());
                stream = null;
            }
            if (bloques.length === 0) {
                return null;
            }
            const total = bloques.reduce((acc, b) => acc + b.length, 0);
            const unido = new Float32Array(total);
            let pos = 0;
            for (const b of bloques) {
                unido.set(b, pos);
                pos += b.length;
            }
            const remuestreado = remuestrear(unido, tasaOrigen, TASA_DESTINO);
            return codificarWavPcm16(remuestreado, TASA_DESTINO);
        },
    };
}
