### Máquina de Estados Finitos (FSM) pura

En lugar de mezclar `WiFi.status()`, `PubSubClient` y contadores de reintento dentro de un mismo archivo difícil de testear, extraemos toda la lógica de decisión a una clase pura en `src/conexion/application/gestionar_conexion.hpp`: **`GestionarConexion`**.

Sus estados (`enum class EstadoConexion`) modelan exactamente el ciclo de vida de la conectividad:

1. `Init`
2. `WifiConnecting` (timeout configurable, `15000` ms)
3. `EsperandoHora` (espera sincronización NTP hasta `60000` ms antes de validar TLS)
4. `MqttConnecting` (resolución DNS + handshake TLS + MQTT)
5. `MqttConnected` (atención periódica del cliente)
6. `WaitRetry` (espera `5000` ms antes de reintentar)

### Separar la decisión de la ejecución

`GestionarConexion::evaluar(now_ms, wifi_conectado, hora_valida, mqtt_conectado)` no toca ningún hardware ni librería de red: solo recibe el estado actual y devuelve una `AccionConexion` (`IniciarWifi`, `ReiniciarWifi`, `IniciarNtp`, `TimeoutNtp`, `IntentarMqtt`, `AtenderMqtt` o `Ninguna`).

Luego la capa `placa/mqtt` ejecuta esa acción e informa el resultado con `reportar_intento_mqtt(now_ms, ResultadoIntentoMqtt)`.

### Micro-desafío práctico

> Trazá en un diagrama de estados las transiciones de `GestionarConexion` cuando el WiFi cae mientras está en `EsperandoHora` o en `MqttConnected`.

### Resumen

- Separar la máquina de estados pura de los drivers de red permite probar todos los timeouts y caídas en PC.
- `EsperandoHora` es un estado explícito porque la validación de certificados TLS requiere fecha y hora válidas.
