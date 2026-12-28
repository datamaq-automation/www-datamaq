# Precios de venta

Los precios de venta viven en la tabla `precios_venta` de la base de la web, y la única forma de leerlos es `ConsultarPrecio` (`src/application/precios/`). Sin precio vigente y publicable, responde «A cotizar». Ningún importe va en el repositorio, los tests ni los commits, y no se cargan costos ni márgenes.

El CSV se guarda fuera del repositorio, con estas columnas exactas:

```text
codigo,descripcion,unidad,importe,vigente_desde,vigente_hasta,publicable
```

`importe` va sin separador de miles y con punto decimal, con dos decimales como máximo: «15000» o «15000.50». Cualquier otra forma, como «15.000», rechaza la lista completa e indica la línea y el valor. `vigente_hasta` puede quedar vacío. `publicable` vacío es «no».

```bash
python3 -m src.infrastructure.cli.cargar_precios <lista.csv> --autor "<nombre>"            # simula
python3 -m src.infrastructure.cli.cargar_precios <lista.csv> --autor "<nombre>" --aplicar  # guarda
```

La carga solo agrega filas: el precio anterior queda guardado. La tabla la crea la migración `11_add_precios_venta`, que se aplica sola al desplegar.
