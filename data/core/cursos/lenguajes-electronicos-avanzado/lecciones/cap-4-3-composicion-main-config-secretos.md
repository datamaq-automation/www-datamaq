### Composición en `src/main.cpp` (Composition Root)

`src/main.cpp` es el único archivo que conoce las implementaciones concretas y las conecta entre sí:

```cpp
#if defined(USE_MOCK_METROLOGY) && USE_MOCK_METROLOGY == 1
static placa::demo::MockMetrologyGateway metrology_gateway;
#else
static placa::spi::ArduinoSpiBus spi_bus(
    Config::SPI::PIN_SCLK, Config::SPI::PIN_MISO,
    Config::SPI::PIN_MOSI, Config::SPI::PIN_CS,
    Config::SPI::CLOCK_HZ, Config::SPI::SPI_MODE
);
static placa::spi::SpiMetrologyGateway metrology_gateway(spi_bus);
#endif
```

Luego instancia `telemetry_gateway` con `kMqttConfig` y construye los casos de uso `leer_instantanea_uc` y `leer_acumulada_uc` pasándoles ambos puertos por referencia.

### Configuración (`config.hpp`) vs Secretos (`secretos.hpp`)

- `src/config.hpp`: parámetros públicos del proyecto (pines SPI, timeouts, host/puerto MQTT, tópicos, intervalos, CA pública ISRG Root X1). Sí se versiona en git.
- `src/secretos.example.hpp`: plantilla con campos vacíos (`WIFI_SSID`, `WIFI_PASS`, `MQTT_USER`, `MQTT_PASS`) para que cada desarrollador cree su copia local `src/secretos.hpp` (ignorada en `.gitignore` y nunca subida al repositorio).

### Micro-desafío práctico

> Comprobá cómo `src/main.cpp` cambia entre metrología real y simulada en tiempo de compilación sin tocar una sola línea de `telemetria/` ni `metrologia/domain/`.

### Resumen

- `main.cpp` ensambla drivers concretos de `placa/` e inyecta sus interfaces en `application/`.
- Separar `config.hpp` de `secretos.hpp` ayuda a no filtrar credenciales en repositorios públicos.
