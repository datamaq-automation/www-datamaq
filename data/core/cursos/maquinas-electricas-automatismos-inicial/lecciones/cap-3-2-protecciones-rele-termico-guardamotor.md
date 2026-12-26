### Dos peligros distintos, dos protecciones distintas

Un motor puede dañarse por dos motivos que no se combaten con el mismo dispositivo:

- **Cortocircuito:** corriente enorme e instantánea por una falla de aislación. Exige un corte en milisegundos.
- **Sobrecarga:** corriente moderadamente superior a la nominal, sostenida en el tiempo (una cinta trabada, una bomba forzada). No dispara un magnético, pero cocina el bobinado lentamente.

Confundirlas es la causa clásica de motores quemados "sin motivo aparente".

### El relé térmico

Protege contra **sobrecarga**. Funciona con **bimetales**: dos metales de distinto coeficiente de dilatación unidos entre sí. La corriente del motor los calienta, se curvan de manera desigual y, superado un umbral, accionan un contacto.

Su gran virtud es que **imita térmicamente al motor**: no dispara por el pico de arranque (que es breve) pero sí por una sobrecarga sostenida. Su curva es inversa: cuanto mayor la sobrecarga, más rápido actúa.

Sus dos contactos auxiliares son fundamentales:

| Contacto | Función |
| :--- | :--- |
| 95-96 (NC) | Se intercala en el mando para cortar la bobina del contactor |
| 97-98 (NA) | Alimenta una baliza o sirena de alarma |

El relé térmico **no corta la potencia por sí mismo**: abre el circuito de mando, y es el contactor el que efectivamente desconecta el motor.

Se regula con un dial: hay que ajustarlo a la **corriente nominal de la chapa**, considerando la conexión real del motor. Un térmico regulado al máximo "para que no moleste" es una protección inexistente.

Muchos relés incorporan además **protección diferencial de fases**, que detecta la falta de una fase. Ese es el defecto más destructivo: un motor trifásico funcionando con dos fases toma corrientes desbalanceadas altísimas y se quema rápido.

### El guardamotor

El **guardamotor** es un interruptor magnetotérmico específico para motores: integra en un solo aparato el disparo **magnético** (cortocircuito, instantáneo) y el **térmico** (sobrecarga, retardado), más maniobra manual y capacidad de corte.

| Aspecto | Relé térmico | Guardamotor |
| :--- | :--- | :--- |
| Protege sobrecarga | Sí | Sí |
| Protege cortocircuito | No | Sí |
| Corta la potencia | No (actúa sobre el mando) | Sí |
| Requiere fusibles aguas arriba | Sí | No |

### Las dos arquitecturas de tablero

1. **Clásica:** fusibles (o interruptor) + contactor + relé térmico.
2. **Compacta:** guardamotor + contactor. Menos componentes, menos cableado y coordinación garantizada por el fabricante. Es la más usada hoy.

En ambos casos el orden físico es el mismo: protección → contactor → motor.

### Micro-desafío práctico

> Tomá un motor de 7,5 kW / 380 V. Calculá su corriente nominal, elegí el rango de regulación de relé térmico que necesitás y verificá que el dial pueda ajustarse a ese valor. Después pensá qué pasaría si el térmico quedara regulado en el tope y no en la corriente de chapa. No abras un tablero para comprobarlo: eso lo hace solo personal electricista habilitado.

### Resumen

- **Cortocircuito** y **sobrecarga** son fallas distintas y requieren protecciones distintas.
- El relé térmico usa bimetales, tolera el pico de arranque y actúa sobre el **circuito de mando** (95-96).
- Debe regularse a la corriente nominal real del motor, nunca al máximo.
- La protección de falta de fase evita el daño más frecuente y destructivo.
- El **guardamotor** integra magnético y térmico, y reemplaza a la dupla fusibles + relé térmico.
