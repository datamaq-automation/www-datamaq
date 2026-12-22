// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview CourseManager.js
 * Gestión de progreso de lecciones, interactividad LMS en cliente (localStorage),
 * evaluación de cuestionarios (quizzes) e inyección de botones de copiado de código.
 */

import { error as logError } from '../compartido/logger.js';
import { alternarLeccion, claveDeProgreso, porcentaje } from './dominio.js';
import { initCodeCopyButtons, initEcuaciones, initQuiz, marcarCompletada, pintarProgreso, pintarSidebar } from './vista.js';

export class CourseManager {
    constructor() {
        /** @type {HTMLElement | null} */
        this.layout = document.querySelector('.c-lesson-layout');
        if (!this.layout) return;

        /** @type {string | null} */
        this.courseId = this.layout.getAttribute('data-config-course-id');
        /** @type {string} */
        this.storageKey = claveDeProgreso(this.courseId);

        /** @type {HTMLElement | null} */
        this.markBtn = document.getElementById('mark-complete-btn');
        /** @type {HTMLElement | null} */
        this.progressFill = document.getElementById('course-progress-fill');
        /** @type {HTMLElement | null} */
        this.progressText = document.getElementById('course-progress-text');
        /** @type {NodeListOf<HTMLElement>} */
        this.sidebarLessons = document.querySelectorAll('.c-lesson-sidebar-lesson-item');
        
        // Elementos del sidebar móvil
        /** @type {HTMLElement | null} */
        this.sidebar = document.getElementById('lesson-sidebar');
        /** @type {HTMLElement | null} */
        this.sidebarBackdrop = document.getElementById('sidebar-backdrop');
        /** @type {HTMLElement | null} */
        this.toggleSidebarBtn = document.getElementById('toggle-sidebar-btn');
        /** @type {HTMLElement | null} */
        this.closeSidebarBtn = document.getElementById('close-sidebar-btn');

        /** @type {string[]} */
        this.completedLessons = this.loadProgress();
        this.init();
    }

    /**
     * Inicializa los listeners y el estado visual de la lección.
     * @returns {void}
     */
    init() {
        // Inicializar barra lateral móvil
        if (this.sidebar && this.toggleSidebarBtn) {
            this.toggleSidebarBtn.addEventListener('click', () => this.openSidebar());
        }
        if (this.closeSidebarBtn) {
            this.closeSidebarBtn.addEventListener('click', () => this.closeSidebar());
        }
        if (this.sidebarBackdrop) {
            this.sidebarBackdrop.addEventListener('click', () => this.closeSidebar());
        }

        // Inicializar clases de completado en el sidebar según el localStorage
        this.sidebarLessons.forEach(item => {
            const lessonId = item.getAttribute('data-lesson-id');
            if (lessonId && this.completedLessons.includes(lessonId)) {
                item.classList.add('is-completed');
            }
        });

        // Inicializar el botón de marcar completado para la lección actual
        if (this.markBtn) {
            const currentLessonId = this.markBtn.getAttribute('data-lesson-id');
            if (currentLessonId && this.completedLessons.includes(currentLessonId)) {
                this.markBtn.classList.add('is-completed');
            }

            this.markBtn.addEventListener('click', () => {
                if (currentLessonId) {
                    this.toggleLessonComplete(currentLessonId);
                }
            });
        }

        // Inicializar lógica de cuestionario interactivo
        initEcuaciones();
        initQuiz(() => this.completarLeccionActual());

        // Inicializar botones de copiar para bloques de código
        initCodeCopyButtons();

        // Actualizar porcentaje y barra de progreso al cargar
        this.updateProgressBar();
    }

    /**
     * Marca como completada la lección (quiz) al verificarla, si todavía no lo estaba.
     * @returns {void}
     */
    completarLeccionActual() {
        const currentLessonId = this.markBtn ? this.markBtn.getAttribute('data-lesson-id') : null;
        if (currentLessonId && !this.completedLessons.includes(currentLessonId)) {
            this.toggleLessonComplete(currentLessonId);
        }
    }

    /**
     * Carga la lista de IDs de lecciones completadas desde localStorage.
     * @returns {string[]} Lista de identificadores de lecciones completadas.
     */
    loadProgress() {
        try {
            const data = localStorage.getItem(this.storageKey);
            return data ? JSON.parse(data) : [];
        } catch (e) {
            logError('[CourseManager] Error cargando progreso:', e);
            return [];
        }
    }

    /**
     * Guarda la lista de IDs de lecciones completadas en localStorage.
     * @returns {void}
     */
    saveProgress() {
        try {
            localStorage.setItem(this.storageKey, JSON.stringify(this.completedLessons));
        } catch (e) {
            logError('[CourseManager] Error guardando progreso:', e);
        }
    }

    /**
     * Marca o desmarca una lección como completada y actualiza el estado visual del LMS.
     * @param {string} lessonId - Identificador único de la lección.
     * @returns {void}
     */
    toggleLessonComplete(lessonId) {
        const { lecciones, completada } = alternarLeccion(this.completedLessons, lessonId);
        this.completedLessons = lecciones;

        this.saveProgress();

        // Actualizar el estado del botón en la interfaz
        if (this.markBtn && this.markBtn.getAttribute('data-lesson-id') === lessonId) {
            marcarCompletada(this.markBtn, completada);
        }

        // Actualizar el item del sidebar correspondiente
        const sidebarItem = /** @type {HTMLElement | null} */ (
            document.querySelector(`.c-lesson-sidebar-lesson-item[data-lesson-id="${lessonId}"]`)
        );
        marcarCompletada(sidebarItem, completada);

        // Actualizar barra de progreso global
        this.updateProgressBar();
    }

    /**
     * Calcula y actualiza la barra de progreso y el texto de porcentaje.
     * @returns {void}
     */
    updateProgressBar() {
        const totalLessonsCount = this.sidebarLessons.length;
        if (totalLessonsCount === 0) return;

        pintarProgreso(this.progressFill, this.progressText, porcentaje(this.completedLessons.length, totalLessonsCount));
    }

    /**
     * Abre el sidebar de navegación en dispositivos móviles.
     * @returns {void}
     */
    openSidebar() {
        pintarSidebar(this.sidebar, this.sidebarBackdrop, true);
    }

    /**
     * Cierra el sidebar de navegación en dispositivos móviles.
     * @returns {void}
     */
    closeSidebar() {
        pintarSidebar(this.sidebar, this.sidebarBackdrop, false);
    }
}

// Inicialización automática robusta
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => new CourseManager());
} else {
    new CourseManager();
}
