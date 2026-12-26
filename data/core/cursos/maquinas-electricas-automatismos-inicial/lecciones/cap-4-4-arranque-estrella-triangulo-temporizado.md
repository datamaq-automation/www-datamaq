### La idea

El arranque **estrella-triángulo** aprovecha lo que viste en la lección 2.3: conectado en estrella, un motor recibe en cada bobina la tensión dividida por √3, y como el par depende del cuadrado de la tensión, desarrolla **un tercio del par y toma un tercio de la corriente** que en triángulo.

La estrategia es entonces: arrancar en estrella (con corriente reducida), dejar que el motor tome velocidad y, ya cerca del régimen, conmutar a triángulo para que trabaje a plena potencia.

### La condición que habilita el método

El motor debe poder funcionar **en triángulo a la tensión de la red**. Con una red de 380 V, hace falta un motor de chapa **380/660 V**. Un motor 220/380 V no sirve: en esa red debe trabajar en estrella de forma permanente y no admite este arranque.

Además hacen falta los **seis bornes** accesibles en la caja, sin puentes fijos.

### Los tres contactores

| Contactor | Función |
| :--- | :--- |
| `KM1` (línea) | Alimenta el motor; permanece cerrado todo el tiempo |
| `KMY` (estrella) | Une U2-V2-W2 formando el punto neutro |
| `KMΔ` (triángulo) | Cierra los puentes de triángulo |

`KMY` y `KMΔ` **nunca** pueden cerrar juntos: sería un cortocircuito entre fases. Se enclavan eléctricamente con contactos NC cruzados, igual que en la inversión de giro, y conviene sumar enclavamiento mecánico.

### La secuencia con el temporizador

El **relé temporizado** `KT1` (a la conexión, *on delay*) es el que ordena la maniobra:

1. Se pulsa marcha. Cierran `KM1` y `KMY`: el motor arranca **en estrella** con un tercio de la corriente. Arranca a contar `KT1`.
2. El motor acelera hasta aproximadamente el 80-90 % de su velocidad.
3. Vence el tiempo de `KT1`: se abre `KMY`.
4. Tras una **pausa muerta** de unas decenas de milisegundos, cierra `KMΔ` y el motor pasa a plena tensión.

Esa pausa entre la apertura de estrella y el cierre de triángulo es esencial: da tiempo a que se extinga el arco en `KMY` y evita el cortocircuito. Los temporizadores específicos para esta maniobra ya la incorporan.

### El ajuste del tiempo

Se regula típicamente entre **5 y 10 segundos**, según la inercia de la carga. El criterio es conmutar cuando el motor ya casi alcanzó su velocidad.

- **Tiempo corto:** conmuta con el motor lento y aparece un **pico de corriente casi igual al de un arranque directo**, perdiendo todo el beneficio.
- **Tiempo largo:** el motor permanece en estrella sin poder acelerar más, sobrecalentándose.

### La limitación de fondo

En estrella el par también cae a un tercio. Si la carga exige más par que ese, el motor **no acelera** y la maniobra fracasa. Por eso este arranque solo sirve para cargas que arrancan **en vacío o con par resistente bajo**: bombas centrífugas, ventiladores, compresores que arrancan descargados. Para una cinta cargada o un molino, no alcanza.

### Micro-desafío práctico

> Con los datos de la chapa y la tensión de red, verificá si un motor admite arranque estrella-triángulo. No abras la caja de bornes: eso lo hace solo personal electricista habilitado. Si no lo admite, indicá qué alternativa usarías y por qué.

### Resumen

- En estrella el motor toma **un tercio de la corriente** y entrega **un tercio del par** que en triángulo.
- Requiere motor con chapa 380/660 V en red de 380 V y los seis bornes accesibles.
- Usa tres contactores: línea, estrella y triángulo, con `KMY` y `KMΔ` **enclavados entre sí**.
- La **pausa muerta** entre estrella y triángulo evita el cortocircuito.
- Solo sirve para cargas de **par resistente bajo** en el arranque.
