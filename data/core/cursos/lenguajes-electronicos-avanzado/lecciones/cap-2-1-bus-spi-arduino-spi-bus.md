### Fundamentos del bus SPI en sistemas embebidos

SPI (*Serial Peripheral Interface*) es un bus síncrono *full-duplex* maestro-esclavo de alta velocidad que usa 4 señales:
- **SCLK** (reloj generado por el maestro ESP32)
- **MOSI** (*Master Out Slave In*)
- **MISO** (*Master In Slave Out*)
- **CS** (*Chip Select*, activo en bajo para seleccionar al esclavo)

En nuestro ejemplo (`src/config.hpp`) usamos los pines predeterminados del bus VSPI en las placas ESP32 comunes: `PIN_SCLK = 18`, `PIN_MISO = 19`, `PIN_MOSI = 23`, `PIN_CS = 5`, con un reloj de `1000000` Hz (1 MHz) y `SPI_MODE = 0`.

### Encapsulamiento en `ArduinoSpiBus`

En `src/placa/spi/spi_bus.hpp`, la clase `ArduinoSpiBus` aísla los detalles de `SPI.h` (`SPIClass`, `SPISettings`, `beginTransaction` / `endTransaction`):

```cpp
class ArduinoSpiBus {
public:
    ArduinoSpiBus(
        std::int8_t sclk_pin, std::int8_t miso_pin,
        std::int8_t mosi_pin, std::int8_t cs_pin,
        std::uint32_t clock_hz, std::uint8_t mode
    );

    [[nodiscard]] bool begin();
    void end();
    void select();
    void deselect();
    [[nodiscard]] bool transfer(
        const std::uint8_t* tx_data, std::uint8_t* rx_data, std::size_t length
    );
};
```

### Micro-desafío práctico

> Explicá por qué los pines `18, 19, 23, 5` están definidos como `constexpr` en `src/config.hpp` y no escritos directamente (*hardcodeados*) dentro de `spi_bus.cpp`.

### Resumen

- SPI comunica al ESP32 maestro con el módulo de medición, que actúa como esclavo.
- `ArduinoSpiBus` encapsula `SPI.h` para que el resto del código no dependa directamente de la librería de Arduino.
