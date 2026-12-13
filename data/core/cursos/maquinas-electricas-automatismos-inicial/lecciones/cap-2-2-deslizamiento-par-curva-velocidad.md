### El deslizamiento

El **deslizamiento** (`s`) mide cuánto se atrasa el rotor respecto del campo giratorio. Se expresa en porcentaje:

**s = (n_s − n) / n_s × 100**

donde `n_s` es la velocidad de sincronismo y `n` la velocidad real del eje.

Un motor de 4 polos a 50 Hz tiene n_s = 1500 rpm. Si su chapa dice 1440 rpm, el deslizamiento a plena carga es (1500−1440)/1500 = **4 %**. En motores industriales típicos el deslizamiento nominal está entre 2 % y 6 %.

Dos casos límite ayudan a fijar el concepto:

- **Motor detenido** (n = 0): s = 100 %. Máxima velocidad relativa, máxima tensión inducida, **máxima corriente**. Por eso la corriente de arranque es tan alta.
- **Motor en vacío** (n ≈ n_s): s ≈ 0. Casi no hay inducción y el par es apenas el necesario para vencer el rozamiento.

El deslizamiento **crece con la carga**: cuanto más se exige al motor, más se frena y más par produce. Es un mecanismo de autorregulación.

### La curva par-velocidad

Es el gráfico que resume el comportamiento del motor y es imprescindible para elegirlo bien.

| Punto de la curva | Nombre | Valor típico (× par nominal) |
| :--- | :--- | :--- |
| Arranque (n = 0) | Par de arranque o de rotor bloqueado | 1,5 a 2,5 |
| Zona intermedia | Par mínimo (silla) | 1,2 a 1,8 |
| Máximo de la curva | Par máximo o de vuelco | 2 a 3 |
| Régimen normal | Par nominal | 1 |

La parte que va del par máximo al sincronismo es la **zona estable de trabajo**: es casi una recta y es donde el motor opera siempre. Si la carga aumenta, el motor baja un poco de vueltas, sube el deslizamiento y entrega más par hasta equilibrarse.

### El punto crítico: el par de vuelco

Si la carga exige más par que el **par máximo**, el motor no puede compensar: pierde velocidad, el deslizamiento se dispara, la corriente sube y el motor se cala. La protección térmica debe actuar antes de que el bobinado se dañe.

Un dato que se paga caro por desconocerlo: **el par máximo varía con el cuadrado de la tensión**. Si por una caída de tensión el motor recibe 10 % menos, su par máximo cae cerca de un 19 %. Muchas "fallas de motor" son en realidad problemas de tensión en la línea.

### La corriente de arranque

Al arrancar directo, un motor jaula de ardilla toma entre **5 y 8 veces** su corriente nominal. Ese pico no daña al motor si es breve, pero provoca caídas de tensión en la instalación, hace parpadear la iluminación y puede disparar protecciones. De este problema nacen todos los métodos de arranque suave que verás en el curso.

### Micro-desafío práctico

> Tomá la chapa de un motor de 4 polos y calculá su deslizamiento nominal. Después estimá la corriente de arranque multiplicando la nominal por 6. Preguntate: ¿el tablero y el cable que alimentan ese motor están preparados para ese pico?

### Resumen

- El deslizamiento es el atraso del rotor frente al campo y **es necesario** para que haya par.
- Con el motor detenido s = 100 %: de ahí la corriente de arranque de 5 a 8 veces la nominal.
- La curva par-velocidad define par de arranque, par máximo y zona estable de trabajo.
- Superar el **par de vuelco** cala el motor.
- El par máximo cae con el **cuadrado** de la tensión: una caída del 10 % cuesta casi 20 % de par.
