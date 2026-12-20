// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * @fileoverview Inyección de los scripts de terceros en el documento.
 */

/**
 * @param {string} primaryId
 * @param {() => void} alFallar
 * @returns {HTMLScriptElement}
 */
export const inyectarGtag = (primaryId, alFallar) => {
    const script = document.createElement("script");
    script.async = true;
    script.src = "https://www.googletagmanager.com/gtag/js?id=" + primaryId;
    script.crossOrigin = "anonymous";
    script.onerror = alFallar;
    document.head.appendChild(script);
    return script;
};

/**
 * @param {string} clarityId
 * @param {() => void} alFallar
 * @returns {void}
 */
export const inyectarClarity = (clarityId, alFallar) => {
    (function (c, l, a, r, i, t, y) {
        c[a] = c[a] || function () { (c[a].q = c[a].q || []).push(arguments); };
        t = l.createElement(r);
        t.async = 1;
        t.src = "https://www.clarity.ms/tag/" + i;
        t.crossOrigin = "anonymous";
        t.onerror = alFallar;
        y = l.getElementsByTagName(r)[0];
        y.parentNode.insertBefore(t, y);
    })(window, document, "clarity", "script", clarityId);
};
