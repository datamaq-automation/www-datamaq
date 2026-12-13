### Valor Absoluto en MicroPython

El **valor absoluto** de un número real representa su magnitud o distancia respecto al cero, sin importar su signo. Matemáticamente se denota como $|x|$.

En MicroPython, el valor absoluto se calcula mediante la función nativa `abs()`:

```python
temperatura_delta = -5.4
magnitud = abs(temperatura_delta)

print("Diferencia bruta:", temperatura_delta) # -5.4
print("Magnitud absoluta:", magnitud)         # 5.4
```

#### Aplicación Electrónica: Margen de Error en Medición

En instrumentación y control, el valor absoluto es fundamental para evaluar el **error absoluto** entre la lectura de un sensor y el valor de referencia esperado, independientemente de si la desviación es positiva o negativa:

```python
def calcular_error_absoluto(valor_medido, valor_referencia):
    return abs(valor_medido - valor_referencia)

lectura_adc = 4.92 # Volts medidos
referencia = 5.00  # Volts teóricos

error = calcular_error_absoluto(lectura_adc, referencia)
print("Error absoluto de medición:", error, "V")
```

---

### Funciones Polinómicas

Una **función polinómica** es una expresión de la forma:

$$y = f(x) = a_n x^n + a_{n-1} x^{n-1} + \dots + a_1 x + a_0$$

Donde $a_n, \dots, a_0$ son constantes (coeficientes) y $n$ es un entero no negativo que indica el grado del polinomio.

#### Implementación en MicroPython

En MicroPython podemos definir funciones personalizadas con `def` para evaluar polinomios usando el operador de potencia `**`:

##### Ejemplo: Función Cuadrática ($y = a x^2 + b x + c$)

```python
def funcion_cuadratica(x, a, b, c):
    return a * (x ** 2) + b * x + c

# Evaluamos f(3) para f(x) = 2x² - 4x + 1
y = funcion_cuadratica(3, 2, -4, 1)
print("Resultado f(3):", y) # 2*(9) - 12 + 1 = 7
```

---

### Aplicación en Electrónica: Calibración y Linealización de Sensores

Muchos sensores electrónicos (como termistores, celdas de carga o sensores ópticos) no entregan una respuesta perfectamente lineal ante variables físicas. Para corregir sus lecturas, se suele utilizar una **curva de calibración polinómica**:

```python
# Corrección polinómica de 2do grado para un sensor de temperatura
# T(V) = 1.2 * V² + 24.5 * V + 2.0

def calcular_temperatura_sensor(voltaje):
    a = 1.2
    b = 24.5
    c = 2.0
    return a * (voltaje ** 2) + b * voltaje + c

voltaje_sensor = 2.15 # Volts leídos del ADC
temperatura_real = calcular_temperatura_sensor(voltaje_sensor)

print("Voltaje del sensor:", voltaje_sensor, "V")
print("Temperatura calculada:", temperatura_real, "°C")
```

---

### Micro-desafío Práctico

> Escribí un programa en MicroPython que tome una lista de 5 lecturas de voltaje de un sensor y un voltaje de referencia de $3.3\text{ V}$.
>
> 1. Calculá el error absoluto para cada lectura usando `abs()`.
> 2. Si el error absoluto supera los $0.15\text{ V}$, mostrá un mensaje de alerta indicando que la medición supera la tolerancia permitida.

---

### Resumen

* `abs(x)` devuelve el valor absoluto de un número (útil para errores y diferencias).
* Las **funciones polinómicas** permiten aproximar y corregir curvas no lineales de componentes electrónicos.
* En MicroPython se expresan combinando el operador de potenciación `**` con funciones definibles mediante `def`.
