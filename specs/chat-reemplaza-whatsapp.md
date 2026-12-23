# Spec: el chat reemplaza al botón de WhatsApp

> **Estado:** implementado, apagado por defecto · **Fecha:** 2026-12-22
> **Issue:** #261 · **Decisión:** `decisions/2026-12-22_chat-reemplaza-whatsapp.md` (repo padre), secciones 3 y 4.

## 1. Objetivo y Contexto

Un interruptor, `ES_WHATSAPP` (`true` por defecto, también vacío o ausente; `false` para el chat), decide adónde llevan los botones de contacto. Solo admite `true` o `false` en minúsculas: otro valor impide arrancar, igual que dejar definida la anterior `CTA_CANAL`. El modo chat rige solo si además el widget está configurado. Se revierte cambiando la variable.

## 2. Comportamiento en modo chat

- Cada enlace `wa.me/<número de DataMaq>` abre el widget, que se carga recién al clic. Los que nombran WhatsApp pasan a decir «Consultar por chat». El botón flotante de WhatsApp no se renderiza: queda el de chat.
- **Caída a WhatsApp:** si el SDK falla o no está listo en 8 s, se navega al enlace original en la misma pestaña (una nueva la bloquearía el navegador) y se mide como `whatsapp_click`. Los clics siguientes son enlaces normales.
- En `/contact` queda un enlace secundario a WhatsApp (`data-canal="whatsapp"`), que no se intercepta.
- Al bot se le pasan `pagina_origen`, `utm_campaign`, `localidad` y `linea` como atributos de la **conversación** (`setConversationCustomAttributes`). El mapa de líneas y los textos están en `data/config/canal_contacto.yaml`.
- `/privacidad` y `llms*.txt` nombran el chat como canal de los botones.
- Los textos junto a un botón de chat dejan de decir «por WhatsApp» (lista `paginas` de `canal_contacto.yaml`, aplicada al renderizar). Se conservan los rótulos que piden el teléfono o WhatsApp del visitante, las promesas de respuesta a un formulario y el enlace secundario de `/contact`.
- Con `public/` pre-generado, cambiar la variable exige regenerar (lo hace el despliegue) y reiniciar.

## 3. Medición

`chat_lead_registrado` (GA4, desde el navegador y solo con consentimiento): el sitio escucha `chatwoot:on-message` del SDK y lo envía una vez por conversación al recibir el mensaje marcado por el bot. No se dispara si la pestaña se cerró o se cortó la conexión antes de ese mensaje. `whatsapp_click` sigue igual.

## 4. Pruebas

`tests/e2e/test_es_whatsapp.py`, `tests/unit/test_chat_flujo.py`, `tests/integration/test_conservacion_leads.py`.

Validación diferida contra un Chatwoot real (v4.21.0, verificado solo en su código): el evento `chatwoot:on-message` con `content_attributes`, y que los atributos de conversación lleguen al webhook con el primer mensaje.

## 5. Para activarlo (dueño / DevOps)

Widget y bot de Chatwoot publicados y configurados, `ES_WHATSAPP=false`, regenerar `public/` y reiniciar, y marcar `chat_lead_registrado` como conversión en GA4 y Ads antes de bajar `whatsapp_click`.
