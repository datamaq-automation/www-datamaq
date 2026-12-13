### El arranque más simple

El **arranque directo** (DOL, *direct on line*) consiste en aplicar al motor la tensión plena de la red en un solo golpe. Es el método más económico, el que menos componentes usa y el que entrega el máximo par de arranque disponible. Es también el que más perturba la instalación.

### El circuito de fuerza

Desde la red hacia el motor, el orden es siempre el mismo:

1. Interruptor general o seccionador `Q1`.
2. Protección contra cortocircuito: fusibles `F1` o guardamotor.
3. Contactos principales del contactor `KM1` (1-2, 3-4, 5-6).
4. Relé térmico `F2`.
5. Motor `M1`, conectado en la configuración que corresponda a su chapa.

### El circuito de mando

Es exactamente el circuito de autorretención de la lección anterior: térmico NC, paro NC, marcha NA con el auxiliar de `KM1` en paralelo, y la bobina de `KM1`. Se agrega habitualmente señalización: una lámpara verde `H1` en paralelo con la bobina (marcha) y una roja `H2` alimentada por el contacto NA 97-98 del térmico (falla).

### Las consecuencias eléctricas

| Magnitud | Valor en arranque directo |
| :--- | :--- |
| Corriente de arranque | 5 a 8 × I nominal |
| Par de arranque | 1,5 a 2,5 × par nominal |
| Duración del pico | Hasta que el motor alcanza régimen |

Ese pico de corriente provoca una **caída de tensión** en toda la instalación. Los síntomas son conocidos: las luces parpadean, otros equipos se resienten y, si la caída es grande, el propio motor pierde par (recordá que el par cae con el cuadrado de la tensión) y le cuesta arrancar. En casos severos dispara la protección general.

Además, el par se aplica de golpe: la máquina arranca con un tirón que castiga acoplamientos, correas, cadenas y reductores.

### Cuándo se puede usar

El criterio práctico se apoya en tres condiciones:

1. **Potencia moderada** respecto de la capacidad del transformador o de la acometida. Muchas distribuidoras fijan un límite (habitualmente entre 4 y 7,5 kW) para exigir arranque suave por encima de él.
2. **La carga tolera el tirón mecánico.** Un ventilador sí; una cinta cargada con material frágil, no.
3. **La red soporta el pico** sin afectar a otros consumidores.

Si alguna condición no se cumple, hay que ir a estrella-triángulo, arrancador suave o variador.

### Verificación del sentido de giro

Después del montaje, se energiza brevemente y se observa el sentido de rotación. Si es el contrario al deseado, se **permutan dos fases cualesquiera** en la salida del contactor. Nunca se intenta corregir cambiando conexiones internas del motor.

### Micro-desafío práctico

> Para un motor de 5,5 kW / 380 V / cos φ 0,85 / rendimiento 0,88, calculá la corriente nominal y el pico de arranque estimado (×6). Después buscá la corriente nominal del interruptor general del tablero donde lo instalarías y decidí si el arranque directo es viable o si necesitás un método suave.

### Resumen

- El arranque directo aplica tensión plena: es el más simple, barato y de mayor par disponible.
- Cuesta un pico de corriente de **5 a 8 veces la nominal** y un tirón mecánico en la carga.
- La fuerza lleva seccionador, protección de cortocircuito, contactor, térmico y motor.
- El mando es el circuito de autorretención con señalización de marcha y falla.
- Se usa en potencias moderadas; por encima del límite conviene un arranque suave.
