// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Lecciones: cuestionario, progreso, barra lateral y bloques de código en el documento.
 */

import { error as logError } from '../compartido/logger.js';
import { clasificarBloque, lenguajeDeClases, porcentaje, sinPrompts } from './dominio.js';

/**
 * Inicializa los manejadores de eventos para los cuestionarios (quizzes).
 *
 * @param {() => void} alVerificar - Se llama tras corregir un cuestionario completo.
 * @returns {void}
 */
export function initQuiz(alVerificar) {
    const quizContainer = document.getElementById('quiz-container');
    if (!quizContainer) return;

    const submitBtn = /** @type {HTMLButtonElement | null} */ (document.getElementById('quiz-submit-btn'));
    const resetBtn = /** @type {HTMLButtonElement | null} */ (document.getElementById('quiz-reset-btn'));
    const form = /** @type {HTMLFormElement | null} */ (document.getElementById('quiz-form'));
    /** @type {HTMLElement | null} */
    const resultContainer = document.getElementById('quiz-result');
    /** @type {HTMLElement | null} */
    const resultScore = document.getElementById('quiz-result-score');
    /** @type {NodeListOf<HTMLElement>} */
    const questionCards = quizContainer.querySelectorAll('.c-quiz-question-card');

    if (!form) return;
    // El cuestionario se corrige en la página: nunca se envía.
    form.addEventListener('submit', (evento) => evento.preventDefault());

    if (submitBtn) {
        submitBtn.addEventListener('click', () => {
            // Verificar que se hayan respondido todas las preguntas
            const allAnswered = Array.from(questionCards).every(card => {
                const questionId = card.getAttribute('data-question-id');
                const checked = form.querySelector(`input[name="question_${questionId}"]:checked`);
                return checked !== null;
            });

            if (!allAnswered) {
                alert('Por favor, responde todas las preguntas antes de verificar.');
                return;
            }

            let correctAnswersCount = 0;

            questionCards.forEach(card => {
                const questionId = card.getAttribute('data-question-id');
                const correctOption = parseInt(card.getAttribute('data-correct-option') || '0', 10);
                const selectedInput = /** @type {HTMLInputElement | null} */ (form.querySelector(`input[name="question_${questionId}"]:checked`));
                const selectedValue = selectedInput ? parseInt(selectedInput.value, 10) : NaN;
                
                const feedbackContainer = document.getElementById(`feedback_${questionId}`);
                const badgeCorrect = feedbackContainer?.querySelector('.feedback-badge-correct');
                const badgeIncorrect = feedbackContainer?.querySelector('.feedback-badge-incorrect');
                
                // Mostrar feedback
                if (feedbackContainer) {
                    feedbackContainer.style.display = 'block';
                }
                if (selectedValue === correctOption) {
                    correctAnswersCount++;
                    if (badgeCorrect) /** @type {HTMLElement} */ (badgeCorrect).style.display = 'inline-flex';
                    if (badgeIncorrect) /** @type {HTMLElement} */ (badgeIncorrect).style.display = 'none';
                } else {
                    if (badgeCorrect) /** @type {HTMLElement} */ (badgeCorrect).style.display = 'none';
                    if (badgeIncorrect) /** @type {HTMLElement} */ (badgeIncorrect).style.display = 'inline-flex';
                }

                // Deshabilitar opciones
                /** @type {NodeListOf<HTMLInputElement>} */
                const inputs = form.querySelectorAll(`input[name="question_${questionId}"]`);
                inputs.forEach(input => { input.disabled = true; });
            });

            // Calcular e imprimir resultado
            const scorePercentage = porcentaje(correctAnswersCount, questionCards.length);
            if (resultScore) {
                resultScore.textContent = `Obtuviste ${scorePercentage}% (${correctAnswersCount} de ${questionCards.length} correctas)`;
            }
            if (resultContainer) {
                resultContainer.style.display = 'block';
            }

            submitBtn.style.display = 'none';
            if (resetBtn) resetBtn.style.display = 'inline-flex';
            
            alVerificar();
        });
    }

    if (resetBtn) {
        resetBtn.addEventListener('click', () => {
            // Habilitar y desmarcar opciones
            questionCards.forEach(card => {
                const questionId = card.getAttribute('data-question-id');
                /** @type {NodeListOf<HTMLInputElement>} */
                const inputs = form.querySelectorAll(`input[name="question_${questionId}"]`);
                inputs.forEach(input => {
                    input.disabled = false;
                    input.checked = false;
                });

                const feedbackContainer = document.getElementById(`feedback_${questionId}`);
                if (feedbackContainer) {
                    feedbackContainer.style.display = 'none';
                }
            });

            if (resultContainer) {
                resultContainer.style.display = 'none';
            }

            resetBtn.style.display = 'none';
            if (submitBtn) submitBtn.style.display = 'inline-flex';
        });
    }
}

/**
 * @param {HTMLElement | null} elemento
 * @param {boolean} completada
 * @returns {void}
 */
export function marcarCompletada(elemento, completada) {
    elemento?.classList.toggle('is-completed', completada);
}

/**
 * @param {HTMLElement | null} progressFill
 * @param {HTMLElement | null} progressText
 * @param {number} percentage
 * @returns {void}
 */
export function pintarProgreso(progressFill, progressText, percentage) {
    if (progressFill) {
        progressFill.style.width = `${percentage}%`;
    }

    if (progressText) {
        progressText.textContent = `${percentage}% completado`;
    }
}

/**
 * Abre o cierra la barra lateral en dispositivos móviles.
 *
 * @param {HTMLElement | null} sidebar
 * @param {HTMLElement | null} backdrop
 * @param {boolean} abierta
 * @returns {void}
 */
export function pintarSidebar(sidebar, backdrop, abierta) {
    sidebar?.classList.toggle('is-open', abierta);
    backdrop?.classList.toggle('is-open', abierta);
    document.body.style.overflow = abierta ? 'hidden' : '';
}

/**
 * Inyecta distintivos visuales y botones de copia diferenciando comandos CLI de salidas de terminal.
 * @returns {void}
 */
export function initCodeCopyButtons() {
    const codeBlocks = document.querySelectorAll('.c-lesson-body pre, .markdown-body pre, pre');
    if (!codeBlocks.length) return;

    const outputLanguages = ['text', 'output', 'console', 'plain', 'raw', 'log', 'stdout', 'stderr'];
    const inputLanguages = ['bash', 'sh', 'shell', 'zsh', 'powershell', 'cmd'];

    codeBlocks.forEach((pre) => {
        if (pre.querySelector('.c-code-copy-btn') || pre.querySelector('.c-code-badge')) return;

        const codeElement = /** @type {HTMLElement} */ (pre.querySelector('code') || pre);
        const classList = Array.from(codeElement.classList).concat(Array.from(pre.classList));
        const rawText = (codeElement.innerText || codeElement.textContent || '').trim();

        const tipo = clasificarBloque(lenguajeDeClases(classList), rawText);

        if (tipo === 'salida') {
            // Configurar como bloque de Salida (Sin botón de copiar)
            pre.classList.add('c-code-block--output');
            const outputBadge = document.createElement('span');
            outputBadge.className = 'c-code-badge c-code-badge--output';
            outputBadge.innerHTML = 'Salida de Terminal';
            pre.appendChild(outputBadge);
            return;
        }

        // Si es un bloque de Comando CLI (Input)
        const isCliInput = tipo === 'comando';

        if (isCliInput) {
            const inputBadge = document.createElement('span');
            inputBadge.className = 'c-code-badge c-code-badge--input';
            inputBadge.innerHTML = 'Ejecutar en Terminal';
            pre.appendChild(inputBadge);
        }

        // Inyectar Botón de Copiado para comandos y código ejecutable
        const copyBtn = document.createElement('button');
        copyBtn.type = 'button';
        copyBtn.className = 'c-code-copy-btn';
        copyBtn.setAttribute('aria-label', 'Copiar código al portapapeles');
        copyBtn.setAttribute('title', 'Copiar al portapapeles');
        copyBtn.innerHTML = '<span>Copiar</span>';

        copyBtn.addEventListener('click', async () => {
            let textToCopy = codeElement.innerText || codeElement.textContent || '';

            // Si es comando de consola, limpiar los símbolos de prompt ($ o >) al copiar
            if (isCliInput) {
                textToCopy = sinPrompts(textToCopy);
            }

            try {
                await navigator.clipboard.writeText(textToCopy.trim());
                copyBtn.classList.add('is-copied');
                copyBtn.innerHTML = '<span>¡Copiado!</span>';

                setTimeout(() => {
                    copyBtn.classList.remove('is-copied');
                    copyBtn.innerHTML = '<span>Copiar</span>';
                }, 2000);
            } catch (err) {
                logError('[CourseManager] Error al copiar texto al portapapeles:', err);
            }
        });

        pre.appendChild(copyBtn);
    });
}

/**
 * Dibuja las ecuaciones LaTeX de la lección con KaTeX, cargado desde la plantilla.
 * @returns {void}
 */
export function initEcuaciones() {
    const dibujar = () => /** @type {any} */ (window).renderMathInElement?.(document.body, {
        delimiters: [
            { left: '$$', right: '$$', display: true },
            { left: '$', right: '$', display: false },
            { left: '\\(', right: '\\)', display: false },
            { left: '\\[', right: '\\]', display: true },
        ],
        throwOnError: false,
    });
    if (/** @type {any} */ (window).renderMathInElement) {
        dibujar();
        return;
    }
    document.querySelector('script[src*="auto-render"]')?.addEventListener('load', dibujar, { once: true });
}
