### Comunicación Bus I2C y Pantallas con Librería Wire

El bus **I2C** (Inter-Integrated Circuit) es un protocolo síncrono de 2 hilos que permite conectar múltiples periféricos al Arduino utilizando solo dos pines de comunicación:

* **SDA (Serial Data):** Línea de datos (Pin A4 en Arduino Uno).
* **SCL (Serial Clock):** Línea de reloj (Pin A5 en Arduino Uno).

#### Uso de la Librería `<Wire.h>` y Pantallas LCD/OLED

En C/C++ se incluye la librería oficial `<Wire.h>` para gestionar la comunicación I2C:

```cpp
#include <Wire.h>
#include <LiquidCrystal_I2C.h> // Librería para LCD I2C (dirección típica 0x27)

// Inicializa el LCD de 16 columnas x 2 filas en la dirección I2C 0x27
LiquidCrystal_I2C lcd(0x27, 16, 2);

void setup() {
  lcd.init();          // Inicializa la pantalla
  lcd.backlight();     // Enciende la luz de fondo
  
  lcd.setCursor(0, 0); // Columna 0, Fila 0
  lcd.print("DataMaq Control");
  
  lcd.setCursor(0, 1); // Columna 0, Fila 1
  lcd.print("Arduino Uno C++");
}

void loop() {
  // Bucle principal de actualización de pantalla
}
```

---

### Resumen
* I2C requiere solo 2 pines (`SDA` y `SCL`) asignados a `A4` y `A5` en el Arduino Uno.
* Las librerías de periféricos I2C facilitan mostrar datos e interfaces visuales sin consumir pines GPIO digitales.
