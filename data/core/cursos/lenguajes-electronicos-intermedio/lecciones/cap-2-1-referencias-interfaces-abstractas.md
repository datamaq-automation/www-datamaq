### Referencias (`&`) vs punteros (`*`)

Cuando queremos que una función modifique una estructura grande (como `MedicionInstantanea`) sin copiarla ni arriesgar un puntero nulo, usamos una **referencia** (`&`):

- `MedicionInstantanea& out`: referencia mutable (el parámetro de salida se llena adentro de la función).
- `const MedicionInstantanea& medicion`: referencia constante (evita copiar la estructura y prohíbe modificarla).

### Interfaces abstractas (Puertos)

Para que la lógica de negocio no dependa de un chip SPI específico ni de una librería MQTT concreta, definimos **interfaces puras** (puertos):

```cpp
// src/metrologia/domain/ports.hpp
class MetrologyGateway {
public:
    virtual ~MetrologyGateway() = default;

    [[nodiscard]] virtual bool ping() = 0;
    [[nodiscard]] virtual bool leer_instantanea(MedicionInstantanea& out) = 0;
    [[nodiscard]] virtual bool leer_acumulada(EnergiaAcumulada& out) = 0;
};
```

```cpp
// src/telemetria/domain/ports.hpp
class TelemetryGateway {
public:
    virtual ~TelemetryGateway() = default;

    [[nodiscard]] virtual bool esta_conectado() const = 0;
    [[nodiscard]] virtual bool publicar_instantanea(
        const metrologia::domain::MedicionInstantanea& medicion
    ) = 0;
    [[nodiscard]] virtual bool publicar_acumulada(
        const metrologia::domain::EnergiaAcumulada& energia
    ) = 0;
};
```

Claves de C++:

- `= 0` indica un **método virtual puro**: la clase es abstracta y obliga a las clases hijas (`override`) a implementarlo.
- `virtual ~MetrologyGateway() = default;` asegura la destrucción polimórfica correcta.

### Micro-desafío práctico

> Explicá por qué `publicar_instantanea` recibe `const MedicionInstantanea&` mientras `leer_instantanea` recibe `MedicionInstantanea&`.

### Resumen

- Las referencias (`&` y `const &`) evitan copias costosas y punteros nulos.
- Las clases abstractas con `= 0` desacoplan el dominio del hardware real (Inversión de Dependencias).
