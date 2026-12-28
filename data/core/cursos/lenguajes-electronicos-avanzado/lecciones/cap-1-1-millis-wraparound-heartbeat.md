### Por qué prohibir `delay()` en firmware conectado

Llamar a `delay(2000)` congela el núcleo donde corre el bucle principal: durante esos 2 segundos el equipo no atiende el watchdog, no procesa eventos y no responde a fallas. En su lugar, usamos **temporización no bloqueante** con `millis()` (milisegundos transcurridos desde el arranque en un entero `std::uint32_t`).

```cpp
if (now - last_instantaneous_read_ms >= Config::MQTT::REPORT_INTERVAL_INST_MS) {
    last_instantaneous_read_ms = now;
    const auto res = leer_instantanea_uc.execute();
    // ...
}
```

### Aritmética sin signo y vuelta a cero (*wrap-around*)

`millis()` es un `uint32_t`: aproximadamente cada **49,7 días** vuelve a `0` (*overflow*). Si comparás `now >= last + intervalo`, la suma puede desbordar y fallar. En cambio, la resta sin signo `now - last >= intervalo` funciona siempre correctamente, incluso cuando `now` dio la vuelta a cero.

### Detección segura de cuelgues (`heartbeat_vencido`)

En `src/conexion/application/gestionar_conexion.cpp`, `heartbeat_vencido()` resuelve además un caso sutil de concurrencia: si la otra tarea actualiza `last_heartbeat_ms` justo después de que `loop()` leyó `now_ms`, la resta sin signo da un número cercano a `UINT32_MAX`:

```cpp
bool heartbeat_vencido(
    std::uint32_t now_ms,
    std::uint32_t last_heartbeat_ms,
    std::uint32_t timeout_ms
) {
    const std::uint32_t delta = now_ms - last_heartbeat_ms;
    if (delta > 0x7FFFFFFFU) {
        return false;
    }
    return delta > timeout_ms;
}
```

### Micro-desafío práctico

> Calculá en PC el resultado de `heartbeat_vencido(100U, 0xFFFFFF00U, 120000U)` (vuelta a cero) y `heartbeat_vencido(1000U, 1005U, 120000U)` (lectura concurrente).

### Resumen

- `now - last >= intervalo` en `std::uint32_t` tolera el *wrap-around* de `millis()` cada 49,7 días.
- `delta > 0x7FFFFFFFU` descarta falsos positivos cuando otra tarea actualiza el *heartbeat* en paralelo.
