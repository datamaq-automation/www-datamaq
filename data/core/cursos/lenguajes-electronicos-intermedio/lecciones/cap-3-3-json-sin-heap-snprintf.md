### Por qué evitar `heap` en capas puras y telemetría

En un microcontrolador que corre semanas o meses sin reiniciarse, reservar y liberar memoria dinámica (`new`, `String`, documentos JSON dinámicos) puede fragmentar la RAM. Por eso, en nuestro proyecto todas las capas puras (`domain`, `application`, `adapters`) trabajan **sin `heap`**, usando arreglos de tamaño fijo en la pila (`char[]`).

### Formateo seguro con `std::snprintf`

En `src/telemetria/adapters/presentador_json.cpp`, las mediciones se convierten a JSON mediante `std::snprintf`, verificando siempre que no haya truncamiento ni error:

```cpp
std::size_t validar_snprintf(int escritos, std::size_t buffer_size) {
    if (escritos < 0 || static_cast<std::size_t>(escritos) >= buffer_size) {
        return 0;
    }
    return static_cast<std::size_t>(escritos);
}

std::size_t formatear_acumulada(
    const metrologia::domain::EnergiaAcumulada& energia,
    char* out_buffer, std::size_t buffer_size
) {
    if (out_buffer == nullptr || buffer_size == 0) {
        return 0;
    }
    const int escritos = std::snprintf(
        out_buffer, buffer_size,
        "{\"secuencia\":%lu,\"activa_kwh\":%.3f,\"reactiva_kvarh\":%.3f}",
        static_cast<unsigned long>(energia.sequence_number),
        energia.active_energy_kwh, energia.reactive_energy_kvarh
    );
    return validar_snprintf(escritos, buffer_size);
}
```

`formatear_instantanea(...)` y `formatear_estado(...)` siguen el mismo criterio. Si `out_buffer == nullptr` o el tamaño no alcanza, devuelven `0` y quien llama descarta el mensaje.

### Formateo de tópicos MQTT

Con la misma técnica, `formatear_topico(device_id, canal, out_buffer, buffer_size)` genera tópicos como `aula/medidores/equipo-01/instantanea` sin concatenar cadenas dinámicas.

### Micro-desafío práctico

> Escribí `formatear_topico` y probá `formatear_acumulada` con un `buffer_size` intencionalmente pequeño (por ejemplo `16` bytes): verificá que devuelve `0` sin desbordar memoria.

### Resumen

- Trabajar sin `heap` evita fugas y fragmentación de RAM en sistemas embebidos 24/7.
- `std::snprintf` combinado con `validar_snprintf` garantiza formateo JSON acotado y seguro.
