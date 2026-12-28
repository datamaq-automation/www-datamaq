### Buffers y puntero + longitud en C++17

Para recibir tramas crudas sin copiar vectores dinámicos, los adaptadores reciben un puntero de solo lectura y su longitud (`const std::uint8_t* buffer, std::size_t length`).

### Validación de longitud, inicio y verificación

Antes de interpretar cualquier byte como medición eléctrica, `trama_medidor.cpp` comprueba:
1. Que `buffer != nullptr` y que `length` coincida exactamente con `sizeof(TramaInstantaneaRaw)` o `sizeof(TramaAcumuladaRaw)`.
2. Que `buffer[0] == kInicioTrama` y que `buffer[1]` sea el tipo de trama esperado.
3. Que el último byte coincida con la verificación (*checksum*) calculada, que en nuestro protocolo es el XOR de todos los bytes anteriores:

```cpp
std::uint8_t calcular_verificacion(const std::uint8_t* buffer, std::size_t length) {
    std::uint8_t acumulado = 0;
    for (std::size_t i = 0; i < length; ++i) {
        acumulado = static_cast<std::uint8_t>(acumulado ^ buffer[i]);
    }
    return acumulado;
}

bool trama_valida(
    const std::uint8_t* buffer, std::size_t length,
    std::size_t esperado, ComandoMedidor tipo
) {
    if (buffer == nullptr || length != esperado || length < 3) {
        return false;
    }
    if (buffer[0] != kInicioTrama || buffer[1] != static_cast<std::uint8_t>(tipo)) {
        return false;
    }
    return calcular_verificacion(buffer, length - 1) == buffer[length - 1];
}
```

> El XOR es fácil de entender y detecta cualquier error de un solo bit, pero no todos los errores múltiples. Los protocolos industriales suelen usar un **CRC**, como el CRC-16 de Modbus RTU.

### Deserialización segura con `std::memcpy`

En C++, castear directamente un `uint8_t*` a un `struct*` viola reglas de alineación y *strict aliasing*. La forma estándar y segura es copiar los bytes hacia una variable local con `std::memcpy`:

```cpp
bool decodificar_acumulada(
    const std::uint8_t* buffer, std::size_t length,
    metrologia::domain::EnergiaAcumulada& out
) {
    if (!trama_valida(buffer, length, sizeof(TramaAcumuladaRaw), ComandoMedidor::LeerAcumulada)) {
        return false;
    }
    TramaAcumuladaRaw raw{};
    std::memcpy(&raw, buffer, sizeof(raw));
    out.sequence_number = raw.secuencia;
    out.active_energy_kwh = raw.energia_activa_wh / 1000.0;
    out.reactive_energy_kvarh = raw.energia_reactiva_varh / 1000.0;
    return true;
}
```

`decodificar_instantanea` sigue el mismo camino: valida, copia, aplica las escalas y calcula las potencias de cada fase para completar `metrologia::domain::MedicionInstantanea`. Como la trama trae un único factor de potencia, el ejemplo lo aplica a las tres fases.

### Micro-desafío práctico

> Construí en PC un arreglo de bytes válido para `TramaAcumuladaRaw`, calculá su verificación, alterá un byte y comprobá que `decodificar_acumulada` devuelve `false`. Después escribí `decodificar_instantanea`.

### Resumen

- Nunca interpretes una trama sin validar puntero, longitud, inicio, tipo y verificación.
- `std::memcpy(&raw, buffer, sizeof(raw))` deserializa estructuras binarias de forma segura en C++17.
