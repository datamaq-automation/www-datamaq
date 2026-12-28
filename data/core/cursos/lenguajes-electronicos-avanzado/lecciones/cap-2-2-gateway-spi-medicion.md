### Implementación del puerto `MetrologyGateway` sobre SPI

`SpiMetrologyGateway` (`src/placa/spi/spi_metrology_gateway.cpp`) implementa la interfaz abstracta `metrologia::domain::MetrologyGateway` uniendo dos mundos:
- El driver físico (`ArduinoSpiBus`).
- El adaptador puro de tramas (`metrologia::adapters::decodificar_instantanea` y `decodificar_acumulada`).

### Transacción de comando + pausa entre tramas

En SPI el esclavo no puede avisar por el bus que ya tiene lista la respuesta: solo contesta cuando el maestro genera el reloj. Por eso, el módulo de medición necesita un breve tiempo tras recibir el comando para preparar su búfer. `ejecutar_transaccion()` envía el comando, espera y luego lee la trama completa:

```cpp
bool SpiMetrologyGateway::ejecutar_transaccion(
    ComandoMedidor comando,
    std::uint8_t* rx_buffer,
    std::size_t length
) {
    if (rx_buffer == nullptr || length == 0) {
        return false;
    }
    if (!enviar_comando(comando)) {
        return false;
    }
    delayMicroseconds(Config::SPI::PAUSA_RESPUESTA_US);
    bus_.select();
    const bool ok = bus_.transfer(nullptr, rx_buffer, length);
    bus_.deselect();
    return ok;
}
```

`PAUSA_RESPUESTA_US` se define en `config.hpp` según la hoja de datos o el ensayo del módulo que uses; para el ejemplo tomamos `200` microsegundos.

> Otra opción es que el módulo avise con una línea extra (*data ready*) conectada a una entrada del ESP32. Evita la pausa fija a cambio de un cable y un pin más.

Luego `leer_instantanea` y `leer_acumulada` reservan un arreglo local del tamaño exacto de la trama (`sizeof(TramaInstantaneaRaw)`) y llaman al decodificador puro.

### Micro-desafío práctico

> Seguí la llamada completa desde `leer_instantanea_uc.execute()` hasta `bus_.transfer(...)` identificando en qué capa interviene cada archivo.

### Resumen

- `SpiMetrologyGateway` conecta el puerto del dominio con el hardware SPI real.
- Una pausa de microsegundos le da tiempo al esclavo para preparar la respuesta sin frenar de forma apreciable el bucle principal.
