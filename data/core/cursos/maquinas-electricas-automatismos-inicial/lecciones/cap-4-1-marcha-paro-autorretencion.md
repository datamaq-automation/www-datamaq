### El problema que resuelve

Un pulsador vuelve solo a su posición de reposo. Si conectaras la bobina de un contactor directamente a un pulsador de marcha, el motor giraría únicamente mientras mantuvieras el dedo apretado. Necesitás que el circuito **recuerde** que fue arrancado. Esa memoria es la **autorretención** (o autoalimentación), y es el circuito fundacional de todo el automatismo cableado.

### El circuito

El esquema de mando, leído desde la línea de alimentación:

1. Contacto **NC** del relé térmico `F2` (95-96).
2. Contacto **NC** del pulsador de paro `S0`.
3. Contacto **NA** del pulsador de marcha `S1`.
4. Bobina del contactor `KM1` (A1-A2).

Y la pieza clave: **en paralelo con el pulsador de marcha `S1` se conecta un contacto auxiliar NA del propio `KM1`** (13-14).

### Cómo funciona, paso a paso

**Al pulsar marcha:** se cierra `S1`, la corriente llega a la bobina de `KM1`, el contactor cierra. Al cerrar, cierran también sus contactos principales (arranca el motor) **y su auxiliar 13-14**.

**Al soltar el pulsador:** `S1` se abre, pero la corriente ya tiene otro camino: el auxiliar 13-14, que está cerrado y en paralelo. La bobina sigue alimentada. **El contactor se sostiene a sí mismo.**

**Al pulsar paro:** `S0` es NC y está en serie con todo, así que al presionarlo se corta la alimentación de la bobina en cualquier punto del camino. El contactor cae, se abre el auxiliar 13-14 y la memoria se borra. Al soltar `S0`, el circuito no rearranca porque `S1` ya está abierto.

### Por qué el orden importa

El paro va **en serie y antes** de la rama de autorretención. Si lo pusieras después del nudo de paralelo, el auxiliar del contactor puenteraría el paro y la máquina no podría detenerse. Es un error clásico y peligroso.

### La propiedad de seguridad que se obtiene gratis

Este circuito da, sin componentes extra, la protección contra **rearranque tras corte de tensión**. Si se corta la energía, la bobina se desenergiza y el auxiliar se abre. Cuando la tensión vuelve, el circuito **no** rearranca solo: hace falta que alguien pulse marcha. Una máquina que rearrancara sola al volver la luz, con un operario con las manos adentro, sería un accidente esperando ocurrir.

### Tabla de estados

| Acción | S1 | Auxiliar 13-14 | Bobina KM1 | Motor |
| :--- | :--- | :--- | :--- | :--- |
| Reposo | Abierto | Abierto | Sin tensión | Parado |
| Pulso marcha | Cerrado | Cierra | Energizada | Arranca |
| Suelto marcha | Abierto | Cerrado | **Energizada** | Sigue |
| Pulso paro | Abierto | Abre | Sin tensión | Para |
| Vuelve la tensión | Abierto | Abierto | Sin tensión | **No arranca** |

### Micro-desafío práctico

> Dibujá el circuito y después simulá una falla: ¿qué pasa si el contacto auxiliar 13-14 queda pegado mecánicamente cerrado? ¿Podrías detener el motor con el pulsador de paro? Esa pregunta explica por qué en máquinas peligrosas la parada de emergencia corta también la potencia, no solo el mando.

### Resumen

- El pulsador no mantiene el estado: hace falta una **memoria**, y esa es la autorretención.
- Se logra poniendo un contacto **auxiliar NA del propio contactor en paralelo con el pulsador de marcha**.
- El paro (NC) va en serie y **antes** del nudo de autorretención.
- El térmico se intercala con su contacto NC para que una sobrecarga tire el circuito.
- Regala la protección contra **rearranque automático** al volver la tensión.
