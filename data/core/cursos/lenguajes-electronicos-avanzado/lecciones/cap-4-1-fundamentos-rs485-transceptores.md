### Capa Física RS485 y Transceptores MAX485

El estándar industrial **RS485** es el protocolo de capa física más extendido en plantas de procesos. Permite comunicación serie diferencial multipunto entre hasta 32 dispositivos en un par trenzado de cables a distancias de hasta $1200\text{ metros}$.

#### Transmisión Diferencial ($V_A - V_B$)

A diferencia de la señalización no balanceada como UART (TTL 0-5V), RS485 utiliza dos líneas complementarias denotadas como **A (+)** y **B (-)**:

$$\Delta V = V_A - V_B$$

Las interferencias electromagnéticas inducidas en el cable diferencial afectan a ambos hilos por igual (ruido de modo común). El receptor mide únicamente la diferencia de potencial, cancelando el ruido.

#### Transceptor MAX485 y Control Semidúplex (Half-Duplex)

Dado que se usa un único par de cables, la comunicación es **semidúplex** (solo un dispositivo habla a la vez). Se utilizan los pines de control **DE (Data Enable)** y **RE (Receiver Enable)** unidos a un pin digital del Arduino:

```cpp
const int PIN_DE_RE = 4; // Control de transmisión / recepción MAX485

void setup() {
  pinMode(PIN_DE_RE, OUTPUT);
  digitalWrite(PIN_DE_RE, LOW); // Modo Recepción por defecto
  Serial.begin(9600);
}

void transmitirMensaje(const char* mensaje) {
  digitalWrite(PIN_DE_RE, HIGH); // Habilita transmisor (TX)
  delay(2);
  Serial.print(mensaje);
  Serial.flush();                // Espera que terminen de salir todos los bytes
  digitalWrite(PIN_DE_RE, LOW);  // Vuelve a modo Recepción (RX)
}
```

---

### Resumen
* RS485 es una capa física diferencial altamente inmune al ruido de motores e inductores.
* Los pines `DE` y `RE` controlan el sentido de la comunicación semidúplex.
