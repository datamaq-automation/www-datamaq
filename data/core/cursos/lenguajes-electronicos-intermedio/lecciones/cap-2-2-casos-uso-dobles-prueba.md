### Casos de uso con Inyección de Dependencias

Un caso de uso orquesta puertos sin saber qué hay detrás (un módulo de medición real por SPI o un simulador en PC). Veamos `LeerInstantaneaUseCase` en `src/telemetria/application/leer_instantanea.cpp`:

```cpp
ResultadoLecturaInstantanea LeerInstantaneaUseCase::execute() {
    ResultadoLecturaInstantanea resultado{false, false, {}};
    if (!metrology_.leer_instantanea(resultado.medicion)) {
        return resultado;
    }
    if (!metrologia::domain::es_frecuencia_valida(resultado.medicion.grid_frequency_hz) ||
        !metrologia::domain::es_factor_potencia_valido(resultado.medicion.system_power_factor)) {
        return resultado;
    }
    resultado.lectura_ok = true;
    resultado.publicado = telemetry_.publicar_instantanea(resultado.medicion);
    return resultado;
}
```

Notá el orden:
1. Lee la medición desde `MetrologyGateway`.
2. Valida frecuencia y factor de potencia usando las reglas puras de `metrologia::domain`.
3. Solo si son válidas, marca `lectura_ok = true` y publica en `TelemetryGateway`.

### Dobles de prueba (`FakeMetrologyGateway`)

En `test/test_telemetria/dobles_telemetria.hpp`, implementamos `MetrologyGateway` en memoria para simular lecturas trifásicas en PC:

```cpp
class FakeMetrologyGateway : public metrologia::domain::MetrologyGateway {
public:
    bool ping() override { return true; }

    bool leer_instantanea(metrologia::domain::MedicionInstantanea& out) override {
        out.sequence_number = inst_seq_++;
        out.grid_frequency_hz = 50.02F;
        out.phase_r = {220.4F, 5.12F, 1105.9F, 224.6F, 1128.4F, 0.98F};
        // ... fases S, T y totales
        out.system_power_factor = 0.98F;
        return true;
    }
    // ...
};
```

### Micro-desafío práctico

> Modificá una copia del doble en `test/test_telemetria/` para devolver `grid_frequency_hz = 0.0F` y verificá en un test que `LeerInstantaneaUseCase::execute()` devuelve `lectura_ok == false` y no llama a `publicar_instantanea`.

### Resumen

- Inyectar interfaces por constructor (`MetrologyGateway&`, `TelemetryGateway&`) permite probar casos de uso completos sin hardware.
- `LeerInstantaneaUseCase` y `LeerAcumuladaUseCase` filtran y coordinan el flujo entre `metrologia` y `telemetria`.
