### Dos cosas distintas que se pagan
Tu factura de electricidad cobra **dos cosas diferentes**, y confundirlas es el error más común:

- **Energía (kWh):** lo que consumiste durante el período. Es el *odómetro*: se acumula con el tiempo.
- **Potencia (kW):** la velocidad con que se consume en un momento dado. Es el *velocímetro*: mide qué tan fuerte se usa la instalación.

Una planta puede consumir poca energía total y aun así pagar mucha potencia si concentra su consumo en pocos momentos intensos. Por eso conviene leer los dos renglones por separado.

> En este curso, **kW** es potencia y **kWh** es energía. Nunca los mezclamos.

### Franjas horarias: punta, resto y valle
La misma energía no cuesta igual a cualquier hora. La **energía** se cobra por franjas; que la **potencia** también se divida depende de la distribuidora:

- **Energía (kWh):** en tarifas de gran demanda (T3 y T5) se mide en **tres franjas**: **punta**, **resto** y **valle**. El valle es la franja más barata.
- **Potencia (kW):** en Edenor y Edesur no se divide por franjas: hay un cargo por la potencia **contratada** y otro por la **adquirida** (la máxima del mes), a cualquier hora. En EDELAP, las grandes demandas (T3) sí contratan potencia en **punta** y **fuera de punta**.

En el modelo de DataMaq, la **franja de punta es de 18:00 a 23:00**. Las horas exactas de cada franja las define tu distribuidora: revisalas en tu factura.

Cada renglón responde a una decisión distinta:

| Renglón de la factura | Qué mide | Decisión que habilita |
| :--- | :--- | :--- |
| Energía en punta / resto / valle | Cuánta energía usaste en cada franja | Mover procesos que pueden esperar a la franja de valle (la más barata) |
| Potencia contratada y adquirida | La capacidad reservada y la máxima registrada en el mes | Revisar cuánta capacidad reservaste (lo vemos en la próxima lección) |

### Consumo de base
Una parte de la energía se consume sin producir nada: luces, compresores o climatización encendidos de noche o los fines de semana. A esto se le llama **consumo de base**. No aparece como renglón propio: está dentro de los kWh. Para verlo, compará la energía de un fin de semana sin producción con la de un día hábil.

### Ejemplo ilustrativo
Una planta consume 10.000 kWh en el mes. Si 2.000 kWh se consumen en fin de semana sin producción, esa energía no produjo nada: es el primer lugar donde mirar.

### Qué hacer
1. Abrí tu última factura y ubicá los renglones de **energía** y de **potencia**.
2. Anotá cuáles son los renglones de **punta**, **resto** y **valle** de energía, y los de potencia (contratada y adquirida, o por franja si tu distribuidora la divide).
3. Compará el consumo de un fin de semana con el de un día hábil. Si la diferencia es chica, hay consumo de base para revisar.

### Para leer más
La guía [Cómo detectar que estás pagando potencia contratada de más](/guias/detectar-potencia-contratada-de-mas) profundiza en cómo revisar la potencia contratada en tu factura.
