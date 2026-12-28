### Probando cortes de red en milisegundos en la PC

Simular en una placa real que el WiFi se cae a los 15 s, que NTP no responde en 60 s o que `millis()` da la vuelta a los 49,7 días llevaría días. Con `GestionarConexion` pura, `test/test_conexion/reconexion_test.cpp` prueba todos esos escenarios en milisegundos pasando `now_ms` como argumento:

```cpp
TEST(ReconexionMQTT, TimeoutDeWifiPasaAWaitRetryYReintenta) {
    GestionarConexion fsm(15000U, 5000U, 60000U);
    EXPECT_EQ(fsm.evaluar(100U, false, false, false), AccionConexion::IniciarWifi);
    EXPECT_EQ(fsm.estado(), EstadoConexion::WifiConnecting);

    EXPECT_EQ(fsm.evaluar(15101U, false, false, false), AccionConexion::ReiniciarWifi);
    EXPECT_EQ(fsm.estado(), EstadoConexion::WaitRetry);

    EXPECT_EQ(fsm.evaluar(20102U, false, false, false), AccionConexion::Ninguna);
    EXPECT_EQ(fsm.estado(), EstadoConexion::WifiConnecting);
}
```

### Escenarios críticos verificados

- **Timeout WiFi (15 s):** pasa a `WaitRetry` y reintenta tras 5 s.
- **Timeout NTP (60 s):** emite `AccionConexion::TimeoutNtp` y reintenta tras 5 s.
- **Caída de WiFi en `EsperandoHora` o `MqttConnecting`:** vuelve inmediatamente a `WifiConnecting`.
- **DNS en curso (`ResultadoIntentoMqtt::DnsEnCurso`):** no penaliza ni agrega espera de reintento.

### Micro-desafío práctico

> Agregá un `TEST` en `reconexion_test.cpp` que simule una caída de MQTT (`mqtt_conectado = false` estando en `MqttConnected`) manteniendo el WiFi y la hora válidos, y verificá a qué estado transiciona.

### Resumen

- Inyectar el tiempo (`now_ms`) como parámetro vuelve determinista cualquier máquina de estados temporal.
- `pio test -e native` verifica en PC toda la lógica de reconexión y *heartbeat*.
