### Puesta en marcha con `esp32_demo` y flujo completo de verificación

Antes de cargar el programa en la placa con `esp32_demo` (ESP32 conectado por WiFi, con mediciones simuladas), todo cambio en el firmware sigue este ciclo:

1. **Reglas de arquitectura:**
   ```bash
   ./verificar.sh
   ```
2. **Pruebas unitarias en PC:**
   ```bash
   pio test -e native
   ```
3. **Compilación y carga en el ESP32:**
   ```bash
   pio run -e esp32_demo
   pio run -e esp32_demo -t upload
   pio device monitor -b 115200
   ```

### Qué tenés que ver funcionando

Con un broker de prueba y tus datos en `secretos.hpp`, la consola serie muestra el paso por cada estado de `GestionarConexion` hasta `MqttConnected`, y un cliente MQTT suscripto a `aula/medidores/#` recibe los mensajes. Apagá el router unos segundos y comprobá que el equipo se reconecta solo.

### Recorrido completo logrado en 72 horas

Partiste desde cero con diagramas de flujo y tus primeras líneas de C++17 en consola, pasaste por `struct`, interfaces puras y GoogleTest en PC, bajaste a tramas binarias y JSON sin memoria dinámica, y cerraste con un firmware ESP32 que usa FreeRTOS, SPI, SNTP, DNS asíncrono y MQTT sobre TLS.

### Resumen

- El mismo código de `domain`, `application` y `adapters` corre probado en PC y compilado en el ESP32.
- `esp32_demo` permite mostrar en el aula la telemetría completa, de punta a punta, sin riesgo eléctrico.
