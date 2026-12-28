### Agrupación de datos con `struct`

Cuando medimos una red trifásica manejar decenas de variables sueltas (`v_r`, `i_r`, `p_r`, `v_s`, ...) se vuelve inmanejable. En C++, un `struct` agrupa variables relacionadas bajo un mismo tipo:

```cpp
namespace metrologia::domain {

struct MetricasFase {
    float voltage_rms;     // Tensión eficaz [V]
    float current_rms;     // Corriente eficaz [A]
    float active_power;    // Potencia activa [W]
    float reactive_power;  // Potencia reactiva [VAr]
    float apparent_power;  // Potencia aparente [VA]
    float power_factor;    // Factor de potencia [-1.0 .. 1.0]
};

}  // namespace metrologia::domain
```

### Composición de estructuras

Un `struct` puede contener otros `struct` adentro. Así se modela una medición trifásica completa en `src/metrologia/domain/mediciones.hpp`:

```cpp
struct MedicionInstantanea {
    std::uint32_t sequence_number;
    float grid_frequency_hz;
    MetricasFase phase_r;
    MetricasFase phase_s;
    MetricasFase phase_t;
    float total_active_power;
    float total_reactive_power;
    float total_apparent_power;
    float system_power_factor;
};
```

Y para los contadores de energía acumulada (en `double` para conservar precisión en kWh):

```cpp
struct EnergiaAcumulada {
    std::uint32_t sequence_number;
    double active_energy_kwh;
    double reactive_energy_kvarh;
};
```

> Acceso por punto: si `MedicionInstantanea m{};`, accedés a la tensión de la fase R con `m.phase_r.voltage_rms`.

### Micro-desafío práctico

> Creá en PC una instancia de `MedicionInstantanea` con valores simulados para `phase_r`, `phase_s` y `phase_t`, calculá `total_active_power` sumando las tres fases y mostrá el resultado con `std::cout`.

### Resumen

- `struct` agrupa datos heterogéneos en un tipo propio.
- La composición (`MedicionInstantanea` con tres `MetricasFase`) refleja el dominio eléctrico sin acoplarse a bytes ni hardware.
- Se usa `double` en `EnergiaAcumulada` para evitar pérdida de precisión en energía acumulada a largo plazo.
