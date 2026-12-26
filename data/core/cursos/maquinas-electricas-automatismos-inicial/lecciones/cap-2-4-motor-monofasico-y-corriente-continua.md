### El problema del motor monofásico

Con una sola fase no se puede generar un campo giratorio: se genera un campo **alternativo pulsante**, que crece y decrece sobre un mismo eje. Un campo así no arranca al rotor; si lo empujás a mano, el motor sigue girando en el sentido en que lo lanzaste, pero solo no arranca. Todo el diseño del motor monofásico consiste en resolver ese arranque.

### Cómo se resuelve

La estrategia común es agregar un **bobinado auxiliar** desfasado en el espacio, alimentado con una corriente desfasada en el tiempo, para simular durante el arranque un sistema bifásico que sí produce campo giratorio.

| Tipo | Cómo desfasa | Par de arranque | Aplicación típica |
| :--- | :--- | :--- | :--- |
| Fase partida | Bobinado auxiliar de alta resistencia | Bajo | Ventiladores pequeños |
| Capacitor de arranque | Capacitor en serie con el auxiliar | Alto | Bombas, compresores chicos |
| Capacitor permanente | Capacitor siempre conectado | Medio | Ventiladores de aire acondicionado |
| Doble capacitor | Uno de arranque y uno de marcha | Muy alto | Compresores exigentes |
| Espira de sombra | Espira en cortocircuito en el polo | Muy bajo | Motores muy pequeños |

En los tipos con capacitor de arranque, un **interruptor centrífugo** desconecta el bobinado auxiliar cuando el motor alcanza el 70-80 % de su velocidad. Cuando ese interruptor falla, el motor zumba y no arranca, o se recalienta: es una de las averías más frecuentes.

Para invertir el giro de un monofásico se permutan las conexiones **del bobinado auxiliar** respecto del principal, no las de la línea.

### El motor de corriente continua

El motor de CC tiene un **inductor** (campo, en el estator) y un **inducido** (armadura, en el rotor), y suma dos piezas que definen su carácter: el **colector** (o conmutador) y las **escobillas**, que invierten mecánicamente la corriente del inducido para mantener el par siempre en el mismo sentido.

Su gran virtud histórica fue la facilidad de regulación: la velocidad se controla con la tensión del inducido y el par con la corriente, de manera casi independiente y muy lineal. Su gran defecto es el mantenimiento: las escobillas se desgastan, el colector se ensucia y produce chispas, lo que lo excluye de atmósferas explosivas.

Según cómo se conecte el campo respecto de la armadura:

- **Excitación serie:** par de arranque altísimo, pero se embala si queda sin carga. Tracción.
- **Excitación paralela (shunt):** velocidad muy estable. Máquinas herramienta.
- **Excitación compuesta:** combina ambas características.

### Por qué hoy pierde terreno

El variador de frecuencia le dio al motor asincrónico trifásico la regulación de velocidad que antes solo ofrecía el de continua, sin escobillas ni mantenimiento. Por eso la mayoría de las aplicaciones nuevas usan asincrónico con variador, y el motor de CC queda para casos puntuales o instalaciones existentes.

### Micro-desafío práctico

> Identificá un motor monofásico en tu casa o taller y determiná su tipo de arranque (buscá si tiene capacitor visible, sin desarmarlo). Después pensá cómo lo harías girar al revés y verificá si el fabricante lo permite; en muchos casos, el bobinado auxiliar no es accesible.

### Resumen

- Una sola fase produce campo **pulsante**, no giratorio: el monofásico necesita un artificio para arrancar.
- El bobinado auxiliar (con o sin capacitor) crea el desfasaje necesario; el interruptor centrífugo lo desconecta.
- El giro del monofásico se invierte permutando el **bobinado auxiliar**.
- El motor de CC regula velocidad con facilidad pero exige mantenimiento de escobillas y colector.
- El variador de frecuencia desplazó al motor de CC en la mayoría de las aplicaciones nuevas.
