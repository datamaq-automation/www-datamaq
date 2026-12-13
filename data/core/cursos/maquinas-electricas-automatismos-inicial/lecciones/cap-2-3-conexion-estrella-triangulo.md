### Dos formas de conectar las mismas tres bobinas

Un motor trifásico tiene tres bobinados y seis puntas accesibles en la caja de bornes. Según cómo los unas, cada bobina recibe una tensión distinta y el motor entrega una potencia distinta. Elegir mal esta conexión es una de las maneras más rápidas de quemar un motor.

### Las definiciones que hay que separar

Se confunden permanentemente, así que conviene fijarlas:

- **Tensión de línea (U_L):** entre dos fases. En Argentina, 380 V.
- **Tensión de fase (U_F):** la que recibe cada bobina del motor.
- **Corriente de línea (I_L):** la que circula por el cable de alimentación.
- **Corriente de fase (I_F):** la que circula por cada bobina.

### Conexión estrella (Y)

Se unen entre sí los tres finales de bobina (U2-V2-W2), formando un punto común o neutro. Las tres puntas restantes van a la red.

- **U_F = U_L / √3** → con 380 V de línea, cada bobina recibe 220 V
- **I_F = I_L** → la corriente del cable es la misma que la de la bobina

### Conexión triángulo (Δ)

El final de cada bobina se une con el principio de la siguiente, formando un circuito cerrado, y de los tres vértices se sale a la red.

- **U_F = U_L** → cada bobina recibe los 380 V completos
- **I_L = √3 × I_F** → el cable lleva 1,73 veces la corriente de la bobina

### La comparación que importa

| Aspecto | Estrella (Y) | Triángulo (Δ) |
| :--- | :--- | :--- |
| Tensión en la bobina | U_L/√3 (220 V) | U_L (380 V) |
| Corriente de línea | Menor | Mayor (×3 respecto de Y) |
| Par desarrollado | ~1/3 del de Δ | 100 % |
| Uso | Arranque suave, red de mayor tensión | Marcha normal en 380 V |

El dato central: conectado en estrella, un motor recibe en cada bobina la tensión dividida por √3, y como el par depende del cuadrado de la tensión, **desarrolla aproximadamente un tercio del par y toma un tercio de la corriente** que en triángulo. Esa relación 1/3 es exactamente lo que se aprovecha en el arranque estrella-triángulo.

### Cómo decidir la conexión correcta

La regla es simple y sale de la chapa: **la tensión menor de la chapa corresponde a triángulo; la mayor, a estrella.**

- Chapa 380/660 V en red de 380 V → **triángulo**. (Y admite arranque Y-Δ.)
- Chapa 220/380 V en red de 380 V → **estrella**. (No admite arranque Y-Δ en esa red.)

Conectar en triángulo un motor 220/380 alimentado con 380 V significa aplicar 380 V a una bobina diseñada para 220 V: el motor se quema en minutos.

### Micro-desafío práctico

> Con la chapa de un motor 380/660 V, calculá la corriente de línea en triángulo y en estrella para una potencia de 5,5 kW. Verificá que la relación entre ambas sea cercana a 3, y explicá por qué esa relación hace del arranque estrella-triángulo una solución económica.

### Resumen

- En **estrella** cada bobina recibe U_L/√3; en **triángulo**, la tensión de línea completa.
- En triángulo la corriente de línea es √3 veces la de fase.
- La estrella entrega **un tercio del par y toma un tercio de la corriente** que el triángulo.
- La tensión **menor** de la chapa indica triángulo; la mayor, estrella.
- Una conexión equivocada con sobretensión en las bobinas destruye el motor.
