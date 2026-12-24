# IndexNow: envío manual después de publicar

IndexNow avisa a Bing y Yandex de las URLs nuevas o modificadas (issue #261). El sitio ya está verificado en Bing Webmaster Tools. La clave es pública por diseño del protocolo: vive en `data/config/indexnow.yaml` y la app la sirve en `https://datamaq.com.ar/<clave>.txt`.

El envío **no corre en CD**: integrarlo al workflow cambia un proceso compartido y pasa primero por `decisions/`. Se dispara a mano, después de que el deploy quedó verificado:

```bash
# Dry-run (default): muestra las URLs y el payload, sin llamadas de red
python3 scripts/indexnow_submit.py https://datamaq.com.ar/landing/control-demanda
python3 scripts/indexnow_submit.py --desde-sitemap --desde-fecha 2026-12-20

# Envío real: un solo POST a api.indexnow.org
python3 scripts/indexnow_submit.py --desde-sitemap --desde-fecha 2026-12-20 --enviar
```

- Sin `--enviar` no hay llamada de red.
- `--desde-sitemap` exige `--desde-fecha`: sin fecha, el envío sería el sitio entero.
- Solo acepta `https://datamaq.com.ar/...`, hasta 10.000 URLs por ejecución y sin reintentos automáticos.
- Las notas de release viven en el cuerpo del PR de release (el repo no tiene CHANGELOG). Ahí se anota el envío de IndexNow posterior al deploy, con la fecha del release.
