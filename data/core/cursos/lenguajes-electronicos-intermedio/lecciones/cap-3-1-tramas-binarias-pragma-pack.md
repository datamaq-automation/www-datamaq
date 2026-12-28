### El problema de la alineación en memoria

Por rendimiento, el compilador suele insertar bytes de relleno (*padding*) entre campos de un `struct`. Pero cuando el **ESP32** recibe bytes crudos por SPI desde otro microcontrolador, la disposición en memoria debe coincidir **exactamente**, byte a byte, con la trama física.

### Un protocolo didáctico propio

Para el medidor de ejemplo definimos un protocolo sencillo, pensado para aprender. En `src/metrologia/adapters/trama_medidor.hpp` usamos un `enum class` tipado con `std::uint8_t` y empaquetado de 1 byte:

```cpp
#pragma once

#include <cstddef>
#include <cstdint>

namespace metrologia::adapters {

enum class ComandoMedidor : std::uint8_t {
    Saludo = 'S',
    LeerInstantanea = 'I',
    LeerAcumulada = 'E'
};

constexpr std::uint8_t kInicioTrama = 0x7E;

#pragma pack(push, 1)

struct TramaInstantaneaRaw {
    std::uint8_t inicio;                    // Siempre kInicioTrama
    std::uint8_t tipo;                      // Comando al que responde
    std::uint16_t secuencia;
    std::uint16_t frecuencia_centesimas;    // 5002 = 50,02 Hz
    std::uint16_t tension_decimas[3];       // 2204 = 220,4 V
    std::uint16_t corriente_centesimas[3];  // 512 = 5,12 A
    std::int16_t factor_potencia_milesimas; // 980 = 0,980
    std::uint8_t verificacion;              // XOR de los bytes anteriores
};

struct TramaAcumuladaRaw {
    std::uint8_t inicio;
    std::uint8_t tipo;
    std::uint16_t secuencia;
    std::uint32_t energia_activa_wh;
    std::uint32_t energia_reactiva_varh;
    std::uint8_t verificacion;
};

#pragma pack(pop)

}  // namespace metrologia::adapters
```

El `#pragma pack(pop)` final restaura la alineación normal para no afectar al resto del programa.

### Enteros escalados en lugar de `float`

La trama no transporta `float`, sino enteros con una escala acordada: `2204` décimas de volt equivalen a `220,4 V`. Ocupa menos bytes, y la resolución de cada magnitud queda explícita en el nombre del campo.

> El orden de los bytes de cada entero (*endianness*) también forma parte del contrato. Acá usamos *little-endian*, que es el que emplean tanto la PC como el ESP32.

### Micro-desafío práctico

> Verificá con `sizeof(TramaInstantaneaRaw)` en un programa de PC cuántos bytes ocupa la trama empaquetada y comparalo con lo que ocupa sin `#pragma pack(push, 1)`. ¿Dónde agregó relleno el compilador?

### Resumen

- `#pragma pack(push, 1)` elimina el *padding* en estructuras de protocolo binario.
- `enum class ComandoMedidor : std::uint8_t` garantiza un tamaño exacto de 1 byte y tipado fuerte.
- `kInicioTrama` marca el comienzo de la trama, y los enteros escalados definen la resolución de cada magnitud.
