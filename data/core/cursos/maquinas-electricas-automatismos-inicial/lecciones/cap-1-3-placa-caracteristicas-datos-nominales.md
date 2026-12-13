### La chapa es la hoja de datos que siempre está disponible

La **placa de características** (o chapa) es el documento técnico que el fabricante deja adherido a la carcasa. Es la única fuente confiable para dimensionar protecciones, elegir conductores y programar un variador. Antes de tocar un motor, se lee la chapa.

### Qué dice cada dato

| Dato | Ejemplo | Para qué lo usás |
| :--- | :--- | :--- |
| Potencia | 7,5 kW / 10 HP | Potencia **mecánica** en el eje, no la consumida |
| Tensión | 380/660 V | Define si conectás en triángulo o estrella |
| Corriente | 15,5/8,9 A | Base para el térmico y la sección del cable |
| Frecuencia | 50 Hz | Referencia para el cálculo de velocidad |
| Velocidad | 1440 rpm | Velocidad a plena carga (ya con deslizamiento) |
| cos φ | 0,85 | Factor de potencia; impacta en la factura |
| Rendimiento | 89 % | Relación entre potencia útil y absorbida |
| Servicio | S1 | Régimen de trabajo (continuo, intermitente) |
| IP | IP55 | Protección contra polvo y agua |
| Aislación | F | Temperatura máxima admisible del bobinado |

### El error más caro: confundir potencia de eje con potencia consumida

La potencia de la chapa es la que el motor **entrega** en el eje. La que toma de la red es mayor, porque hay que cubrir las pérdidas. Para un motor trifásico:

**P_absorbida = P_eje / rendimiento**

y la corriente se obtiene de:

**I = P_absorbida / (√3 × U × cos φ)**

Un motor de 7,5 kW con rendimiento 0,89 no consume 7,5 kW: consume unos 8,4 kW. Dimensionar el cable o el térmico con el número equivocado es una de las causas más frecuentes de disparos y recalentamientos.

### La doble tensión y la conexión

Cuando la chapa indica **380/660 V**, está diciendo: el bobinado soporta 380 V si lo conectás en triángulo y 660 V si lo conectás en estrella. En una red argentina de 380 V ese motor va en **triángulo**. Ese mismo dato es el que habilita el arranque estrella-triángulo que verás en la lección 4.4.

Ojo con la lectura inversa: si la chapa dice 220/380 V, en una red de 380 V el motor va en **estrella**, y no admite arranque estrella-triángulo en esa red.

### Micro-desafío práctico

> Conseguí la foto de la chapa de un motor real. Calculá su potencia absorbida y su corriente nominal con las fórmulas de arriba, y compará el resultado con la corriente impresa. Si te da muy distinto, revisá si estás usando la tensión de línea correcta y la conexión que corresponde.

### Resumen

- La chapa es la fuente de verdad para proteger, cablear y parametrizar un motor.
- La potencia indicada es **mecánica de eje**; la absorbida es mayor por el rendimiento.
- La corriente nominal se calcula con `I = P/(√3·U·cos φ)` y es la base del relé térmico.
- La doble tensión (380/660) define la conexión: triángulo en la tensión menor, estrella en la mayor.
- Sin el dato de conexión correcto no se puede plantear un arranque estrella-triángulo.
