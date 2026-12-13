### Por qué se llama asincrónico

El motor de inducción se llama **asincrónico** porque su rotor nunca alcanza la velocidad del campo giratorio. Y no es un defecto: es una condición de funcionamiento. Si el rotor girara exactamente a la velocidad del campo, no habría movimiento relativo entre ambos, no habría variación de flujo, no se induciría tensión en el rotor y por lo tanto no habría par. El motor solo produce par mientras "va atrás" del campo.

### Las partes que lo componen

**Estator (parte fija).** Es la carcasa con el paquete de chapas magnéticas y los bobinados. Las chapas están apiladas y aisladas entre sí para reducir las corrientes parásitas (Foucault) que calentarían el hierro inútilmente. En los bobinados se conectan las tres fases: son los que crean el campo giratorio.

**Rotor (parte móvil).** Es el cilindro montado sobre el eje. Es donde el motor asincrónico se distingue de todos los demás.

**Elementos mecánicos.** Rodamientos, tapas, ventilador de refrigeración y caja de bornes.

### La jaula de ardilla

En el rotor jaula de ardilla no hay bobinas, ni escobillas, ni colector, ni conexión eléctrica alguna con el exterior. Hay simplemente **barras conductoras** (aluminio o cobre) alojadas en las ranuras del rotor y **cortocircuitadas en ambos extremos** por dos anillos. El conjunto se parece a la rueda de ejercicio de una ardilla, de ahí el nombre.

El funcionamiento es directo: el campo giratorio del estator barre las barras, induce en ellas una tensión, esa tensión hace circular una corriente muy alta (están en cortocircuito) y esa corriente, dentro del campo magnético, produce una fuerza. La suma de fuerzas sobre todas las barras es el par que hace girar el eje.

**La consecuencia industrial es enorme:** el rotor no requiere ningún mantenimiento eléctrico. No hay contactos que se desgasten. Por eso este motor domina la industria.

### La caja de bornes

Los seis bornes del bobinado (U1-V1-W1 y U2-V2-W2) se llevan a una caja donde, con **puentes**, se define la conexión:

| Conexión | Puentes | Cada bobina recibe |
| :--- | :--- | :--- |
| Triángulo (Δ) | U1-W2, V1-U2, W1-V2 | La tensión de línea completa |
| Estrella (Y) | U2-V2-W2 unidos entre sí | Tensión de línea / √3 |

### El rotor bobinado

Existe una variante, el **rotor bobinado** (o de anillos rozantes), donde el rotor sí tiene bobinas conectadas al exterior a través de anillos y escobillas. Permite insertar resistencias externas para lograr un par de arranque muy alto con corriente moderada. Es más caro y requiere mantenimiento, y se reserva para cargas de arranque pesado (molinos, grandes cintas).

### Micro-desafío práctico

> Abrí (con el equipo desenergizado y bloqueado) la caja de bornes de un motor trifásico y fotografiá la posición de los puentes. Determiná si está en estrella o en triángulo, y comparalo con la tensión de la chapa y la tensión de la red. ¿Está bien conectado?

### Resumen

- Es asincrónico porque **necesita** girar más lento que el campo para producir par.
- El estator crea el campo giratorio; el rotor recibe corriente por inducción, sin contacto.
- La **jaula de ardilla** son barras cortocircuitadas por dos anillos: cero mantenimiento eléctrico.
- Los puentes de la caja de bornes definen la conexión estrella o triángulo.
- El rotor bobinado permite alto par de arranque, pero cuesta más y exige mantenimiento.
