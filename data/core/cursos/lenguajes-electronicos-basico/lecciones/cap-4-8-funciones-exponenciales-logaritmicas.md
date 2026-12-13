### Funciones Exponenciales y Logarítmicas

En física y electrónica, muchos fenómenos no son lineales ni polinómicos, sino que responden a leyes **exponenciales** o **logarítmicas**. 

Para trabajar con estas funciones en MicroPython, necesitamos importar el módulo estándar `math` (o `umath` en placas con memoria restringida):

```python
import math
```

---

### 1. Funciones Exponenciales

Una **función exponencial** básica tiene la forma:

$$f(x) = a \cdot e^{k \cdot x}$$

Donde $e \approx 2.71828$ es la base del logaritmo natural (número de Euler). En MicroPython disponemos de `math.exp(x)`, que calcula $e^x$:

```python
import math

# Calcular e elevado a la 2 (e²)
resultado = math.exp(2)
print("e^2 =", resultado) # ~7.389
```

#### Aplicación Electrónica: Carga de un Capacitor en un Circuito RC

La tensión en un capacitor durante el proceso de carga a través de una resistencia $R$ viene dada por la ecuación:

$$v(t) = V_{cc} \cdot \left(1 - e^{-\frac{t}{R \cdot C}}\right)$$

Donde $\tau = R \cdot C$ es la **constante de tiempo** del circuito.

```python
import math

def voltaje_carga_capacitor(tiempo_t, vcc, r, c):
    tau = r * c
    exponente = -tiempo_t / tau
    voltaje = vcc * (1 - math.exp(exponente))
    return voltaje

# Parámetros: Vcc = 5V, R = 10 kΩ (10000 Ω), C = 100 µF (0.0001 F)
VCC = 5.0
R = 10000
C = 0.0001 # Constante de tiempo tau = 1.0 segundo

# Calculamos el voltaje a t = 1.0 segundo (1 tau)
v_1tau = voltaje_carga_capacitor(1.0, VCC, R, C)
print("Voltaje a t = 1 tau:", v_1tau, "V") # ~3.16 V (63.2% de Vcc)
```

---

### 2. Funciones Logarítmicas

La **función logarítmica** es la inversa de la función exponencial. 
El **logaritmo** responde a la pregunta: *¿a qué potencia debo elevar la base para obtener este número?*

#### Dominio y Restricción

El logaritmo solo está definido para números estrictamente **positivos** ($x > 0$). Si intentamos calcular `math.log(0)` o el logaritmo de un número negativo, MicroPython lanzará un error `ValueError`.

En MicroPython contamos con:
* `math.log(x)`: Logaritmo natural en base $e$ ($\ln(x)$).
* `math.log10(x)`: Logaritmo en base 10 ($\log_{10}(x)$).

```python
import math

val = 100
log_base10 = math.log10(val)
log_natural = math.log(val)

print("log10(100):", log_base10)  # 2.0
print("ln(100):", log_natural)     # ~4.605
```

#### Aplicación Electrónica: Cálculo de Decibeles (dB)

La escala logarítmica se utiliza ampliamente en audio, telecomunicaciones y respuesta en frecuencia para expresar ganancias o atenuaciones en **Decibeles (dB)**:

$$\text{Ganancia (dB)} = 20 \cdot \log_{10}\left(\frac{V_{salida}}{V_{entrada}}\right)$$

```python
import math

def calcular_ganancia_db(v_salida, v_entrada):
    if v_salida <= 0 or v_entrada <= 0:
        print("Error: Los voltajes deben ser mayores a cero para calcular logaritmos.")
        return None
    
    relacion = v_salida / v_entrada
    ganancia_db = 20 * math.log10(relacion)
    return ganancia_db

v_in = 1.0  # 1 Volt de entrada
v_out = 10.0 # 10 Volts de salida

db = calcular_ganancia_db(v_out, v_in)
print("Ganancia de tensión:", db, "dB") # 20.0 dB
```

---

### Micro-desafío Práctico

> Escribí una función `simular_descarga_capacitor(v_inicial, r, c)` que utilice un bucle `for` para mostrar el voltaje de descarga de un capacitor en los tiempos $t = 0, 1, 2, 3, 4, 5$ segundos.
>
> La fórmula de descarga es:
> $$v(t) = V_{inicial} \cdot e^{-\frac{t}{R \cdot C}}$$

---

### Resumen

* Las **funciones exponenciales** y **logarítmicas** requieren importar el módulo `math`.
* `math.exp(x)` permite simular procesos dinámicos transitorios (carga/descarga RC, temperatura).
* `math.log10(x)` y `math.log(x)` son clave para escalas en decibeles ($dB$) y caracterización de sensores.
* Siempre se debe validar que el argumento del logaritmo sea estrictamente positivo ($x > 0$) para prevenir errores `ValueError`.
