### Por qué automatizar las reglas

Una arquitectura limpia se degrada con el tiempo si nadie la controla. Estas son las reglas de nuestro proyecto:

1. **Dependencias entre capas:** `domain` no depende de `application` ni de `placa`; `telemetria` puede incluir a `metrologia`, nunca al revés.
2. **Includes absolutos:** desde la raíz `src/` (por ejemplo `#include "metrologia/domain/mediciones.hpp"`).
3. **Sin `heap` en capas puras:** nada de `new`, `malloc`, `String` ni `std::vector` en `domain`, `application` y `adapters`.
4. **Sin `delay()`:** obliga a usar temporización no bloqueante.
5. **Reinicios y pines solo en la raíz:** solo `main.cpp` puede llamar a `ESP.restart()`, y los pines viven en `config.hpp`.
6. **Sin secretos en el código:** las credenciales quedan fuera de git (`secretos.hpp` ignorado).

### Un control simple con `grep`

No hace falta una herramienta compleja para empezar. Este `verificar.sh` busca patrones prohibidos y termina con error si encuentra alguno:

```bash
#!/usr/bin/env bash
fallas=0

prohibir() {  # prohibir "mensaje" "patrón" rutas...
    local mensaje="$1" patron="$2"
    shift 2
    if grep -rnE "$patron" "$@"; then
        echo "FALLA: $mensaje"
        fallas=1
    fi
}

prohibir "metrologia no puede incluir telemetria" '#include "telemetria/' src/metrologia
prohibir "heap en capas puras" '\b(new|malloc|String|std::vector)\b' src/metrologia src/telemetria src/conexion
prohibir "delay() bloqueante" '\bdelay\(' src

exit "$fallas"
```

> Un control con `grep` es aproximado: también marca una palabra prohibida dentro de un comentario. Sirve como primera barrera; para un análisis real del código existen herramientas como `clang-tidy` o `cppcheck`.

### Micro-desafío práctico

> Agregá a `verificar.sh` la regla 5: que `ESP.restart()` aparezca solamente en `src/main.cpp`. Probala escribiendo la llamada a propósito en otro archivo.

### Resumen

- Convertir las reglas de arquitectura en un script permite comprobarlas antes de cada commit.
- `verificar.sh` y `pio test -e native` son los dos controles mínimos del proyecto del curso.
