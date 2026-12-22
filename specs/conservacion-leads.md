# Spec: conservación de consultas (24 meses y 10 años)

> **Estado:** implementado en `feat/issue-261-conservacion-leads` · **Fecha:** 2026-12-20 · **Issue:** #261
> **Decisión del dueño:** 2026-12-20, repo padre (`decisions/2026-12-20_conservacion-consultas-24-meses-clientes-10-anios.md`).

## 1. Objetivo y Contexto

La Ley 25.326 (art. 4, inc. 7) pide destruir los datos que dejan de ser necesarios. Las consultas del formulario y del chat (ambas son filas de `leads`; las del chat con `lead_source = "chat"`) no tenían plazo.

- **No convertidas en trabajo:** se anonimizan a los **24 meses del último contacto**.
- **Convertidas** (presupuesto aceptado, orden o factura): se conservan **10 años** (CCyC art. 328) y después se anonimizan igual.
- El texto de `/privacidad` y el borrado van en el mismo cambio: un test ata el texto a las constantes del código.

## 2. Cómo se guardan hoy los leads (verificado en el código)

Tabla `leads` (`src/infrastructure/persistence/mysql/models.py`), una fila por consulta, más dos tablas que cuelgan de ella.

| Grupo | Columnas |
|---|---|
| Datos personales | `name`, `first_name`, `last_name`, `email`, `phone`, `company`, `comment` (el mensaje) |
| Identificadores de clic | `gclid`, `gbraid`, `wbraid`, `fbclid` |
| Datos técnicos que pueden identificar | `page_location` (la URL puede traer `gclid`), `raw_referrer`, `user_agent`, `captcha_token` |
| Texto libre | `rejection_reason` |
| Estadística (se conserva) | `created_at`, `utm_source`, `utm_medium`, `utm_campaign`, `utm_term`, `utm_content`, `lead_source`, `traffic_source`, `landing_slug`, `cta_element`, `servicio_interes` (la línea), `geographic_location` (la localidad), `distribuidora`, `potencia_kw`, `preferred_contact_channel`, `status` |
| Ciclo de vida | `contacted_at`, `quoted_at`, `closed_at` |

- **IP:** la tabla `leads` no guarda la IP. El único identificador de red es la IP de los registros técnicos del servidor, que ya rotan a los 30 días (sección 5 de `/privacidad`).
- `lead_notifications_outbox.payload` repite nombre, teléfono, correo y mensaje del lead (JSON). `lead_submissions` guarda solo una clave aleatoria y el id, y su purga ya existe (30 días).
- **No existía una marca de «convertida».** `status`, `closed_at` y `rejection_reason` existen pero ningún código los escribe: no se infiere la conversión de ellos.

## 3. Modelo

Migración `alembic/versions/10_add_lead_retention.py` (`c9f1a3d7e2b5`), dos columnas nulas en `leads` y un índice:
- `converted_at` (NULL = no convertida, el valor por defecto): cuándo pasó a trabajo.
- `anonymized_at`: cuándo se anonimizó; hace idempotente la tarea.
- Ninguna consulta existente queda convertida ni anonimizada. El `INSERT` de leads no usa las columnas nuevas, así que la migración puede aplicarse antes o después del release sin afectar `/ready`. **Hay que aplicarla antes de habilitar el timer.**

**Último contacto** = la fecha más reciente entre `created_at`, `contacted_at`, `quoted_at`, `closed_at` y `converted_at` (`RegistroRetencion.ultimo_contacto`). **Vence** cuando `último contacto + plazo` es anterior a ahora: justo en el plazo todavía se conserva. Los meses son de calendario (31 ene + 1 mes = 28 feb).

## 4. Anonimización

`src/infrastructure/cli/anonimizar_leads.py` (`--dry-run` solo cuenta; imprime únicamente conteos). Caso de uso `AnonimizarLeadsUseCase`; dominio puro en `src/domain/leads/services/retencion.py`; SQL en `LeadRepositorySQL.anonimizar`.

- **Se vacían:** `first_name`, `last_name`, `email`, `phone`, `company`, `gclid`, `gbraid`, `wbraid`, `fbclid`, `page_location`, `raw_referrer`, `user_agent`, `captcha_token`, `rejection_reason`; `name` y `comment` pasan a `[anonimizado]` (son NOT NULL).
- **Se conservan:** fecha, línea, localidad, origen y las UTM, más lo de la tabla de arriba.
- **Outbox:** el `payload` de sus notificaciones queda en `{}` y se borra el `error_message`.
- **Idempotente:** `WHERE anonymized_at IS NULL`. Corre en lotes de 200.
- **Salvaguarda:** un test exige que toda columna de `leads` esté clasificada como borrada, reemplazada o conservada: si alguien agrega una columna (por ejemplo una IP), el test falla hasta que decida su destino.
- **Fuera de alcance:** los avisos que ya salieron por correo y Telegram, las copias de respaldo (rotan solas) y las conversaciones de Chatwoot (las trata DevOps en la VPS, con su propio mecanismo).

## 5. Conversión

`src/infrastructure/cli/marcar_convertida.py --id <lead> | --email <correo> [--fecha AAAA-MM-DD]` pone `converted_at`. Nada del sitio lo hace solo: lo corre el dueño o DevOps cuando se acepta un presupuesto o se emite una orden o factura. Hacerlo antes de que la consulta cumpla 24 meses: una ya anonimizada no se puede marcar (devuelve 0 y sale con código 1).

## 6. Pruebas y gauntlet

- `tests/unit/test_retencion_leads.py`: meses de calendario, bordes de 24 meses (menos y más un día) y de 10 años, último contacto.
- `tests/integration/test_conservacion_leads.py` (SQLite real): bordes, datos vaciados y estadísticas conservadas, outbox limpio, convertida intacta, convertida vencida a los 10 años, contacto reciente que reinicia el plazo, dry-run e idempotencia, marcado por correo, los dos comandos de punta a punta sin imprimir datos personales, y la clasificación de columnas.
- `tests/unit/test_privacidad_texto.py`: la sección 5 dice 24 meses y 10 años según las constantes del código.
- `./scripts/quality_gate.sh` en verde. La prueba contra la base de MySQL real queda como validación diferida (el SQL es estándar y las pruebas usan SQLite).
