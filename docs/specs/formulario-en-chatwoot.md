# Spec: cada consulta del formulario abre una conversación en Chatwoot

Estado: implementada y apagada. El dueño aprobó los textos y el asunto el 2026-12-28. La prueba en staging se hizo ese día (resultado más abajo).

## Objetivo

Que cada consulta del formulario quede en Chatwoot, en la bandeja de correo `info@`, y se conteste por correo desde ahí. La base de la web y los avisos por correo y Telegram siguen igual.

Fuera de alcance: las consultas del chat (ya tienen conversación), los clics en WhatsApp, correo o teléfono, y los envíos descartados, duplicados o del campo señuelo.

## Lo que permite Chatwoot 4.21.0

Leído en su código público, etiqueta `v4.21.0`.

| Pregunta | Respuesta | Fuente |
|---|---|---|
| ¿Se puede crear la conversación sin escribirle al cliente? | Sí. `POST …/conversations` acepta un mensaje, y con `private: true` queda como nota interna, que no se envía | `conversations_controller.rb#create`, `send_on_channel_service.rb#invalid_message?` |
| ¿Conversación y nota juntas? | Sí, en una transacción: quedan las dos o ninguna | `conversations_controller.rb#create` |
| ¿Puede figurar como mensaje del cliente? | No: `incoming` solo se admite en bandejas de tipo API. La consulta va en la nota | `message_builder.rb#message_type` |
| ¿La respuesta sale por correo? | Sí, al correo del contacto y desde la bandeja, si tiene SMTP configurado | `send_on_email_service.rb`, `conversation_reply_mailer.rb#to_emails` |
| ¿Con qué asunto? | El de `additional_attributes.mail_subject`, con «Re:» adelante: la pantalla de Chatwoot lo completa así ya en la primera respuesta | `conversation_reply_mailer.rb#mail_subject` |
| ¿La contestación del cliente vuelve a la misma conversación? | Sí: Chatwoot guarda el `Message-ID` que envió y lo busca en `In-Reply-To` y `References` | `imap_mailbox.rb` |
| ¿Sale una respuesta automática? | No: el saludo y el aviso de fuera de horario exigen un mensaje entrante | `hook_execution_service.rb` |

## Diseño

### Credencial

El token del robot que ya usa el chat. Puede crear conversaciones, pero no contactos (`access_token_auth_helper.rb`). El contacto se crea con la API pública de la bandeja del chat, como hoy, y su respuesta trae el número de contacto que pide la conversación. No hace falta otra clave.

### Pasos

1. **Contacto.** `POST /public/api/v1/inboxes/<bandeja del chat>/contacts` con un `source_id` estable que solo conoce el servidor, el nombre y el correo. Repetirlo devuelve el mismo contacto. No se manda el teléfono: Chatwoot también busca por ese dato y podría devolver un contacto con otro correo, y la respuesta le llegaría a otra persona. Si el correo devuelto no coincide con el de la consulta, se corta ahí.
2. **Conversación con nota.** `POST /api/v1/accounts/<cuenta>/conversations` con la bandeja de correo, el contacto, `status: open`, el asunto y la nota privada.

La conversación lleva además el atributo `consulta_id`, con el número de la consulta en la base de la web.

La nota lleva nombre, empresa, correo, teléfono, servicio, página, origen y mensaje. No lleva identificadores de clic.

**Solo teléfono:** se crea en la misma bandeja, con un contacto sin correo y un `source_id` estable que solo conoce el servidor, porque sin correo Chatwoot exige ese dato. La nota empieza con «Contestar por teléfono». Si alguien contesta igual desde ahí, el envío figura como «Error al enviar».

**Texto del visitante:** Chatwoot procesa plantillas Liquid (`{{ }}`, `{% %}`) y menciones (`mention://`) también en las notas privadas. Se neutralizan antes de enviarlo, y el Markdown se muestra como texto.

### Cola y reintentos

La tabla `lead_notifications_outbox` ya tiene la columna `channel`. En la misma transacción que guarda la consulta se agrega una segunda fila, `channel = 'chatwoot'`, con estados propios. No hace falta una migración.

- **Por qué estados propios:** el proceso de avisos toma toda fila `pending`, sin mirar el canal. Con ese estado, reenviaría el correo y el Telegram. Además, si se vuelve a una versión anterior, esa versión las ignora.
- **Sin datos de la persona:** la fila guarda solo el número de la consulta, y el proceso lee lo demás de `leads`. No hay una copia que anonimizar.
- **Vínculo:** la fila guarda la cuenta, el contacto y la conversación, cada uno apenas se crea. La anonimización no toca estas filas, porque hacen falta justo entonces para borrar lo que quedó en Chatwoot. Se borran solo si se borra la consulta (`ON DELETE CASCADE`).
- **El visitante no espera:** la petición solo guarda la fila. Un proceso aparte la toma cada 60 segundos.

| Estado | Significa | Sigue |
|---|---|---|
| `crm_pending` | Por crear | Se reintenta cada 5 minutos, hasta 24 horas |
| `crm_sending` | Se marca justo antes de crear la conversación. Solo un proceso puede tomarla | Más de 5 minutos así: pasa a `crm_uncertain` |
| `sent` | Creada | Nada |
| `crm_uncertain` | Se cortó a mitad de camino y pudo haberse creado | No se reintenta. Queda un error en el registro, con el número de consulta y sin datos |
| `failed` | Chatwoot la rechazó, o pasaron 24 horas | Igual que la anterior |

**Límite:** Chatwoot no ofrece una clave contra duplicados ni deja que el robot busque conversaciones. Ante la duda se prefiere no duplicar: la consulta ya está en la base y el aviso ya salió. Se reintenta solo cuando es seguro que no se procesó (sin conexión, 401, 403, 404, 429 o 503), con el criterio de `reintentos.py`.

Si la base no responde, el aviso sale como hoy y no se crea la conversación.

### Un solo aviso por consulta

El aviso es el del formulario. La conversación se crea por la API, así que no entra ningún correo a `info@`. Para que siga siendo uno solo, en el servidor tiene que cumplirse (DevOps lo confirmó en producción el 2026-12-28):

- que `NOTIFICATION_EMAIL` no sea `info@`: el aviso ya lleva `Reply-To` del visitante, y Chatwoot abriría otra conversación con él;
- que el aviso de correo nuevo cuente solo mensajes entrantes;
- que la bandeja no tenga robot ni reglas de automatización, y que Chatwoot no mande el correo de conversación nueva.

El aviso de demora sí cuenta estas conversaciones, y sirve de recordatorio. Las de solo teléfono hay que resolverlas a mano en Chatwoot: si no, sigue avisando.

### Configuración

`CHATWOOT_FORMULARIO_INBOX_ID`: número de la bandeja de correo. Vacía o en 0, apagado: no se guardan filas ni corre el proceso. Usa además `CHATWOOT_API_URL`, `CHATWOOT_ACCOUNT_ID`, `CHATWOOT_BOT_TOKEN` y `CHATWOOT_INBOX_IDENTIFIER`; si falta alguna, el sitio arranca con esto apagado y lo registra. Cambiar de cuenta es cambiar variables y reiniciar. `CHATWOOT_API_URL` puede ser una dirección interna, con `http://`.

## Alternativa descartada: mandar la consulta por correo a `info@`

Con `Reply-To` del visitante, Chatwoot la mostraría como mensaje suyo, sin token, y un `Message-ID` fijo evitaría los duplicados. Se descarta por tres motivos: dispararía un segundo aviso y otra copia a cada destino de `info@`, no permite la nota de «contestar por teléfono», y todas las consultas con solo teléfono quedarían a nombre de un mismo contacto.

## Privacidad

Los textos aprobados se publican antes de encender esto. Dicen:

- **Sección 4:** un punto nuevo que diga que cada formulario abre una conversación ahí, quién la lee y qué ven en la lista de contactos quienes atienden el chat (nombre y correo; ni el mensaje ni el teléfono).
- **Sección 5:** que al anonimizar una consulta se borra a mano, el mismo día, lo que creó en Chatwoot: la conversación y, si no tiene otras, el contacto.
- **Sección 8:** aclarar que los electricistas acceden a las conversaciones del chat, no a las demás.

El asunto que ve el cliente es «Re: Tu consulta a DataMaq».

**Para quien atiende:** en la primera respuesta el campo «Para» aparece vacío. Se deja así: el correo sale igual, a la dirección de la consulta.

## Pruebas

Automáticas, con Chatwoot simulado:

- Apagado: no se guarda la fila ni sale ningún pedido.
- Con correo y con solo teléfono: el pedido es el esperado y la nota es privada.
- Contacto devuelto con otro correo: no se crea la conversación.
- Sin conexión, 429 y 503: reintenta. Corte a mitad de camino y 500: queda `crm_uncertain` y no repite.
- Dos procesos a la vez: una sola conversación.
- El proceso de avisos no toma estas filas, y la falla de Chatwoot no cambia la respuesta al visitante.
- Liquid, menciones y Markdown en cada campo llegan como texto.
- Una consulta del chat, un duplicado y un descarte no crean la fila.
- Ni la fila, en cualquier estado, ni el registro llevan datos personales. Al anonimizar se conservan los números del contacto y de la conversación.

### En staging, antes de producción

Con datos inventados, salvo la casilla de correo con la que se prueba.

**Preparación (DevOps)**

- [ ] Una bandeja de correo de prueba en la cuenta de staging, que envíe y reciba, sin robot ni automatizaciones.
- [ ] Un agente de prueba que atienda el chat y **no** esté en esa bandeja. Si hay que crear el usuario, lo confirma el dueño.
- [ ] `CHATWOOT_FORMULARIO_INBOX_ID` en staging, con el sí del dueño, y reiniciar. El registro dice «[CRM] El formulario abre conversaciones en la bandeja …».

**Prueba**

| # | Quién | Hace | Tiene que pasar |
|---|---|---|---|
| 1 | Dueño | Envía el formulario de `www-dev` con su nombre de prueba, una casilla propia, un teléfono inventado y un mensaje | El sitio confirma el envío. A la casilla no le llega nada |
| 2 | Dueño | Abre la conversación nueva en Chatwoot | Una sola, en la bandeja de prueba. Los datos y el mensaje están en una nota privada |
| 3 | Dueño | Contesta desde ahí | Llega a la casilla, con el asunto «Re: Tu consulta a DataMaq» y sin la nota |
| 4 | Dueño | Contesta ese correo | Entra en la misma conversación |
| 5 | Dueño | Entra con el agente de prueba y busca a la persona en contactos, en su ficha y en el buscador, por nombre, teléfono y una palabra del mensaje. La sesión de la web mira con él | Ve el nombre y el correo. **No** ve la nota, el teléfono ni el mensaje |
| 6 | Dueño | Envía otro formulario, solo con teléfono, y contesta desde Chatwoot | La nota empieza con «Contestar por teléfono». El envío figura como fallido |
| 7 | DevOps | Cambia `CHATWOOT_API_URL` de staging a una dirección local que no responda y reinicia. El dueño envía un formulario. DevOps repone la dirección y reinicia | El sitio confirma el envío igual. En unos minutos aparece una sola conversación |
| 8 | DevOps | Lee las filas de `lead_notifications_outbox` de cada envío | Una sola conversación por consulta. Las filas `chatwoot` están en `sent`, con el número de la conversación. Ni ellas ni el registro tienen datos personales |

En el paso 7 no se apaga Chatwoot: también atiende producción.

En el paso 8, la fila `telegram` de cada consulta termina en `failed` (`gateway_not_sent`). Es lo esperado: staging no tiene canales de aviso configurados. Los avisos se comprueban en producción.

**Resultado, 2026-12-28**

- Pasos 1 a 7: bien. Una conversación por consulta. La enviada durante el corte se abrió sola unos 5 minutos después, y no se repitió.
- Paso 8: el registro tenía el nombre de la persona, porque staging no tiene canales de aviso. Se corrigió: ahora lleva el número de consulta. Falta confirmarlo con un envío más, con la corrección ya en staging.

**La sesión de la web** guía cada paso, anota hora y resultado, corrige lo que falle y repite los pasos afectados.

**Al terminar:** DevOps vacía la variable en staging y, con el sí del dueño, borra las conversaciones y los contactos de prueba.

### Publicación, si la prueba sale bien

1. Sesión de la web: poner en `last_updated` de `/privacidad` la fecha del día en que se publica.
2. Integrar los textos en `develop` y llevarlos a `main` en un release.
3. Comprobar que `/privacidad` los muestra en producción.
4. Recién entonces, con el sí del dueño, DevOps enciende la variable en producción.
5. Con la primera consulta real, DevOps comprueba que salió un aviso por canal, ni más ni menos, y que se abrió una sola conversación.

Si después se apaga, hay que volver atrás también los textos.

## Commits previstos

1. `feat(leads)`: fila de Chatwoot en la misma transacción, con sus estados.
2. `feat(leads)`: puerto, cliente de Chatwoot y armado de la nota.
3. `feat(leads)`: caso de uso y proceso de fondo, con la variable apagada.
4. `docs(chat)`: configuración y comprobaciones en `docs/referencia/chat.md`.
5. `docs(legal)`: `/privacidad`. Va en un PR en borrador, que no se integra hasta que la prueba en staging salga bien.
