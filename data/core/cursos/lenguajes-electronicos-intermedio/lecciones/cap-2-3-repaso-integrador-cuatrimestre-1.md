### Mapa completo del 1.er Cuatrimestre

Durante el primer cuatrimestre recorriste el camino completo desde la lógica básica hasta una arquitectura modular en C++17 probada en PC:

1. **Fundamentos (Clases 1–3):** algoritmos, pseudocódigo, diagramas de flujo y compilación/linkeo.
2. **C++17 desde cero (Clases 4–12):** tipos (`<cstdint>`, `constexpr`), operadores (`?:`), bibliotecas estándar (`<cmath>`, `<cctype>`, `<cstring>`, `snprintf`), control de flujo (`if`, `switch`, `while`, `do..while`, `for`) y funciones puras (`es_frecuencia_valida`, `es_factor_potencia_valido`).
3. **C++ Modular y Pruebas (Clases 13–17):** `struct` compuestos, `namespace`, `[[nodiscard]]`, interfaces abstractas (`MetrologyGateway`, `TelemetryGateway`), casos de uso (`LeerInstantaneaUseCase`, `LeerAcumuladaUseCase`) y GoogleTest con dobles (`FakeMetrologyGateway`).

### Regla de dependencia entre módulos

En el proyecto del curso existe una regla estricta: **`telemetria` puede incluir a `metrologia`, nunca al revés**. Así, el núcleo de mediciones permanece reutilizable e independiente del canal de envío (MQTT, serie o consola).

### Checklist antes de la Evaluación del 1.er Cuatrimestre

- Sabés distinguir declaración (`.hpp`) de implementación (`.cpp`) y compilar con `-std=c++17`.
- Podés escribir una función pura de dominio y su `TEST(...)` en GoogleTest.
- Comprendés cómo una clase de aplicación recibe interfaces por referencia (`&`) para ser testeable con dobles en PC.

### Resumen

- Cerrás el 1.er cuatrimestre con dominio sólido de C++17 puro, modularidad y pruebas automatizadas en PC.
- En el 2.do cuatrimestre bajarás hacia los bytes reales (tramas binarias, JSON sin heap) y el hardware del ESP32.
