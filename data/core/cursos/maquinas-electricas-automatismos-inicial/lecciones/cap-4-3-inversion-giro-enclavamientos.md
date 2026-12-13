### Invertir el giro

Para que un motor trifásico gire al revés basta con **permutar dos fases** cualesquiera de su alimentación: eso invierte el sentido del campo giratorio. El automatismo lo resuelve con dos contactores: `KM1` alimenta el motor en secuencia normal (L1-L2-L3) y `KM2` lo alimenta con dos fases cruzadas (L3-L2-L1).

### El riesgo que define todo el circuito

Si `KM1` y `KM2` cerraran al mismo tiempo, sus contactos principales unirían directamente dos fases de la red: **cortocircuito franco**. La consecuencia es la destrucción de los contactores y el disparo de la protección general, con arco eléctrico dentro del tablero.

Por eso el circuito de inversión no se trata de "hacerlo andar en los dos sentidos": se trata de **garantizar que nunca cierren los dos a la vez**. Todo lo demás es secundario.

### Las tres capas de protección

**1. Enclavamiento eléctrico por contactos auxiliares (imprescindible).**
En serie con la bobina de `KM1` se coloca un contacto **NC de `KM2`**, y en serie con la bobina de `KM2` un contacto **NC de `KM1`**. Así, mientras uno está cerrado, mantiene abierto el camino de la bobina del otro. Es un cruce simétrico y es la protección principal.

**2. Enclavamiento mecánico (recomendado).**
Es un accesorio físico que se monta entre ambos contactores e impide mecánicamente que las dos armaduras bajen a la vez. Protege incluso si un contacto auxiliar falla o si alguien acciona manualmente el contactor.

**3. Enclavamiento por pulsadores.**
Se usan pulsadores con doble contacto: el NA arranca su sentido y el NC corta la bobina del sentido contrario. Permite pasar de un giro al otro sin apretar paro, pero **no reemplaza** al enclavamiento eléctrico.

### El circuito de mando

Sobre la línea, después del térmico NC y el paro `S0` NC, se abren **dos ramas en paralelo**:

- Rama derecha: pulsador `S1` (NA) con auxiliar NA de `KM1` en paralelo → contacto **NC de `KM2`** → bobina `KM1`.
- Rama izquierda: pulsador `S2` (NA) con auxiliar NA de `KM2` en paralelo → contacto **NC de `KM1`** → bobina `KM2`.

Cada rama tiene su propia autorretención; el paro y el térmico son comunes a ambas.

### La inversión con motor girando

Pasar directamente de un sentido al otro con el motor en marcha se llama **frenado por contracorriente**, y no es una maniobra inocente: la corriente puede superar la de arranque y el esfuerzo mecánico es severo. Cuando la aplicación lo exige, hay que temporizar el cambio o elegir contactores de categoría **AC-4**.

| Enclavamiento | Protege contra | Obligatorio |
| :--- | :--- | :--- |
| Eléctrico (auxiliares NC cruzados) | Doble energización por lógica | Sí |
| Mecánico | Falla de contacto o accionamiento manual | Muy recomendable |
| Por pulsadores | Error de operación | Complementario |

### Micro-desafío práctico

> Dibujá el mando de inversión completo y después simulá esta falla: el contacto NC de `KM2` queda soldado cerrado. ¿Qué ocurre si se pulsa el sentido contrario estando `KM2` cerrado? Esa respuesta justifica por qué se agrega el enclavamiento mecánico además del eléctrico.

### Resumen

- El giro se invierte **permutando dos fases**, con dos contactores.
- Si ambos cierran a la vez se produce un **cortocircuito entre fases**.
- El **enclavamiento eléctrico** cruzado con contactos NC es obligatorio.
- El **enclavamiento mecánico** cubre las fallas que el eléctrico no puede ver.
- Invertir con el motor girando es frenado por contracorriente: exige contactores AC-4 o temporización.
