### Por qué TLS necesita hora real (SNTP)

Un certificado X.509 tiene fecha de emisión y fecha de expiración. Al encender, el ESP32 no tiene reloj con batería (*RTC*): arranca en 1970. Sin sincronizar la hora por **SNTP** (`configTime` contra `pool.ntp.org` definidos en `src/config.hpp`), la validación TLS rechazaría cualquier certificado como inválido.

Por eso `GestionarConexion` incluye el estado explícito `EsperandoHora` antes de intentar abrir TLS.

### DNS no bloqueante y `WiFiClientSecure`

1. **Resolución DNS asíncrona:** en `resolve_broker_ip()`, la tarea de red usa `dns_gethostbyname` de lwIP con `DnsResolutionContext` atómico. Mientras está en curso, devuelve `ResultadoIntentoMqtt::DnsEnCurso` sin bloquear ni contar como intento fallido.
2. **TLS estricto en puerto `8883`:** `wifi_client_` es un `WiFiClientSecure` configurado con el certificado raíz `Config::MQTT::CA_CERT_ISRG_ROOT_X1` (la CA raíz de Let's Encrypt; usá la que corresponda a tu broker). Está prohibido deshabilitar la verificación con `setInsecure()`, y nunca se envían credenciales MQTT sin TLS activo.

### Micro-desafío práctico

> Ubicá `CA_CERT_ISRG_ROOT_X1` y `BROKER_PORT = 8883` en `src/config.hpp` y explicá qué pasaría si un servidor presentara un certificado autofirmado no emitido por esa CA.

### Resumen

- SNTP (`configTime`) es requisito previo para validar certificados TLS.
- El DNS asíncrono evita congelar la tarea de red o penalizar búsquedas en curso.
- `WiFiClientSecure` con CA explícita autentica el broker antes de transmitir usuario y contraseña.
