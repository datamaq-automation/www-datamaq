### La interfaz entre el operario y la máquina

Los elementos de mando y señalización son la parte del automatismo que la persona toca y mira. Su elección no es estética: está normalizada, porque de ella depende que en una emergencia alguien reaccione bien sin pensar.

### Pulsadores

Un **pulsador** actúa mientras se lo mantiene presionado y vuelve solo a su posición de reposo. Esa vuelta automática es lo que obliga a usar el circuito de autorretención que verás en la lección 4.1.

| Elemento | Contacto | Color normalizado | Uso |
| :--- | :--- | :--- | :--- |
| Pulsador de marcha | NA | Verde o negro | Arrancar |
| Pulsador de paro | **NC** | Rojo | Detener |
| Parada de emergencia | **NC** con enclavamiento | Rojo sobre fondo amarillo | Corte seguro |
| Rearme | NA | Azul | Reponer tras falla |

**El punto crítico:** el pulsador de paro se cablea siempre con contacto **NC** (cerrado en reposo). Así, si el cable se corta o el contacto falla, el circuito se abre y la máquina **se detiene**. Si se cableara con NA, un cable cortado dejaría al operario sin posibilidad de parar la máquina. Este criterio se llama **lógica de seguridad positiva** o principio de falla segura, y no es negociable.

### Parada de emergencia

Es un pulsador tipo hongo, de color rojo sobre fondo amarillo, con **enclavamiento mecánico**: al golpearlo queda trabado y solo se libera girándolo o tirando de él. Debe ser accesible sin obstáculos y actuar sobre todo el circuito de mando. Después de liberarlo, la máquina no debe rearrancar sola: hace falta volver a pulsar marcha, condición que garantiza el circuito de autorretención.

### Selectores

Los **selectores** mantienen la posición elegida (no vuelven solos). Se usan para elegir modos de trabajo: manual/automático, local/remoto, o marcha/paro con posición estable. Pueden ser de dos o tres posiciones, y con llave cuando se quiere restringir el acceso.

### Señalización luminosa

Los colores también están normalizados y conviene respetarlos:

- **Rojo:** falla o condición peligrosa. Requiere acción inmediata.
- **Amarillo:** advertencia, condición anormal, valor cercano al límite.
- **Verde:** máquina en marcha, condición normal y segura.
- **Azul:** acción obligatoria del operario.
- **Blanco:** información general, tensión presente.

### El montaje

Los elementos se instalan en perforaciones normalizadas de **22 mm** sobre la puerta del tablero o en botoneras. Son modulares: sobre el mismo cuerpo frontal se montan por detrás los bloques de contactos NA o NC que necesites. Al cablear, respetá el grado IP de la envolvente: un tablero a la intemperie mal sellado convierte cualquier botonera en un punto de falla.

### Micro-desafío práctico

> Diseñá en papel la botonera de una cinta transportadora: marcha, paro, emergencia y señalización de marcha y falla. Indicá el color de cada elemento y si su contacto es NA o NC. Justificá especialmente por qué el paro y la emergencia son NC.

### Resumen

- El pulsador vuelve solo a reposo; el selector mantiene la posición.
- **Paro y emergencia se cablean con contacto NC** por el principio de falla segura.
- La parada de emergencia es tipo hongo, enclavada, y no debe permitir rearranque automático.
- Los colores están normalizados: rojo falla, amarillo advertencia, verde marcha, azul acción, blanco información.
- El montaje es modular en perforación de 22 mm, respetando el grado IP del tablero.
