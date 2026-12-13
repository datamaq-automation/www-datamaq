### Funciones Racionales

Una **función racional** es el cociente de dos funciones polinómicas:

$$f(x) = \frac{P(x)}{Q(x)}$$

Donde $P(x)$ y $Q(x)$ son polinomios. Una propiedad fundamental de las funciones racionales es su **dominio**: la función está definida para todos los números reales excepto aquellos que hacen que el denominador sea cero ($Q(x) = 0$).

#### El riesgo de división por cero en MicroPython

Si un programa en MicroPython intenta dividir por cero (por ejemplo, si la resistencia de un sensor cae a cero o se recibe un parámetro inválido), el intérprete detiene la ejecución inmediatamente lanzando una excepción de tipo `ZeroDivisionError`. En un sistema incrustado (microcontrolador), esto puede hacer que el equipo deje de responder.

```python
# Intento directo de división por cero
denominador = 0
resultado = 10 / denominador # Excepción: ZeroDivisionError
```

---

### Programación Defensiva en MicroPython

Para evitar que un programa falle ante indeterminaciones matemáticas, aplicamos **programación defensiva**. Existen dos técnicas principales:

#### 1. Validación previa mediante estructuras condicionales (`if / else`)

Comprobamos si el denominador es cero antes de ejecutar la división:

```python
def calcular_ganancia(r_feedback, r_entrada):
    if r_entrada <= 0:
        print("Error: La resistencia de entrada debe ser mayor a cero.")
        return None
    
    # Ganancia de un amplificador operacional no inversor: Av = 1 + (Rf / Rin)
    ganancia = 1 + (r_feedback / r_entrada)
    return ganancia

g1 = calcular_ganancia(10000, 1000) # 11.0
g2 = calcular_ganancia(10000, 0)    # Imprime error y retorna None sin fallar
```

#### 2. Captura de excepciones (`try / except`)

Le pedimos a MicroPython que intente ejecutar la operación y, en caso de ocurrir una división por cero, capture el error limpiamente:

```python
def division_segura(numerador, denominador):
    try:
        return numerador / denominador
    except ZeroDivisionError:
        print("Advertencia: Se detectó una división por cero. Retornando valor seguro (0).")
        return 0.0

print(division_segura(12, 3)) # 4.0
print(division_segura(12, 0)) # Captura el error y retorna 0.0
```

---

### Aplicación Electrónica: Circuito Divisor de Tensión

El divisor de tensión es una función racional clásica en electrónica:

$$V_{out} = V_{in} \cdot \frac{R_2}{R_1 + R_2}$$

```python
def calcular_divisor_tension(v_in, r1, r2):
    denominador = r1 + r2
    if denominador == 0:
        print("Error: La suma de R1 + R2 no puede ser cero.")
        return 0.0
    
    return v_in * (r2 / denominador)

v_salida = calcular_divisor_tension(12.0, 4700, 10000)
print("Voltaje de salida:", v_salida, "V")
```

---

### Micro-desafío Práctico

> Escribí una función `calcular_corriente(voltaje, resistencia)` que aplique la Ley de Ohm ($I = \frac{V}{R}$).
>
> 1. Utilizá `try / except` para capturar el caso en que la resistencia sea `0`.
> 2. Si `resistencia == 0`, retorná `float('inf')` (infinito) y mostrá una advertencia de *"Cortocircuito detectado"*.

---

### Resumen

* Una **función racional** involucra cocientes donde el denominador jamás debe ser cero ($Q(x) \neq 0$).
* El error `ZeroDivisionError` en MicroPython interrumpe el programa si no se controla.
* La **programación defensiva** utiliza condicionales (`if`) o bloques `try / except` para proteger el software y mantener operativas las placas y sensores.
