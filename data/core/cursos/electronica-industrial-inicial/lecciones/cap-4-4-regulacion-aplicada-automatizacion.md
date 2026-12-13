### Del algoritmo al proceso real

Un PID "en el papel" es una ecuación. En la planta, es un bloque que corre dentro de un PLC o un controlador dedicado, conectado a sensores y actuadores reales. Esta lección repasa cómo se **aplica** la regulación a la automatización industrial.

### Dónde vive el PID

El control PID puede implementarse en:

- **PLC:** como bloque de función PID dentro del programa (la opción más común en automatización).
- **Controlador dedicado:** un lazo simple (temperatura de un horno) con su propio PID.
- **Variador de frecuencia:** PID interno para regular caudal o presión (ej. bomba).
- **SCADA/DCS:** en sistemas distribuidos de gran escala.

### Casos típicos por variable

| Variable | Actuador típico | Control habitual |
| :--- | :--- | :--- |
| Temperatura | Resistencia, quemador, válvula de vapor | PI o PID |
| Presión | Válvula, variador de bomba | PI |
| Nivel | Bomba, válvula de llenado | P o PI |
| Caudal | Válvula proporcional, VFD | PI |
| Velocidad / posición | Servomotor, VFD | PID (con rampas) |

### El lazo PID y el tiempo de muestreo en el autómata

Un error frecuente es suponer que el algoritmo PID se ejecuta en cada ciclo de scan principal del PLC. En un autómata industrial real, la duración del ciclo de scan (OB1 o tarea continua) es **variable y dependiente de la carga de código**, lo que rompería la base matemática de las constantes de tiempo de las partes integral (*Ti*) y derivativa (*Td*).

Por esa razón, los lazos PID se ejecutan siempre en **tareas periódicas temporizadas por interrupción** (ej. bloques cíclicos como OB35 en Siemens S7-300 o OB30 en S7-1200/1500, o tareas periódicas de tiempo fijo en Rockwell / IEC 61131-3), completamente desacopladas del scan principal.

De este modo se garantiza un **período de muestreo** (*Ts*) estrictamente constante y adaptado a la dinámica del proceso:

- **Procesos rápidos** (presión, caudal, velocidad): muestreo corto y preciso (10 ms a 100 ms).
- **Procesos lentos** (temperatura, niveles en grandes tanques): muestreo en el orden de segundos (1 s a 5 s).

Un muestreo mal elegido degrada la regulación: si es excesivamente lento, el control reacciona tarde y genera oscilaciones; si es innecesariamente rápido, sobrecarga la CPU y amplifica el ruido de alta frecuencia del sensor.

### Arranque y seguridades

Al aplicar la regulación conviene cuidar:

1. **Rampas de consigna:** subir/bajar el SP gradualmente para no saturar el actuador.
2. **Límites de salida (MV min/max):** proteger el actuador (ej. no abrir la válvula más de 90%).
3. **Modo manual/automático:** permitir al operador tomar control en arranque o falla.
4. **Anti-windup:** evitar que el término integral se "dispare" cuando el actuador está saturado.

### El anti-windup explicado

Si el actuador llega a su tope (ej. válvula 100% abierta) y el error persiste, el término integral sigue acumulando un valor enorme. Cuando el error cambia de signo, esa acumulación tarda en "descargarse" y provoca un sobrepico. El **anti-windup** congela o limita la integral mientras la salida está saturada.

### Micro-desafío práctico

> Un sistema de bombeo regula presión con un VFD y un PID interno. ¿Qué protecciones configurarías (rampa, límites, anti-windup) y por qué? Justificá cada una en una línea.

### Resumen

- El PID se implementa en **PLC, controladores dedicados, VFD o DCS**.
- El **período de muestreo** debe ajustarse a la dinámica del proceso.
- Se agregan **rampas**, **límites de MV** y **modo manual/automático** por seguridad.
- El **anti-windup** evita el sobrepico causado por la saturación del término integral.
