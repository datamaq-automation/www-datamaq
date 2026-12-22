# deploy/

Archivos que se instalan o corren en el servidor (VPS de producción). No se ejecutan desde la máquina local.

- `watchdog_leads.service.ejemplo`: unidad systemd oneshot que corre `scripts/watchdog_leads.py` como el usuario `datamaq`.
- `watchdog_leads.timer.ejemplo`: dispara el servicio cada 5 minutos.

Instalación (la ejecuta DevOps en `datamaq-vps`, con la confirmación del dueño en esa sesión para cada comando de escritura o de `sudo`):

    sudo cp deploy/watchdog_leads.service.ejemplo /etc/systemd/system/watchdog_leads.service
    sudo cp deploy/watchdog_leads.timer.ejemplo /etc/systemd/system/watchdog_leads.timer
    sudo systemctl daemon-reload
    sudo systemctl enable --now watchdog_leads.timer

Los archivos instalados en el servidor no cambian al mover estos archivos dentro del repo.
