# Conservación de las consultas

La Ley 25.326 (art. 4, inc. 7) pide destruir los datos personales que dejan de ser necesarios. Alcanza a las consultas del formulario y a las del chat: las dos se guardan en la tabla `leads`.

| Consulta | Plazo | Desde |
|---|---|---|
| No se convirtió en un trabajo | 24 meses | El último contacto |
| Se convirtió (presupuesto aceptado, orden o factura) | 10 años (CCyC, art. 328) | El último contacto |

Al vencer el plazo, la consulta se **anonimiza**: se borran los datos que identifican a la persona y queda la estadística. Lo decidió el dueño el 2026-12-20.

Los plazos están en `src/domain/leads/services/retencion.py`, y una prueba exige que `/privacidad` diga los mismos.

## Qué se borra y qué queda

- **Se borra:** nombre, empresa, teléfono, correo, mensaje, identificadores de clic, página y referencia de origen, navegador y motivo de rechazo. También el contenido de los avisos internos guardados.
- **Queda:** fecha, línea de servicio, localidad, origen de la visita y campaña.

La tabla no guarda la dirección IP. Si alguien agrega una columna, `tests/integration/test_conservacion_leads.py` falla hasta que se decida si se borra o se conserva.

**No alcanza a** los avisos que ya salieron por correo y Telegram, las copias de respaldo (vencen solas) ni las conversaciones de Chatwoot (las trata DevOps en el servidor).

La tabla `chat_esperas` no entra en estos plazos: guarda números de conversación y horas, sin datos de la persona ([chat](chat.md)).

## Lo que el formulario creó en Chatwoot

Cada consulta puede haber creado un contacto (nombre y correo) y una conversación. La anonimización no llega ahí, pero conserva sus números. Esta lectura da lo que hay que borrar a mano:

```sql
SELECT o.lead_id, o.payload, l.anonymized_at
  FROM lead_notifications_outbox o JOIN leads l ON l.id = o.lead_id
 WHERE o.channel = 'chatwoot' AND l.anonymized_at IS NOT NULL;
```

`payload` trae la cuenta, el contacto y la conversación.

1. Si el contacto no tiene otras conversaciones, borrar el contacto: Chatwoot borra también la conversación.
2. Si tiene otras, borrar solo la conversación.
3. Si `conversacion` es `null`, no se creó o no se pudo confirmar: buscarla en ese contacto, por el atributo `consulta_id`.
4. Si `payload` dice `{}`, no hay un contacto confirmado, y después de anonimizar ya no hay correo para buscarlo.

Por eso, **antes** de cada corrida mensual hay que buscar en Chatwoot, por nombre y correo, las que están por vencer sin contacto confirmado, y borrar lo que aparezca:

```sql
SELECT l.id, l.name, l.email, o.status
  FROM lead_notifications_outbox o JOIN leads l ON l.id = o.lead_id
 WHERE o.channel = 'chatwoot' AND o.payload = '{}' AND l.anonymized_at IS NULL
   AND l.created_at < NOW() - INTERVAL 22 MONTH;
```

Esta lectura muestra datos personales: no pegarla en ningún mensaje.

## Cómo se calcula

- El último contacto es la fecha más reciente entre el alta, el contacto, el presupuesto, el cierre y la conversión. Los meses son de calendario.
- Justo en el plazo todavía se conserva: vence al pasarlo.
- La tarea se puede repetir sin efectos nuevos: saltea lo ya anonimizado.
- Ninguna parte del sitio marca una consulta como convertida: se hace con el comando.

## Comandos

Desde la raíz de la app, con su `.env`. Solo imprimen conteos:
```bash
python3 -m src.infrastructure.cli.anonimizar_leads --dry-run     # cuenta lo que se anonimizaría, sin tocar nada
python3 -m src.infrastructure.cli.anonimizar_leads               # anonimiza
python3 -m src.infrastructure.cli.marcar_convertida --id <id-del-lead>
python3 -m src.infrastructure.cli.marcar_convertida --email <correo> [--fecha AAAA-MM-DD]
```
Marcar la consulta como convertida (presupuesto aceptado, orden o factura) **antes** de que cumpla 24 meses: una ya anonimizada no se puede marcar.

## Lo que crea DevOps en la VPS

El timer no se programa desde el repo.
1. Comprobar que el entorno tenga la migración `10_add_lead_retention` **antes** de habilitar el timer. La aplica el despliegue.
2. Un timer de systemd mensual (el día 1 a las 04:50, después del respaldo) que corra `src/infrastructure/cli/anonimizar_leads.py --dry-run` como el usuario `datamaq`, en la carpeta de la app y con su `.env`, manteniendo `--dry-run` fijo hasta que el dueño apruebe el modo real.
3. Que el timer avise por Telegram todos los meses aunque el conteo sea 0, sin pegar líneas de log con datos.
