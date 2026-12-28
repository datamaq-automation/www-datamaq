# Chat de atención

El chat del sitio atiende el primer contacto: un bot de reglas, sin IA, pide los datos, registra la consulta y pasa la conversación a una persona. Las conversaciones viven en Chatwoot (v4.21.0). Está apagado por defecto.

Hay tres piezas independientes:

| Pieza | Qué hace | Se enciende con |
|---|---|---|
| Canal de los botones | Decide si los botones de contacto llevan a WhatsApp o al chat | `ES_WHATSAPP=false` y un chat configurado |
| Panel | Lo que ve el visitante: el propio del sitio o, si no está configurado, el widget de Chatwoot | `CHATWOOT_API_URL` y `CHATWOOT_INBOX_IDENTIFIER` (propio), o `CHATWOOT_BASE_URL` y `CHATWOOT_WEBSITE_TOKEN` (widget) |
| Bot | Contesta los mensajes | Las cuatro variables de «Configurar el bot» |

El panel puede verse sin que el bot conteste: son variables distintas. Al arrancar, el registro lo avisa.

## Canal de los botones de contacto (`ES_WHATSAPP`)

`true` (por defecto, también vacío o ausente) es WhatsApp; `false`, el chat. Solo valen `true` y `false` en minúsculas: otro valor, o la antigua `CTA_CANAL` todavía definida, impiden arrancar (`scripts/deploy-server.sh` lo detecta antes de reiniciar). Con `false` y ningún chat configurado, los botones siguen en WhatsApp.

`public/` es HTML pregenerado: **cambiar la variable exige regenerarlo y reiniciar**. Reiniciar solo cambia `llms*.txt` y deja las páginas como estaban. En el directorio de la aplicación:

```bash
./scripts/generar_sitio.sh          # lee .env
sudo systemctl restart <servicio>   # en la VPS lo corre DevOps, con la confirmación del dueño
```

En modo chat:

- Cada enlace a `wa.me/<número de DataMaq>` abre el chat, y los que nombran WhatsApp cambian de rótulo. El botón flotante de WhatsApp no se muestra: queda el del chat.
- **Salida a WhatsApp:** si no se puede cargar el panel propio, o el widget no está listo en 8 segundos, el botón sigue a WhatsApp en la misma pestaña. Si el panel abre pero un mensaje no sale, ofrece seguir por WhatsApp. Si no se carga el JavaScript del sitio, el botón flotante lleva a WhatsApp.
- Un enlace con `data-canal="whatsapp"` nunca abre el chat. Hoy ninguna página lo usa.
- Los textos y la línea de servicio de cada página están en `data/config/canal_contacto.yaml`.

## Panel propio

Habla con `/api/chat` (`src/infrastructure/fastapi/routers/chat_routes.py`), y ese servidor con un canal de tipo API de Chatwoot. El identificador del canal nunca llega al navegador. Si no está configurado, `/api/chat/*` responde 404; si Chatwoot no responde o el identificador está mal, 502.

- No descarga código, ni crea cookies, ni abre una conversación hasta que hace falta: el código llega con el primer clic y la conversación con el primer mensaje.
- La cookie `cw_conversation` (365 días desde el último envío, `HttpOnly`) se crea con el primer mensaje y permite retomar la conversación. Contiene un secreto: quien la tiene puede leerla.
- Con las cookies aceptadas, `sessionStorage` guarda `dm_chat_registrado_<conversación>` para medir cada consulta una sola vez. No guarda nada más; `/privacidad` (secciones 7 y 8) lo declara y `tests/e2e/navegador/test_chat_propio.py` lo comprueba.
- Límites por IP: 20 envíos y 60 lecturas por minuto, y 5 conversaciones nuevas por hora.
- Archivos: JPG, PNG, WebP y PDF de hasta 10 MB. Se comprueba que el contenido coincida con el tipo declarado.
- Consulta si hay respuestas cada 2,5 segundos mientras se conversa, y cada vez menos si no pasa nada.

## Widget de Chatwoot (alternativa al panel)

El script se carga recién con el clic: así las cookies del chat son parte de un servicio que el visitante pidió y no dependen del aviso de cookies. Hay que conservar dos detalles de la v4.21.0:

- `window.chatwootSettings` se define **antes** de `run()`, que es cuando el SDK lo lee. `hideMessageBubble` oculta la burbuja propia de Chatwoot.
- `$chatwoot.toggle()` abre con `'open'`, cierra con `'close'` y alterna con cualquier otro valor.

Lo que guarda en el navegador, según el código público de esa versión:

| Dato | Dónde | Duración |
|---|---|---|
| Cookie `cw_conversation` | El sitio, al terminar de cargar el widget | 365 días |
| `localStorage` `chatwoot_available_agents_*`, `chatwoot_campaigns_*`, `chatwoot_most_read_articles_*` | El servidor de Chatwoot (iframe) | 24 horas |
| `localStorage` `emoji-icon-picker.recent-emojis` | El servidor de Chatwoot (iframe) | Sin vencimiento |

No se usan campañas ni `setUser()`, que crearían otras cookies. `/privacidad` **no** declara los datos de esta tabla, porque describe el panel propio: antes de encender el widget hay que volver a agregarlos.

## Bot

El webhook es `/integraciones/chatwoot/webhook`. Responde 202 y atiende en segundo plano. El estado de cada conversación vive en sus propios atributos de Chatwoot (`bot_*`), no en la base de la web.

**Recorrido:** contacto → línea de servicio → localidad → nombre → empresa → descripción → una persona. Omite lo que ya sabe: la línea y la localidad si las trae la página, y la descripción si el primer mensaje ya contaba la consulta. Las líneas están en `src/domain/chat/entities.py`. Si alguien pide una persona, deriva enseguida. Si no entiende una respuesta, la vuelve a pedir una sola vez; a la segunda, deriva. Los mensajes que la persona mandó antes de ver esa repregunta no cuentan. De una frase guarda el email o el teléfono como contacto, y la frase en la consulta. Si el teléfono admite otra lectura (un horario, dos números, un DNI), la frase entera es el contacto y los avisos salen sin enlace a WhatsApp. Lo que cuente al contestar otra pregunta llega al equipo, pero igual le pregunta qué necesita.

**Registro en dos tiempos:** con el teléfono o el email ya se guarda la consulta y sale el aviso interno, sin que la respuesta lo espere. Si el proceso se reinicia antes de mandarlo, lo manda el reintento de avisos pendientes. Al derivar se completan los demás datos en la misma consulta, y sale un correo con todo (ver «Avisos al equipo»).

**Al derivar**, la conversación pasa a «abierta», con la etiqueta de la línea, sin quitar las que haya puesto una persona, y una prioridad: alta si habla de una parada, un corte o una multa; baja si está fuera de alcance; media en el resto. El cierre promete una respuesta dentro de un día hábil, a cualquier hora, y ofrece el correo público (`contactEmail` de `data/config/brand.yaml`).

**WhatsApp, solo si lo piden:** en cualquier paso, el robot da el número y repite la pregunta pendiente, sin perder lo ya contestado. «Mi WhatsApp es 11…» es un contacto, y «alertas por WhatsApp», parte de la consulta. Después del cierre la conversación está abierta y el robot no contesta nada más, con una excepción: si piden el WhatsApp y todavía no escribió nadie del equipo, manda el número una sola vez. No cambia el estado ni las etiquetas, y no avisa. Si no puede saber si ya escribió una persona (`first_reply_created_at` de Chatwoot), se calla.

**Preguntas frecuentes:** contesta con los textos de `data/asistente/` y repite la pregunta que había quedado pendiente. Si no sabe la respuesta mientras pide la localidad, el nombre o la empresa, deriva. A las consultas residenciales, de tarifa T1 o de lugares lejanos les avisa, pero nunca las descarta.

Reglas que no se ven en la pantalla:

- **Firma:** el webhook exige la firma HMAC-SHA256 de Chatwoot, hecha con el secreto **del robot**, y una antigüedad máxima de 5 minutos. Sin firma válida responde 401.
- **Bucles:** atiende solo mensajes de un visitante en una conversación pendiente. Ignora las notas privadas y lo que escriben el propio bot o una persona del equipo.
- **Sin duplicados:** marca cada mensaje como atendido antes de responder.
- **Una consulta por conversación:** la clave de envío lleva la cuenta, el número y la fecha de creación de la conversación, porque el número se repite en otra cuenta o si se reinstala Chatwoot. Queda en `bot_clave`. Las conversaciones que ya habían dejado el contacto sin esa marca siguen con la clave anterior, `chatwoot-<número>`.
- **Privacidad:** el registro nunca lleva el texto de los mensajes ni credenciales.
- **Contacto de Chatwoot:** el token de un bot no puede editarlo. Nombre, empresa y teléfono quedan en los atributos de la conversación y en la consulta.

## Si el visitante deja de contestar

A los 10 minutos de la última pregunta del bot sin respuesta, la conversación pasa a «abierta» con una nota privada: qué alcanzó a decir y qué dato faltaba. El visitante no la ve ni recibe un mensaje. Cada respuesta suya vuelve a empezar la cuenta.

- **Se enciende con** el bot configurado, `ES_WHATSAPP=false` y `CHATWOOT_INBOX_ID`. Con `CHAT_PASE_INACTIVIDAD_MIN=0` se apaga. Con `ES_WHATSAPP=true` no hace nada.
- **Antes de pasarla** lee la conversación: si ya la tiene una persona o es de otra bandeja, no la toca; si hubo un mensaje hace menos del plazo, espera.
- **La tabla `chat_esperas`** guarda solo el número de conversación, cuándo vence y hasta cuándo la tiene tomada un proceso. La fila se borra al resolverse. Lo vencido hace más de 24 horas se descarta sin pasar. Con el pase apagado nadie la limpia: lo que haya quedado se descarta al volver a encenderlo.
- **Si Chatwoot no responde**, se reintenta cada 5 minutos. Un corte brusco del servidor justo entre el correo y el borrado de la fila puede repetir el correo.
- **Si la base no responde** al anotar la espera, el bot contesta igual, la guarda en memoria y la reintenta en cada pasada con el vencimiento original. Guarda hasta 100 conversaciones; un reinicio en el medio las pierde.
- Solo sigue a quien escribe después de encenderlo.

Si alguien vuelve a escribir en una conversación ya resuelta, Chatwoot la devuelve al bot. Si el recorrido estaba terminado, el bot la pasa a una persona.

## Avisos al equipo

Chatwoot no avisa fuera del CRM. Estos correos van a `NOTIFICATION_EMAIL`. El aviso de consulta nueva es aparte y sale apenas la persona deja el contacto; lo que contesta después llega en uno de estos.

| Cuándo | Asunto |
|---|---|
| El visitante dejó de contestar. Lleva los datos | `[Chat] Conversación N: quedó a medias, contestá vos` |
| Pasó a una persona sin haber dejado contacto. Lleva los datos | `[Chat] Conversación N: sin contacto, contestá vos` |
| Pasó a una persona después de dejar el contacto. Lleva los datos | `[Chat] Conversación N: consulta completa, contestá vos` |
| Volvió a escribir con el recorrido terminado (uno por reapertura, aunque haya dejado contacto) | `[Chat] Conversación N: volvió a escribir, contestá vos` |
| Falló el bot | `[Chat] Conversación N: falló el robot, contestá vos` |

Por cada pase sale uno solo. Si la persona deja el contacto y pide hablar con alguien en el mismo mensaje, alcanza el aviso de consulta nueva, si la consulta quedó registrada. Un reinicio justo al enviarlo puede perder el de consulta completa: los datos quedan en Chatwoot.

Si el correo no sale, la conversación pasa igual y el registro dice `NADIE FUE AVISADO`.

## Configurar el bot

Las variables van en el `.env` de cada entorno, nunca en git. Si falta una de las cuatro, el bot está apagado y el webhook responde 404.

| Variable | Qué es |
|---|---|
| `CHATWOOT_API_URL` | URL base de Chatwoot, desde donde llega el servidor de www |
| `CHATWOOT_ACCOUNT_ID` | id de la cuenta |
| `CHATWOOT_BOT_TOKEN` | token de acceso del agent bot |
| `CHATWOOT_WEBHOOK_SECRET` | secreto del agent bot, con el que Chatwoot firma el webhook |

Opcionales, para el pase por inactividad:

| Variable | Qué es |
|---|---|
| `CHATWOOT_INBOX_ID` | número de la bandeja (el que aparece en su dirección en Chatwoot; no es el identificador del panel). Sin él, el pase no arranca y el registro lo avisa |
| `CHAT_PASE_INACTIVIDAD_MIN` | minutos sin respuesta. Por defecto 10; 0 lo apaga |

Lo que DevOps crea **por entorno** (producción, staging y local):

1. Un agent bot con la URL del webhook de ese entorno, `https://<host>/integraciones/chatwoot/webhook`. Su token y su secreto van en las variables de arriba.
2. El canal, con ese bot asignado: de tipo API para el panel propio (con la URL de webhook del canal vacía y la validación de identidad apagada) o «Website» para el widget. Las conversaciones nuevas quedan `pending` mientras atiende el bot.
3. Las etiquetas `linea-electronica-industrial`, `linea-limpieza-condensadores-aa`, `linea-control-demanda`, `linea-factor-potencia`, `linea-instalacion-powermeter`, `linea-calidad-energia`, `linea-banco-capacitores`, `linea-otra` y `fuera-de-alcance`. El bot no las crea; si falta una, lo registra y deriva igual.
4. Que Chatwoot llegue por red al servidor de www, y www a Chatwoot.

## Consultas del formulario en Chatwoot

Con `CHATWOOT_FORMULARIO_INBOX_ID`, cada consulta del formulario abre una conversación en esa bandeja de correo, con los datos en una nota privada. A la persona no le llega nada hasta que alguien contesta. Si dejó solo teléfono, la nota lo dice al principio, y hay que resolver la conversación a mano después de llamar.

- **Se enciende con** el número de la bandeja, más `CHATWOOT_API_URL`, `CHATWOOT_ACCOUNT_ID`, `CHATWOOT_BOT_TOKEN` y `CHATWOOT_INBOX_IDENTIFIER`. No depende de `ES_WHATSAPP`. Si falta alguna, el registro dice `[CRM] CONFIGURACIÓN: …` y no se crea ninguna.
- **La bandeja** necesita SMTP para contestar. No tiene que tener robot, respuestas automáticas ni reglas.
- **Demora** hasta un minuto. El visitante no espera, y los avisos por correo y Telegram salen igual.
- **Si Chatwoot no responde**, reintenta cada 5 minutos durante 24 horas. Si se corta justo al crearla, no repite, para no duplicarla.
- **Lo que no se pudo confirmar** queda en el registro como error: `[CRM] Consulta <número> sin conversación confirmada`. No llega por Telegram.
- **Vínculo:** la conversación tiene el atributo `consulta_id`, y la fila de la consulta en `lead_notifications_outbox` (canal `chatwoot`) guarda la cuenta, el contacto y la conversación, para [borrarlos](conservacion-de-datos.md).

## Si algo falla

Si el bot no puede seguir una conversación, reintenta lo transitorio, la pasa a «abierta» y manda un correo a `NOTIFICATION_EMAIL` con el número de conversación y el tipo de error, sin datos del visitante. Un mensaje solo se reenvía si es seguro que Chatwoot no lo procesó. Si el correo tampoco sale, el registro dice `NADIE FUE AVISADO`.

Al arrancar con el panel propio encendido se comprueban el token y el canal, sin frenar el sitio. En el registro:

- `[Chat] CONFIGURACIÓN: …`: hay algo para corregir.
- `[Chat] Configuración comprobada: …`: lo que se pudo comprobar está bien.

Que la cuenta exista, el secreto del webhook y el robot asignado al canal se comprueban con el primer mensaje. Con un secreto equivocado o un robot sin asignar **no llega ningún correo**: hay que ver que el bot conteste.

### Si el CRM no responde

El sitio corta cada operación a los 6 segundos (12 si es un archivo). La persona ve su mensaje con un botón para reintentar y un enlace a WhatsApp que queda a la vista mientras haya algo sin enviar. Un reintento fallido no gasta el cupo de conversaciones, salvo que se corte a mitad de camino: ahí el CRM pudo crearla igual.

Si lo que escribió trae un teléfono o un email, la consulta se guarda en la base de la web, con los mensajes anteriores que no llegaron, y sale el aviso habitual. El comentario aclara que no está en la bandeja. Lo que escriba después, sin salir de la página, también se guarda, como otra consulta con el mismo contacto. Hasta 5 por hora y por IP. Pasa lo mismo si el CRM se cae cuando el bot atiende el mensaje con el contacto.

Límites: un archivo no se guarda; un historial largo que se corta a mitad muestra solo lo último hasta recargar la página; lo que no se envió se pierde si la persona cambia de página; si el CRM estaba lento y no caído, la consulta puede quedar en los dos lados; y estas consultas no se cuentan en `chat_lead_registrado`.

## Medición

Todo depende del consentimiento de cookies.

- `chat_open`: la primera vez que se abre el chat en la página.
- `chat_lead_registrado`: una vez por conversación, cuando el bot confirma el registro. No se envía si la pestaña se cerró antes. Antes de dejar de usar `whatsapp_click` como conversión, marcar este evento en GA4 y Ads.

## Tasa de contención

El bot registra una línea por mensaje con la conversación, si se derivó y los ids de las preguntas que contestó; nunca el texto. Con eso se mide cuántas conversaciones no necesitaron una persona:

```bash
journalctl -u <servicio> --since "7 days ago" | python3 -m src.infrastructure.cli.medir_contencion
```

Mirar siempre también las **abandonadas**: si suben junto con la contención, el bot no está resolviendo, la gente se está yendo.

## Prueba local

Con ngrok:

```bash
uvicorn src.infrastructure.fastapi.app:app --port 8000
ngrok http 8000
```
En el agent bot del canal local, usar `https://<subdominio>.ngrok-free.app/integraciones/chatwoot/webhook`. Con las variables definidas en tu `.env` local, escribir en el chat y mirar el log: el bot responde, guarda los datos en los atributos de la conversación y, al terminar, la pasa a `open` y registra el lead con origen `chat`. Sin firma válida el webhook responde 401.

## Pruebas automáticas

`tests/unit/test_chat_flujo.py`, `tests/unit/test_chat_preguntas.py`, `tests/unit/test_chat_pide_whatsapp.py`, `tests/unit/test_chat_whatsapp_tras_cierre.py`, `tests/unit/test_chat_falla_visible.py`, `tests/unit/test_chat_pase_inactividad.py`, `tests/unit/test_chat_vuelve_despues.py`, `tests/integration/mysql/test_esperas_mysql.py`, `tests/integration/test_formulario_en_chatwoot.py`, `tests/integration/mysql/test_consultas_crm_mysql.py`, `tests/e2e/test_chatwoot_webhook.py`, `tests/e2e/test_chat_propio_api.py`, `tests/e2e/test_chat_crm_caido.py`, `tests/e2e/test_chatwoot_widget.py`, `tests/e2e/test_es_whatsapp.py` y `tests/e2e/navegador/test_chat_propio.py`.
