### Por qué probar el firmware en la PC antes de grabar la placa

Compilar y flashear un microcontrolador en cada cambio es lento y no permite automatizar decenas de escenarios de falla (frecuencias inválidas, tramas corruptas, cortes de WiFi). En nuestro proyecto, las capas puras (`domain`, `application`, `adapters`) se prueban nativamente en la PC con **GoogleTest** y PlatformIO (`env:native`).

### Anatomía de una prueba en GoogleTest

Archivo `test/test_metrologia/mediciones_domain_test.cpp`:

```cpp
#include "metrologia/domain/mediciones.hpp"

#include <gtest/gtest.h>

using metrologia::domain::es_factor_potencia_valido;
using metrologia::domain::es_frecuencia_valida;

TEST(DominioMetrologia, FrecuenciaRedValidaEntre45Y65Hz) {
    EXPECT_TRUE(es_frecuencia_valida(50.0F));
    EXPECT_TRUE(es_frecuencia_valida(60.0F));
    EXPECT_FALSE(es_frecuencia_valida(0.0F));
    EXPECT_FALSE(es_frecuencia_valida(85.0F));
}

TEST(DominioMetrologia, FactorPotenciaValidoEntreMenosUnoYUno) {
    EXPECT_TRUE(es_factor_potencia_valido(0.98F));
    EXPECT_TRUE(es_factor_potencia_valido(-1.0F));
    EXPECT_TRUE(es_factor_potencia_valido(1.0F));
    EXPECT_FALSE(es_factor_potencia_valido(1.05F));
    EXPECT_FALSE(es_factor_potencia_valido(-1.1F));
}
```

### Ejecución en PC y sanitizers

Creá la carpeta `medidor/` con `src/`, `test/` y este `platformio.ini`. El entorno `native` compila para la PC con C++17 y sanitizers:

```ini
[env:native]
platform = native
test_framework = googletest
test_build_src = yes
build_src_filter = +<*> -<main.cpp> -<placa/>
build_flags = -std=c++17 -Isrc -fsanitize=address,undefined
```

Las pruebas se ejecutan desde la terminal con:

```bash
pio test -e native
```

Si accedés fuera de un arreglo o hay un comportamiento indefinido, el sanitizer detiene la prueba e indica la línea exacta.

### Micro-desafío práctico

> Agregá un `TEST` en `mediciones_domain_test.cpp` que verifique los valores límite exactos `45.0F` y `65.0F` (deben dar `true`) y `44.9F` y `65.1F` (deben dar `false`), y ejecutá `pio test -e native`.

### Resumen

- GoogleTest organiza casos con `TEST(Suite, Caso)` y aserciones (`EXPECT_TRUE`, `EXPECT_FALSE`, `EXPECT_EQ`).
- El entorno `native` ejecuta las pruebas en segundos sin hardware físico.
- AddressSanitizer y UBSan detectan errores de memoria en la PC antes de llegar al ESP32.
