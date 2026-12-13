### El vínculo entre electricidad y movimiento

Toda **máquina eléctrica** se apoya en un solo hecho físico: electricidad y magnetismo son dos caras de lo mismo. Una corriente que circula por un conductor crea a su alrededor un campo magnético, y un campo magnético que varía frente a un conductor genera en él una tensión. Ese ida y vuelta explica por qué el mismo equipo puede funcionar como motor (consume energía eléctrica y entrega movimiento) o como generador (recibe movimiento y entrega energía eléctrica).

### Las tres leyes que vas a usar siempre

| Ley | Qué establece | Dónde se ve en la máquina |
| :--- | :--- | :--- |
| Ampère | La corriente genera campo magnético. | El bobinado del estator crea el campo. |
| Faraday | Un flujo magnético variable induce tensión. | En el rotor se induce tensión sin contacto. |
| Lenz | La corriente inducida se opone a la causa que la produjo. | El rotor "persigue" al campo y aparece el par. |

La ley de Lenz es la más importante para entender un motor: como la corriente inducida se opone al cambio, el rotor intenta acompañar al campo magnético. Esa oposición **es** la fuerza que hace girar al eje.

### El campo magnético giratorio

Acá está la clave del motor trifásico. Si ubicás tres bobinas separadas 120° en el estator y las alimentás con las tres fases de la red (que también están desfasadas 120° en el tiempo), el campo magnético resultante no queda quieto ni pulsa: **gira**. No se mueve ninguna pieza para lograrlo, gira por la propia secuencia de las fases.

La velocidad de ese campo se llama **velocidad de sincronismo** y depende solo de dos cosas:

**n_s = (120 × f) / p**

donde `f` es la frecuencia de la red (50 Hz en Argentina) y `p` el número de polos. Con 50 Hz y 2 polos: n_s = 3000 rpm. Con 4 polos: 1500 rpm. Con 6 polos: 1000 rpm.

De ahí se desprenden dos consecuencias enormes que vas a usar todo el curso:

1. La velocidad de un motor de inducción **no** se cambia con la tensión: se cambia con la frecuencia (esto es un variador) o con el número de polos.
2. Invertir dos fases cualesquiera invierte el sentido de giro del campo, y por lo tanto del motor.

### Micro-desafío práctico

> Buscá un motor trifásico en tu entorno (una bomba, un compresor, un ventilador). Anotá su frecuencia y calculá la velocidad de sincronismo para 2, 4 y 6 polos. Después comparala con las rpm que figuran en la chapa: la diferencia que encuentres es el deslizamiento, y lo estudiamos en la lección 2.2.

### Resumen

- Corriente y campo magnético se generan mutuamente: por eso una máquina puede ser motor o generador.
- Faraday explica la tensión inducida; **Lenz explica el par**.
- Tres bobinas a 120° alimentadas con tres fases producen un **campo giratorio** sin partes móviles.
- La velocidad de sincronismo `n_s = 120·f/p` depende de la frecuencia y los polos, no de la tensión.
- Permutando dos fases se invierte el sentido de giro.
