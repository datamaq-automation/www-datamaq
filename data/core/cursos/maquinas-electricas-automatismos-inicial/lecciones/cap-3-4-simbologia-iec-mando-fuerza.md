### El plano es el idioma común

Un esquema eléctrico es el documento que permite que quien montó el tablero, quien lo mantiene diez años después y quien lo modifica hablen el mismo idioma. La norma **IEC 60617** define los símbolos; la **IEC 61346** y la vieja **DIN 40719** definen cómo identificar cada aparato.

### La división fundamental: mando y fuerza

Todo automatismo cableado se dibuja en **dos esquemas separados**:

| Esquema | Qué representa | Trazo | Tensión típica |
| :--- | :--- | :--- | :--- |
| **Fuerza** (o potencia) | El camino de la energía hacia el motor | Grueso | 380 V trifásica |
| **Mando** (o maniobra) | La lógica que decide | Fino | 24 V o 220 V |

Se dibujan por separado porque responden a preguntas distintas: el de fuerza responde "por dónde circula la corriente del motor", el de mando responde "bajo qué condiciones arranca". Un mismo contactor aparece en ambos: sus contactos principales en fuerza y su bobina en mando, unidos por la **referencia cruzada** de su denominación.

### Identificación de los componentes

Cada aparato lleva una letra de función y un número de orden:

- **Q** — Aparatos de corte de potencia (Q1: interruptor general)
- **KM** — Contactores (KM1, KM2)
- **KA** — Relés auxiliares
- **KT** — Relés temporizados
- **F** — Protecciones (F1 fusibles, F2 relé térmico)
- **S** — Aparatos de mando (S0 paro, S1 marcha)
- **H** — Señalización (H1 lámpara)
- **M** — Motores (M1)

La convención habitual reserva **S0 para el paro** y S1, S2… para las marchas.

### Cómo se lee un esquema de mando

Se dibuja entre dos líneas horizontales de alimentación y se lee **de arriba hacia abajo**, siguiendo cada rama vertical. Cada rama es una condición: la bobina del extremo se energiza solo si todos los contactos en serie del camino están cerrados.

Una rama típica de marcha-paro se lee así: desde la línea, pasa por el contacto NC del térmico (F2 95-96), luego por el NC del pulsador de paro (S0), luego por el NA del pulsador de marcha (S1) —con el auxiliar de KM1 en paralelo—, y llega a la bobina de KM1 (A1-A2).

### Numeración de bornes

Los conductores del mando se numeran de forma correlativa (1, 3, 5…) y esa numeración se marca físicamente en el cable con anillos. Sin esa correspondencia entre plano y tablero, localizar una falla se vuelve adivinanza. Es la diferencia entre resolver una parada en diez minutos o en dos horas.

### Estados de reposo

Todos los símbolos se dibujan **en estado de reposo**: sin tensión, sin accionamiento manual y sin bobinas energizadas. Es la única forma de que dos personas interpreten el mismo dibujo igual.

### Micro-desafío práctico

> Tomá el esquema de arranque directo de un motor y hacé la lista de materiales completa a partir del plano: identificá cada componente por su denominación (Q, F, KM, S, H, M) e indicá en qué esquema aparece, si en fuerza, en mando o en ambos.

### Resumen

- La simbología IEC 60617 y la identificación por letras hacen que un plano sea legible por cualquiera.
- Todo automatismo se documenta en **dos esquemas**: fuerza (trazo grueso) y mando (trazo fino).
- Un contactor aparece en ambos: contactos principales en fuerza, bobina en mando.
- Las letras de función (Q, KM, KT, F, S, H, M) y el criterio S0 = paro son convenciones estables.
- Los símbolos se dibujan **en reposo**, y la numeración de bornes debe existir también en el cable.
