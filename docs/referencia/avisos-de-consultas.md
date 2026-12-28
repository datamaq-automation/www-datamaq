# Avisos de consultas

Cada consulta avisa al equipo por correo y Telegram. El aviso queda guardado en `lead_notifications_outbox` hasta que sale por todos los canales configurados.

- **Reintentos:** solo por el canal que falló, a los 1, 2, 5, 15, 30 y 60 minutos del intento anterior, y después cada hora hasta las 24 horas.
- **Medición (GA4) y hub:** no se repiten, salvo que sea seguro que no lo procesaron (sin conexión, 429 o 503). Se reintentan solo mientras falte avisar al equipo.
- **Aviso demorado:** pasados 10 minutos, el mensaje dice cuándo llegó la consulta.
- **Posible repetido:** si un canal entrega pero corta antes de confirmarlo, el aviso puede llegar dos veces.
- **Alarma:** si a los 53 minutos un canal sigue sin salir, llega un aviso por el que funciona, con el número de consulta y sin datos de la persona. Se repite una vez, al abandonar.
- **Si no funciona ningún canal,** la alarma queda solo en el registro, como error.
- **Vigilancia:** un canal caído en el primer envío suma en `smtp_send_failures_total`.
- **Qué falta:** `error_message` dice, por ejemplo, `falta: telegram (ConnectTimeout)`.

Los plazos están en `src/domain/leads/services/avisos.py`.
