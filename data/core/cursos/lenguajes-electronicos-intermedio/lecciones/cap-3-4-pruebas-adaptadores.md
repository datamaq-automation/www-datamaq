### Qué se prueba en los adaptadores

A diferencia del dominio (reglas matemáticas), los **adaptadores** traducen contratos externos:
- En `test/test_metrologia/trama_medidor_test.cpp`: tamaños exactos de `TramaInstantaneaRaw` y `TramaAcumuladaRaw`, rechazo por longitud incorrecta, por inicio o tipo inválidos y por verificación alterada, y decodificación correcta de una trama válida.
- En `test/test_telemetria/presentador_json_test.cpp`: formato exacto del JSON, generación de tópicos y rechazo seguro ante un búfer insuficiente o un puntero nulo.

```cpp
TEST(TramaMedidor, RechazaVerificacionAlterada) {
    TramaAcumuladaRaw raw{kInicioTrama, 'E', 7, 1450235U, 320100U, 0};
    std::uint8_t bytes[sizeof(raw)];
    std::memcpy(bytes, &raw, sizeof(raw));
    bytes[sizeof(raw) - 1] = calcular_verificacion(bytes, sizeof(raw) - 1);

    metrologia::domain::EnergiaAcumulada energia{};
    EXPECT_TRUE(decodificar_acumulada(bytes, sizeof(bytes), energia));
    EXPECT_DOUBLE_EQ(energia.active_energy_kwh, 1450.235);

    bytes[4] ^= 0x01;  // Un solo bit cambiado en el camino
    EXPECT_FALSE(decodificar_acumulada(bytes, sizeof(bytes), energia));
}
```

### Fijar el contrato antes de tocar hardware

Cuando un protocolo binario o JSON está cubierto por pruebas en PC:
- Podés reorganizar por dentro `trama_medidor.cpp` o `presentador_json.cpp` sabiendo al instante si rompiste un campo o un tamaño.
- Los sanitizers (`-fsanitize=address,undefined`) ayudan a detectar si un `std::memcpy` o un `std::snprintf` escribe fuera de límites.

### Micro-desafío práctico

> Agregá a tu proyecto la prueba de arriba y otras dos: una trama con un byte de menos y otra con el tipo equivocado. Ejecutá `pio test -e native` y confirmá que las tres pasan.

### Resumen

- Probar adaptadores en PC fija el contrato binario (trama) y textual (JSON y tópicos MQTT) sin necesitar el módulo de medición ni el broker.
- Un cambio accidental en un `struct` empaquetado o en una clave JSON falla inmediatamente en `native`.
