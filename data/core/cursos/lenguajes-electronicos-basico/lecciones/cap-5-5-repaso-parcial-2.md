### Objetivo de la clase de repaso (2 horas)

Antes del **Parcial 2**, repasamos e integramos todo C++17 básico compilado en PC, desde `#include` y tipos `<cstdint>` hasta funciones puras aplicadas al dominio eléctrico.

### Ejes de repaso

1. **Estructura y preprocesador:** `int main()`, `std::cout`/`std::cin`, `#include <...>` vs `"..."`, `#pragma once`, compilación y linkeo con `g++ -std=c++17 -Wall -Wextra`.
2. **Tipos, constantes y operadores:** `float` con sufijo `F`, `double`, `std::uint8_t`/`uint16_t`/`uint32_t`, `constexpr`, operadores lógicos (`&&`, `||`, `!`) y operador ternario `?:`.
3. **Bibliotecas y control de flujo:** `<cmath>` (`std::sqrt`), `<cctype>`, `<cstring>` y `std::snprintf`; `if`/`else if`/`switch`; `while`, `do..while` y `for`.
4. **Dominio eléctrico:** funciones puras `es_frecuencia_valida(float)` y `es_factor_potencia_valido(float)` en `metrologia::domain`.

### Práctica guiada para resolver antes del parcial

> Escribí un programa completo en C++17 que pida `N` muestras de frecuencia y factor de potencia usando un bucle `for`, valide cada una con funciones puras e imprima un resumen formateado con `std::snprintf` indicando cuántas muestras pasaron ambas validaciones.

### Resumen

- Practicar compilación multi-archivo y pruebas en consola consolida la sintaxis de C++17.
- Con este repaso quedás listo para rendir el **Parcial 2**.
