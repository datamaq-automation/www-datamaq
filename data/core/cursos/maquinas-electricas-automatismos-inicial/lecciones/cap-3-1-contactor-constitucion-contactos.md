### Qué es un contactor

El **contactor** es un interruptor accionado eléctricamente y con retorno automático a la posición de reposo. Su función es permitir que un circuito de baja potencia (un pulsador de 24 V que puede accionar un operario) gobierne un circuito de gran potencia (un motor de 380 V y decenas de amperes). Esa separación entre **mando** y **fuerza** es el corazón del automatismo cableado.

### Constitución interna

**Circuito electromagnético.** Una **bobina** que, al ser alimentada, magnetiza un núcleo fijo y atrae hacia él una **armadura móvil**. Un juego de resortes devuelve todo a la posición de reposo cuando la bobina se desenergiza.

**Contactos.** Solidarios a la armadura móvil, se abren o cierran con ella.

**Cámara apagachispas.** Al abrir un circuito con corriente aparece un arco eléctrico. La cámara lo estira, lo enfría y lo extingue, evitando que los contactos se suelden.

### Los dos tipos de contactos

| Tipo | Símbolo/denominación | En reposo | Con bobina energizada |
| :--- | :--- | :--- | :--- |
| Normalmente abierto (NA / NO) | Contacto de cierre | Abierto | Cerrado |
| Normalmente cerrado (NC) | Contacto de apertura | Cerrado | Abierto |

"Normalmente" siempre significa **con la bobina sin alimentar**. Es una convención de la que depende toda la lectura de esquemas.

### Contactos principales y auxiliares

Los **contactos principales** (o de potencia) son tres, robustos y con cámara apagachispas: son los que alimentan el motor. Se numeran con una sola cifra: 1-2, 3-4, 5-6.

Los **contactos auxiliares** son más pequeños, manejan corrientes de mando y se usan para la lógica del automatismo (autorretención, enclavamientos, señalización). Se numeran con dos cifras: la primera indica el número de orden y la segunda la función (1-2 para NC, 3-4 para NA). Así, `13-14` es un auxiliar NA y `21-22` es un auxiliar NC.

### La marcación de bornes

La bobina se identifica como **A1** y **A2**. En el circuito de fuerza, la entrada del contactor es **L1-L2-L3** y la salida hacia el motor **T1-T2-T3** (o 1-3-5 y 2-4-6).

### Criterios de selección

Dos parámetros mandan:

1. **Categoría de empleo.** `AC-1` para cargas resistivas, **`AC-3` para motores jaula de ardilla** (el caso habitual), `AC-4` para maniobras severas con inversiones y frenados frecuentes.
2. **Tensión de la bobina.** Debe coincidir con la del circuito de mando: 24 V CC, 24 V CA, 220 V CA. Alimentar una bobina de 24 V con 220 V la destruye instantáneamente.

Un contactor bien elegido en AC-3 soporta la corriente de arranque de 5 a 8 veces la nominal sin degradarse.

### Micro-desafío práctico

> Con la hoja de datos de un contactor, anotá: tensión de bobina, categoría de empleo, corriente nominal y qué contactos auxiliares trae de fábrica. Después contá cuántos contactos NA y NC libres te quedarían si usaras uno para autorretención. Ese conteo es lo que define si necesitás un bloque auxiliar adicional.

### Resumen

- El contactor permite que un circuito de **mando** débil gobierne un circuito de **fuerza** potente.
- La bobina (A1-A2) atrae la armadura; los resortes la devuelven al desenergizar.
- **NA** cierra al energizar, **NC** abre; "normalmente" siempre se refiere a la bobina sin alimentar.
- Principales (1-2, 3-4, 5-6) para el motor; auxiliares (13-14, 21-22) para la lógica.
- Se selecciona por **categoría AC-3** para motores y por la tensión de bobina del mando.
