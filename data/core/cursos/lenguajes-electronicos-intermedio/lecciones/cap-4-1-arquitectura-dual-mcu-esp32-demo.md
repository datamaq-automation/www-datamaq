### Arquitectura Dual-MCU en un medidor conectado

Un medidor trifásico conectado a Internet enfrenta dos demandas opuestas:
1. **Medición:** muestreo determinista en tiempo real duro para calcular RMS y potencia sin *jitter*.
2. **Comunicaciones:** pila WiFi, FreeRTOS, TLS y cliente MQTT en tiempo real blando.

Una solución habitual es repartirlas en dos microcontroladores: un **módulo de medición** dedicado y un **ESP32** que se ocupa de la red. Así, las interrupciones de la radio WiFi o el cifrado TLS no distorsionan la medición eléctrica. En nuestro diseño de ejemplo, el ESP32 es el maestro y consulta periódicamente al módulo de medición por el bus SPI.

### Entornos de compilación en `platformio.ini`

Completamos el proyecto del curso con tres entornos:

| Entorno | Para qué sirve |
| :--- | :--- |
| `native` | Compila y corre las pruebas unitarias en PC (excluye `src/placa/` y `main.cpp`) |
| `esp32_demo` | Compila para ESP32 con `-DUSE_MOCK_METROLOGY=1` (mediciones simuladas) |
| `esp32_spi` | Compila para ESP32 y lee un módulo de medición real por SPI |

```ini
[env:esp32_demo]
platform = espressif32
board = esp32dev
framework = arduino
build_unflags = -std=gnu++11
build_flags = -std=gnu++17 -Isrc -DUSE_MOCK_METROLOGY=1
lib_deps = knolleary/PubSubClient

[env:esp32_spi]
extends = env:esp32_demo
build_flags = -std=gnu++17 -Isrc
```

> El entorno `esp32_demo` permite probar WiFi, TLS y MQTT con una placa ESP32 común en el aula, sin conectar nada a la red eléctrica.

### Micro-desafío práctico

> Agregá los dos entornos a tu `platformio.ini`, compará sus banderas de compilación (`build_flags`) y explicá qué archivo de `src/placa/` usa cada uno.

### Resumen

- La arquitectura Dual-MCU aísla el muestreo eléctrico determinista de la red.
- `esp32_demo` reutiliza toda la aplicación y sustituye únicamente el gateway de metrología por `MockMetrologyGateway`.
