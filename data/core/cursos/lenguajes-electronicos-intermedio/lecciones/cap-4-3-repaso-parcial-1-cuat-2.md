### Objetivo de la clase de repaso (2 horas)

Antes del **Parcial 1 del 2.do Cuatrimestre**, repasamos el pasaje desde los adaptadores sin memoria dinámica en PC hasta la arquitectura Dual-MCU del medidor de ejemplo.

### Ejes de repaso

1. **Protocolo binario (`trama_medidor`):** `#pragma pack(push, 1)`, `enum class ComandoMedidor : std::uint8_t`, `kInicioTrama`, enteros escalados, verificación por XOR y deserialización segura con `std::memcpy`.
2. **Presentación JSON sin heap (`presentador_json`):** uso de `char[]` fijos y `std::snprintf` con control de truncamiento (`validar_snprintf`).
3. **Pruebas y transición a ESP32:** tests en PC con sanitizers (`pio test -e native`), separación entre medición y comunicaciones, entorno `esp32_demo` (`-DUSE_MOCK_METROLOGY=1`) y reglas de arquitectura con `verificar.sh`.

### Práctica guiada para resolver antes del parcial

> Trazá el camino de una medición desde que llega como arreglo de bytes `uint8_t[]` a `decodificar_instantanea` hasta que sale formateada como JSON de `formatear_instantanea`, verificando en qué puntos se rechazan datos inválidos.

### Resumen

- Adaptadores bien probados en PC reducen el riesgo de que una trama corrupta o un búfer corto rompan el firmware.
- Con este repaso quedás listo para rendir el **Parcial 1 del 2.do Cuatrimestre**.
