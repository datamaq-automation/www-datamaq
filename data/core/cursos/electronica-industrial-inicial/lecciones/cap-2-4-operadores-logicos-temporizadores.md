### La lógica de contactos

Toda decisión en un automatismo puede expresarse con tres operaciones lógicas básicas. En el lenguaje **escalera** (*ladder*) del PLC, cada operación se dibuja con contactos:

- **AND (Y):** dos contactos en **serie**. La salida se activa solo si ambos están cerrados.
- **OR (O):** dos contactos en **paralelo**. La salida se activa si al menos uno está cerrado.
- **NOT (NO):** un contacto **normalmente cerrado (NC)** del programa. Conduce cuando el bit que examina vale 0, es decir, cuando la señal está ausente.

### Tablas de verdad

**AND:**

| A | B | Salida |
| :--- | :--- | :--- |
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

**OR:**

| A | B | Salida |
| :--- | :--- | :--- |
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 1 |

**NOT:**

| A | Salida |
| :--- | :--- |
| 0 | 1 |
| 1 | 0 |

### Ejemplo: arranque seguro de un motor

Bajo el principio industrial de **seguridad positiva** (*fail-safe*), todo dispositivo de seguridad o parada en campo (setas de emergencia, fines de carrera de resguardo, contactos del relé térmico) se cablea físicamente con contactos **normalmente cerrados (NC)**. Esto garantiza que ante un corte de cable, borne flojo o falla de alimentación, el circuito se abra y la entrada del PLC caiga inmediatamente a `0`.

Por lo tanto, en estado seguro y de operación normal, las entradas del PLC reciben tensión y sus bits internos valen **1**:
- `Puerta_cerrada`: vale 1 cuando el resguardo está cerrado físicamente (circuito cerrado).
- `Termico_ok`: vale 1 cuando el relé térmico no disparó (circuito cerrado).
- `Marcha`: pulsador NA en campo que vale 1 solo mientras el operador lo presiona.

En el programa en lenguaje escalera (*ladder*), para verificar que una condición segura se cumple examinamos que el bit valga 1 usando un contacto **normalmente abierto de examen** (`┤ ├` o examen si está cerrado / *examine if closed*):

```
 Marcha   Puerta_cerrada    Termico_ok             Motor
──┤ ├───────────┤ ├─────────────┤ ├────────────────( )──
```

La lógica equivalente en expresión booleana:

```
Motor = Marcha AND Puerta_cerrada AND Termico_ok
```

> **Regla de oro: contacto físico NC vs contacto de examen en el programa.**
> El cableado físico NC en campo asegura que el bit en memoria sea `1` mientras el sistema sea seguro. En el diagrama Ladder, el contacto `┤ ├` examina si ese bit vale `1`. Si se corta un cable de la puerta de seguridad, la entrada pasa a `0`, el contacto `┤ ├` no conduce y el motor se detiene de inmediato. Jamás se debe invertir la lógica por software para compensar un cableado inseguro.

### Temporizadores

Los temporizadores agregan la dimensión **tiempo** a la lógica. Los dos tipos básicos:

- **TON (temporizador a la conexión / retardo a la conexión):** la salida se activa **después** de que la entrada permanece activa, de forma continua, durante el tiempo configurado. Si la entrada se desactiva antes de ese tiempo, el conteo se reinicia y la salida no se activa.
- **TOF (temporizador a la desconexión / retardo a la desconexión):** la salida se activa apenas se activa la entrada y se mantiene activa durante el tiempo configurado **después** de que la entrada se desactiva.

**Uso típico:** en una secuencia de arranque estrella-triángulo de un motor, el temporizador espera unos segundos antes de conmutar de estrella a triángulo.

### Contadores

Los contadores cuentan eventos (flancos de subida de una entrada). Permiten, por ejemplo, detener una línea al completar 100 piezas, o activar una alarma cada N ciclos. Combinados con temporizadores, permiten secuencias completas.

### Micro-desafío práctico

> Escribí en expresión booleana la condición para encender una lámpara `L` que debe activarse cuando se presiona `A` **y** no está bloqueado por `B`, **o** bien cuando se presiona `C` directamente. Luego dibujá el circuito escalera equivalente.

### Resumen

- Las tres operaciones lógicas: **AND** (serie), **OR** (paralelo) y **NOT** (contacto NC del programa).
- Una bobina se activa según la combinación de contactos que la alimentan.
- Un contacto NC del programa mira el valor del bit; no depende de si el contacto físico en campo es NA o NC.
- Los **temporizadores** (TON/TOF) agregan retardo a la conexión o desconexión.
- Los **contadores** cuentan eventos y habilitan secuencias y alarmas.
