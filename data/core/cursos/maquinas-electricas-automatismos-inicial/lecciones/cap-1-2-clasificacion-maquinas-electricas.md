### Un mapa para ordenar el mundo de las máquinas

Antes de intervenir cualquier equipo conviene saber **qué clase de máquina** tenés adelante, porque de eso dependen su protección, su arranque y su mantenimiento. La primera división es la más simple: máquinas **estáticas** (sin partes en movimiento) y máquinas **rotativas** (con un eje que gira).

### Máquinas estáticas: el transformador

El **transformador** es la única máquina eléctrica estática relevante. No convierte energía eléctrica en mecánica: convierte energía eléctrica en energía eléctrica con otra tensión y corriente, mediante acoplamiento magnético entre dos bobinados. Es el equipo de mayor rendimiento de toda la industria (típicamente 97-99 %) justamente porque no tiene rozamiento.

Sus usos habituales: elevar tensión para transportar, reducirla para distribuir, aislar galvánicamente un circuito y alimentar circuitos de mando en 24 V o 220 V desde una red de 380 V.

### Máquinas rotativas

Se subdividen según el tipo de corriente con la que trabajan:

| Familia | Tipo | Uso típico en planta |
| :--- | :--- | :--- |
| Corriente alterna | Asincrónica (inducción), jaula de ardilla | Bombas, ventiladores, cintas, compresores |
| Corriente alterna | Asincrónica de rotor bobinado | Cargas de arranque muy pesado |
| Corriente alterna | Sincrónica | Grandes potencias, corrección de cos φ |
| Corriente continua | Excitación serie, paralelo o compuesta | Tracción, procesos con regulación fina |
| Especiales | Paso a paso y servomotores | Posicionamiento preciso, robótica |

### Motor y generador: la misma máquina

Toda máquina rotativa es **reversible**. Si le entregás energía eléctrica y te devuelve par en el eje, funciona como **motor**. Si le entregás movimiento en el eje y te devuelve energía eléctrica, funciona como **generador** (alternador). Esta reversibilidad no es un dato de manual: es el fundamento del frenado regenerativo que vas a ver al final del vertical, donde un motor que desacelera se convierte momentáneamente en generador y devuelve energía.

### El criterio que domina la industria

En una planta típica, más del 80 % de los motores instalados son **asincrónicos trifásicos con rotor jaula de ardilla**. La razón es económica y práctica: no tienen escobillas ni colector, no requieren mantenimiento eléctrico del rotor, son robustos y baratos. Su contrapartida histórica —la dificultad para regular la velocidad— dejó de ser un problema con la aparición del variador de frecuencia.

### Micro-desafío práctico

> Recorré mentalmente una instalación que conozcas y hacé un inventario de cinco máquinas eléctricas. Clasificá cada una como estática o rotativa, y en las rotativas indicá si es de alterna o de continua. Marcá cuál de todas consume más energía al año: probablemente ahí esté la mayor oportunidad de ahorro.

### Resumen

- Las máquinas se dividen en **estáticas** (transformador) y **rotativas** (motores y generadores).
- El transformador transforma tensión, no energía eléctrica en mecánica, y por eso tiene el rendimiento más alto.
- Las rotativas se agrupan por tipo de corriente: asincrónicas, sincrónicas, de continua y especiales.
- Toda máquina rotativa es **reversible**: motor o generador según el sentido del flujo de energía.
- El asincrónico trifásico jaula de ardilla domina la industria por robustez y costo.
