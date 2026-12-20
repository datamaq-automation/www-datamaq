# Spec: widget de Chatwoot cargado bajo demanda

> **Estado:** implementado en `feat/issue-261-widget-bajo-demanda` · **Fecha:** 2026-12-20 · **Issue:** #261
> **Fuente:** código público de Chatwoot v4.21.0 (`github.com/chatwoot/chatwoot`, tag `v4.21.0`), leído y verificado línea por línea. No se ejecutó contra un servidor real: queda como validación diferida en staging.

## 1. Objetivo y Contexto

El widget no se carga al abrir la página. Un botón propio, «Chatear», inyecta el SDK de Chatwoot recién cuando el visitante lo toca. Así el visitante pidió el servicio y las cookies del chat son necesarias para ese servicio, sin depender del aviso de cookies (consentimiento fail-closed, decisión 2026-10-25).

- Sin `CHATWOOT_BASE_URL` y `CHATWOOT_WEBSITE_TOKEN` no hay botón ni cambios en la CSP.
- Antes del clic: sin script del proveedor, sin cookie, sin storage ni medición.
- El botón vive a la izquierda y el FAB de WhatsApp a la derecha (`static/css/src/input.css`, `.c-chat-fab`), en escritorio y móvil, con el banner de cookies y con el menú lateral abierto.
- La burbuja flotante del propio SDK se oculta (`hideMessageBubble`): si no, aparecería sobre el botón de WhatsApp. Por eso el botón propio también cierra el chat.

## 2. Qué guarda el widget (Chatwoot v4.21.0)

Rutas relativas a `app/javascript/` en el tag `v4.21.0`.

| Dato | Dónde | Cuándo se crea | Duración | Para qué | Fuente |
|---|---|---|---|---|---|
| Cookie `cw_conversation` | página (cookie del sitio) | cuando el widget termina de cargar (mensaje `loaded`) y cuando crea el contacto (`setAuthCookie`) | 365 días, `SameSite=Lax` | token de autenticación que permite retomar la conversación | `sdk/IFrameHelper.js:39-42` (definición), `:159-160` (`loaded`), `:213-214` (`setAuthCookie`), `:63` y `:241` (lectura); `sdk/cookieHelpers.js:62` (365), `:66` (Lax) |
| Cookie `cw_snooze_campaigns_till` | página | solo si el visitante cierra una campaña proactiva (`setCampaignReadOn`) | 1 hora | no volver a mostrar campañas | `sdk/IFrameHelper.js:44-50`, `:217-218`. DataMaq no usa campañas |
| Cookie `cw_user_<token>` | página | solo si el sitio llama `$chatwoot.setUser()` | 365 días | evitar reenviar datos del usuario | `entrypoints/sdk.js:130`; `sdk/cookieHelpers.js:25`. DataMaq no llama `setUser` |
| `localStorage` `chatwoot_available_agents_<token>`, `chatwoot_campaigns_<token>`, `chatwoot_most_read_articles_<slug>_<idioma>` | origen del sistema de chat (el iframe), no el del sitio | al consultar agentes, campañas o artículos | 24 h (caché) | no repetir consultas | `widget/store/modules/agent.js:19`, `campaign.js:9`, `articles.js:4`; `shared/helpers/cache.js:3`; `shared/helpers/localStorage.js` |
| `localStorage` `emoji-icon-picker.recent-emojis` | origen del sistema de chat | al elegir un emoji | sin vencimiento | emojis recientes | `shared/components/emoji/pickerHelper.js:4` |

- **Cargar el script no escribe nada:** solo define `window.chatwootSDK` (`entrypoints/sdk.js:215`). `run()` crea el iframe y lee la cookie si existe (`sdk/IFrameHelper.js:63`). La cookie `cw_conversation` aparece con `loaded`, es decir, apenas se carga el widget: por eso la carga tiene que ocurrir solo tras el clic.
- **Borrado:** `$chatwoot.reset()` elimina `cw_conversation` y `cw_user_*` (`entrypoints/sdk.js:196-197`). El visitante puede borrarlas desde el navegador.
- **Alcance de lo verificado:** se revisaron los 186 archivos `.js`/`.vue` de `sdk/`, `entrypoints/`, `widget/` y `shared/` (sin pruebas ni idiomas) buscando `localStorage`, `sessionStorage`, `document.cookie` y `Cookies.set`. Falta verificar en un servidor real qué se escribe de verdad (validación diferida).

## 3. Cómo se abre y cierra

- `window.chatwootSettings = { hideMessageBubble: true, position: 'right', type: 'standard' }` se fija **antes** de `run()` (`entrypoints/sdk.js:62` lo lee dentro de `runSDK`, `:21`).
- Primer clic: carga `<CHATWOOT_BASE_URL>/packs/js/sdk.js`, llama `chatwootSDK.run({ websiteToken, baseUrl })`, espera `chatwoot:ready`, completa los atributos de origen (página, campaña, localidad) y abre.
- Clics siguientes: `$chatwoot.toggle('toggle')`. `toggleBubble` abre con `'open'`, cierra con `'close'` y **alterna con cualquier otro valor** (`sdk/IFrameHelper.js:228-236`).
- Un segundo clic mientras carga no duplica el SDK. Si el script falla, el botón queda disponible para reintentar.
- Medición (`chat_open`): solo la primera apertura y solo con consentimiento aceptado. El clic que cierra no cuenta.

## 4. Política de privacidad

La sección 7 de `/privacidad` declara `cw_conversation` (nombre, 365 días, finalidad) y la caché del sistema de chat (24 h), que se crean solo al tocar «Chatear» y son necesarios para el servicio pedido, por lo que existen aunque se hayan rechazado las cookies. El texto lo aprueba el dueño en el release.

## 5. Pruebas

- `tests/e2e/test_chatwoot_widget.py`: sin configuración no hay botón ni CSP; configurado, el HTML inicial no trae SDK ni `Set-Cookie` y el botón dice «Chatear»; antes del clic cero scripts, cero storage y cero medición; el clic inyecta un solo script, fija `hideMessageBubble` antes de `run()` y abre; el segundo clic alterna.
- `tests/unit/test_privacidad_texto.py`: la sección 7 nombra la cookie, su duración, su finalidad y que se crea al tocar el botón.

## 6. Validación diferida

Con el Chatwoot de staging: confirmar que `cw_conversation` aparece solo después del clic, que el chat abre y cierra con la burbuja oculta en escritorio y móvil, y que el botón no tapa al FAB de WhatsApp.
