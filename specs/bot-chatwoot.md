# Spec: bot de atención en www conectado a Chatwoot

> **Estado:** implementado en `feat/issue-261-bot-chatwoot`, pendiente de PR a `develop` · **Fecha:** 2026-12-20
> **Issue:** #261 · **Contrato de Chatwoot:** v4.21.0, verificado en su código fuente (no ejecutado contra un servidor real).

## 1. Objetivo y Contexto

Un bot de www atiende el primer contacto en el chat de Chatwoot: identifica la línea de servicio, la zona y los datos de contacto, registra la consulta como lead con origen `chat` y pasa la conversación a una persona. Ninguna consulta queda sin respuesta, aunque el dueño esté en una obra.

**MVP guiado** (reglas y botones, sin IA). Líneas: electrónica industrial (gráfica y papelera), limpieza de condensadores de A/A, control de demanda y potencia contratada, factor de potencia y multas por reactiva, y «Otra consulta».

**Fuera de alcance:** respuestas con IA, canal de WhatsApp dentro de Chatwoot, crear los agent bots y las etiquetas en Chatwoot (lo hace DevOps; ver `CONTRIBUTING.md`), y el texto de `/privacidad`.

## 2. Dominio & Puertos

`src/domain/chat/`:
- `entities.py`: `Paso` (inicio, línea, localidad, nombre, empresa, contacto, descripción, listo), `EstadoChat` inmutable, `Opcion`, `MensajeBot`, `SolicitudLead`, `ContextoChat`, `Respuesta`, y las cinco `LINEAS`.
- `horario.py`: `HorarioAtencion` y `leer_horario()`; formato `lun-vie 08:00-18:00 America/Argentina/Buenos_Aires`. Sin feriados.
- `ports.py`: `ResponderGateway` (hoy un adaptador de reglas; un modelo de IA se enchufa acá sin tocar el resto) y `ConversacionesGateway` (enviar, guardar atributos, derivar).

## 3. Casos de Uso & DTOs

- `application/chat/dtos/chatwoot_dto.py`: lectura del payload del webhook y `interpretar()`, que decide si un evento se atiende o se ignora.
- `application/chat/mappers/chat_mapper.py`: el estado del bot vive en los atributos de la conversación (`bot_*`), así el servidor no guarda nada.
- `application/chat/use_cases/atender_mensaje.py`: una vuelta del bot. Reusa `SubmitLeadUseCase` (origen `chat`, clave de envío `chatwoot-<conversación>`).
- Adaptadores: `adapters/chat/gateways/responder_por_reglas.py` (flujo), `gateways/chatwoot_gateway.py` (API), `controllers/webhook_controller.py` (firma y atención). Router fino: `/integraciones/chatwoot/webhook`. Composición: `infrastructure/composicion/chat.py`.

**Flujo:** saludo y teléfono o email (validación básica) → línea (se omite si la página la trae en el atributo `linea`) → localidad (se omite si la trae en `localidad`) → nombre → empresa → descripción → handoff: estado `open`, etiqueta `linea-<línea>` y aviso de cuándo responde un técnico. Si el visitante escribe «humano», «persona», «agente», «asesor» u «operador», se deriva de inmediato; con el contacto dejado ya hay lead.

**Registro en dos tiempos (2026-12-22):** al recibir el contacto se registra el lead (nombre «Visitante del chat» hasta saberlo) y sale el aviso interno; al derivar se completan nombre, empresa, mensaje, localidad y servicio del mismo lead (`completar_por_clave`), sin un segundo aviso. El mensaje del bot que confirma un registro nuevo lleva `content_attributes.datamaq_evento = "consulta_registrada"`, que el sitio usa para medir.

**Decisiones:**
- **Autenticación:** Chatwoot 4.21.0 firma el webhook con HMAC-SHA256 sobre `<timestamp>.<cuerpo>` (cabeceras `X-Chatwoot-Timestamp` y `X-Chatwoot-Signature: sha256=<hex>`) usando el secreto del agent bot. Se verifica con comparación en tiempo constante y se rechaza una marca de tiempo de más de 5 minutos.
- **Bucles:** se ignora todo lo que no sea un mensaje entrante de un visitante en una conversación `pending`, las notas privadas y lo enviado por el bot o por agentes (el bot recibe sus propios mensajes de vuelta).
- **Idempotencia:** el id del último mensaje procesado se guarda en `bot_ultimo_mensaje`; un reintento no responde dos veces. Se marca antes de responder (a lo sumo una vez).
- **Respuesta rápida:** el webhook responde 202 y atiende en segundo plano; hay un candado por conversación.
- **Datos de contacto:** un bot no puede editar contactos en Chatwoot 4.21.0. Nombre, empresa y teléfono o email viajan como atributos de la conversación y al lead; no se escriben en el contacto.
- **Selección:** se aceptan las dos formas, el `submitted_values` de un `message_updated` (selector del widget) y el texto escrito (número, valor o título). Si el widget repite como texto la opción ya elegida, se ignora una vez. Cuál de las dos manda el widget real se verifica en staging.
- **Etiquetas:** el bot no las crea (su token no debe administrar). Si falta una, lo registra y deriva igual.
- **Horario (P-11):** lunes a viernes de 8 a 18, hora de Buenos Aires, configurable con `CHAT_HORARIO_ATENCION`. En horario: «en breve». Antes de las 8 en un día hábil: «hoy a partir de las 08:00». Después de las 18 o en fin de semana: «el próximo día hábil (el lunes) a partir de las 08:00». Sin la variable: «a la brevedad». Fuera de horario el bot igual registra el pedido.
- **Privacidad:** nunca se loguea el token ni el contenido de los mensajes; los errores registran solo el tipo y la conversación.
- **Apagado:** sin `CHATWOOT_API_URL`, `CHATWOOT_ACCOUNT_ID`, `CHATWOOT_BOT_TOKEN` y `CHATWOOT_WEBHOOK_SECRET` el webhook responde 404.

## 4. Matriz de Pruebas (RED Suite)

- `tests/unit/test_chat_horario.py`: 7:59, 8:00, 17:59, 18:00, sábado, viernes 18:30 (→ lunes), zona horaria y horarios ilegibles.
- `tests/unit/test_chat_flujo.py`: flujo completo y lead, saludo con cinco líneas, localidad de la landing, reintento, dato inválido, pedir una persona, fuera de horario, sin horario, selección y eco, elección por título, respondedor intercambiable, etiqueta ausente, y los motivos para ignorar un evento (incluido el contrato del payload con la forma de la v4.21.0).
- `tests/e2e/test_chatwoot_webhook.py`: apagado (404), sin firma o ajena (401), firma vieja, cuerpo alterado, firma válida (202 y atención), mensajes del propio bot, error sin filtrar datos, payload ilegible.

## 5. Desglose de Commits Atómicos

1. `feat`: bot de atención guiado (dominio, aplicación, adaptadores, router y configuración).
2. `feat`: etiqueta ausente no frena el traspaso y redacción del horario.
3. `docs`: esta spec y la guía de configuración en `CONTRIBUTING.md`.

## 6. Criterios del Gauntlet

`./scripts/quality_gate.sh` en verde (ruff, pyright, arquitectura, pruebas con cobertura ≥ 85 %). Sin cambios en la CSP. Validación diferida: prueba de punta a punta contra Chatwoot real cuando exista el inbox de staging.

## Archivos adjuntos

El webhook trae `attachments` cuando el mensaje tiene archivos (`Message#webhook_data`, Chatwoot v4.21.0). El bot siempre acusa recibo. Sin texto, además repite lo que falta según el paso; en la descripción el archivo alcanza y deriva. Con texto, sigue el flujo normal. Límite: antes de derivar la conversación sigue `pending`, así que si la persona abandona ahí, el archivo queda sin que nadie lo vea.

## Preguntas frecuentes, filtro y prioridad (#285)

`ResponderConPreguntas` envuelve al flujo guiado por el mismo puerto, así que el flujo no cambia:

- **Preguntas:** solo si el mensaje pregunta algo («Pilar» como localidad no dispara la respuesta de cobertura). Contesta con los textos de `data/asistente/` y repite la pregunta que estaba pendiente. En la descripción, contesta y además deriva.
- **Sin respuesta conocida:** si llega cuando se pide un dato (localidad, nombre, empresa), deriva con la pregunta como descripción.
- **Fuera de alcance:** residencial o T1. Avisa una vez, sigue el flujo y queda con la etiqueta `fuera-de-alcance` y prioridad baja. No se aplica a la limpieza de condensadores.
- **Prioridad (`toggle_priority`, permitido al token de un bot en la v4.21.0):** alta si la descripción habla de una parada, un corte o una multa; baja si está fuera de alcance; media en el resto.
- **Contención:** ver `CONTRIBUTING.md`. Pruebas en `tests/unit/test_chat_preguntas.py`.
