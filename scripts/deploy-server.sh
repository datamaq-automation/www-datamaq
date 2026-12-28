#!/usr/bin/env bash
# scripts/deploy-server.sh — Despliega el sitio en el VPS por SSH, con rollback si no queda sano.
set -euo pipefail

# Cargar configuración desde .env.deploy si existe. Si no, se espera que las
# variables estén definidas como entorno (por ejemplo, en GitHub Actions).
if [ -f "scripts/.env.deploy" ]; then
    # shellcheck source=/dev/null
    source scripts/.env.deploy
fi

# Rama a desplegar y URL del health-check. Los defaults son producción (main, :8001);
# staging (www-dev) los sobreescribe desde deploy-staging.yml.
DEPLOY_BRANCH="${DEPLOY_BRANCH:-main}"
DEPLOY_HEALTH_URL="${DEPLOY_HEALTH_URL:-http://127.0.0.1:8001/}"
DEPLOY_PUBLIC_URL="${DEPLOY_PUBLIC_URL:-}"

# Validaciones mínimas
if [ -z "${DEPLOY_SSH_HOST:-}" ] || [ -z "${DEPLOY_SSH_PORT:-}" ] || [ -z "${DEPLOY_SSH_USER:-}" ] || [ -z "${DEPLOY_REMOTE_DIR:-}" ] || [ -z "${DEPLOY_SERVICE_NAME:-}" ]; then
    echo "Error: faltan variables de configuración del deploy."
    echo "Definilas en scripts/.env.deploy o como variables de entorno:"
    echo "  DEPLOY_SSH_HOST, DEPLOY_SSH_PORT, DEPLOY_SSH_USER, DEPLOY_REMOTE_DIR, DEPLOY_SERVICE_NAME"
    exit 1
fi

if [ "$DEPLOY_SSH_USER" = "root" ]; then
    echo "Error: no se permite desplegar como root. Usá un usuario dedicado."
    exit 1
fi

# Guard: prohibido ejecutar el deploy desde el propio VPS. Si DEPLOY_SSH_HOST
# coincide con el hostname o con alguna IP local, el ssh intentaría conectarse a
# sí mismo (auto-SSH), fallando por "Host key verification failed" o generando
# artefactos. El despliegue debe correr desde GitHub Actions (workflow_dispatch) o desde una máquina local.
LOCAL_NAMES="$(hostname 2>/dev/null || true) $(hostname -f 2>/dev/null || true) $(hostname -I 2>/dev/null || true)"
case " $LOCAL_NAMES " in
    *" $DEPLOY_SSH_HOST "*)
        echo "Error: no ejecutar deploy-server.sh dentro del VPS."
        echo "El host destino ($DEPLOY_SSH_HOST) coincide con este equipo."
        echo "Desplegá desde otra máquina: el deploy a producción es manual (decisions/2026-11-21_deploys-manuales-por-devops.md)."
        exit 1
        ;;
esac

# Función de log local
log() { echo "[$(date +"%Y-%m-%dT%H:%M:%S")] $1"; }

log "Iniciando despliegue de Datamaq en $DEPLOY_SSH_HOST..."

# Ejecutamos los comandos remotos. Usamos un heredoc entre comillas simples y
# pasamos las variables necesarias como entorno al proceso bash remoto. Esto
# evita expansiones locales indeseadas y permite usar variables de forma segura
# dentro del bloque remoto (por ejemplo, el commit previo para rollback).
if ssh -T -p "$DEPLOY_SSH_PORT" "$DEPLOY_SSH_USER@$DEPLOY_SSH_HOST" \
    DEPLOY_REMOTE_DIR="$DEPLOY_REMOTE_DIR" \
    DEPLOY_SERVICE_NAME="$DEPLOY_SERVICE_NAME" \
    DEPLOY_BRANCH="$DEPLOY_BRANCH" \
    DEPLOY_HEALTH_URL="$DEPLOY_HEALTH_URL" \
    DEPLOY_PUBLIC_URL="$DEPLOY_PUBLIC_URL" \
    bash <<'EOF'
    set -euo pipefail

    echo "==> Cambiando a $DEPLOY_REMOTE_DIR"
    cd "$DEPLOY_REMOTE_DIR" || { echo "Error: no se pudo entrar a $DEPLOY_REMOTE_DIR"; exit 1; }

    echo "==> Guardando commit actual para posible rollback..."
    PREVIOUS_COMMIT=$(git rev-parse HEAD)

    echo "==> Verificando permisos de escritura sobre el repositorio git..."
    NOT_WRITABLE=$(find .git -maxdepth 2 ! -writable 2>/dev/null | head -1 || true)
    if [ -n "$NOT_WRITABLE" ]; then
        echo "ERROR: Sin permiso de escritura en '$NOT_WRITABLE'."
        echo "Corregí el ownership del repositorio en el VPS:"
        echo "  sudo chown -R <usuario_despliegue>:<grupo> $DEPLOY_REMOTE_DIR"
        exit 1
    fi

    echo "==> Actualizando código (rama $DEPLOY_BRANCH)..."
    git fetch origin "$DEPLOY_BRANCH"
    git checkout "$DEPLOY_BRANCH"
    git pull --ff-only origin "$DEPLOY_BRANCH"
    TARGET_COMMIT=$(git rev-parse HEAD)

    # Copia fuera del repo: tras un rollback el commit anterior puede no tener este archivo.
    TEMPORAL=$(mktemp -d)
    trap 'rm -rf "$TEMPORAL"' EXIT
    COMPROBADOR="$TEMPORAL/comprobar_despliegue.py"
    cp src/infrastructure/cli/comprobar_despliegue.py "$COMPROBADOR"
    comprobar() { PYTHONPATH="$PWD" ./.venv/bin/python3 "$COMPROBADOR" "$@"; }

    echo "==> Instalando dependencias..."
    ./.venv/bin/pip install -r requirements.txt

    # 4. Importar la aplicación también comprueba la configuración: si falta una variable obligatoria, se corta
    # acá, antes de migrar la base y de reiniciar, y el código vuelve al commit que está andando.
    echo "==> Verificando importación de la aplicación antes de reiniciar..."
    if ! comprobar importar; then
        echo "ERROR: Falló la importación de src.infrastructure.fastapi.app."
        echo "El servicio NO será reiniciado para evitar bucle de fallos. Abortando deploy..."
        git reset --hard "$PREVIOUS_COMMIT"
        exit 1
    fi
    echo "✅ Importación de la aplicación exitosa."

    echo "==> Aplicando migraciones de base de datos..."
    ./.venv/bin/alembic upgrade head

    IS_STAGING_ENV="false"
    if [ "$DEPLOY_BRANCH" = "develop" ] || [ "$DEPLOY_SERVICE_NAME" = "datamaq-www-dev" ]; then
        IS_STAGING_ENV="true"
    fi

    generar_y_verificar_public() {
        local destino="public.nuevo"
        rm -rf "$destino"
        echo "==> Generando sitio estático en $destino..."
        if ! PUBLIC_DIR="$destino" ./.venv/bin/python3 -m src.infrastructure.cli.generar_sitio; then
            echo "ERROR: Falló la generación del sitio estático en $destino."
            rm -rf "$destino"
            return 1
        fi
        if ! comprobar sitio "$destino" "$IS_STAGING_ENV"; then
            rm -rf "$destino"
            return 1
        fi
        rm -rf public.anterior
        if [ -d public ]; then
            mv public public.anterior
        fi
        mv "$destino" public
        rm -rf public.anterior
        return 0
    }

    if ! generar_y_verificar_public; then
        echo "El servicio NO será reiniciado. Abortando deploy..."
        git reset --hard "$PREVIOUS_COMMIT"
        exit 1
    fi

    # 1. Resolver puerto local y URL de health-check local (127.0.0.1:<puerto>)
    SERVICE_PORT=$(systemctl cat "$DEPLOY_SERVICE_NAME" 2>/dev/null | grep -oE -- '--port[ =]+[0-9]+' | awk '{print $NF}' | head -1 || true)
    if [ -z "$SERVICE_PORT" ]; then
        if [ "$DEPLOY_SERVICE_NAME" = "datamaq-www-dev" ] || [ "$DEPLOY_BRANCH" = "develop" ]; then
            SERVICE_PORT="8005"
        else
            SERVICE_PORT="8001"
        fi
    fi

    if [[ "$DEPLOY_HEALTH_URL" =~ ^http://(127\.0\.0\.1|localhost):[0-9]+ ]]; then
        LOCAL_HEALTH_URL="$DEPLOY_HEALTH_URL"
    else
        LOCAL_HEALTH_URL="http://127.0.0.1:${SERVICE_PORT}/"
    fi

    # Determinar URL pública para la prueba de humo
    if [[ "$DEPLOY_HEALTH_URL" =~ ^https?:// ]] && [[ ! "$DEPLOY_HEALTH_URL" =~ ^http://(127\.0\.0\.1|localhost) ]]; then
        PUBLIC_HEALTH_URL="$DEPLOY_HEALTH_URL"
    elif [ -n "$DEPLOY_PUBLIC_URL" ]; then
        PUBLIC_HEALTH_URL="$DEPLOY_PUBLIC_URL"
    elif [ "$DEPLOY_BRANCH" = "develop" ] || [ "$DEPLOY_SERVICE_NAME" = "datamaq-www-dev" ]; then
        PUBLIC_HEALTH_URL="https://www-dev.datamaq.com.ar/"
    else
        PUBLIC_HEALTH_URL="https://datamaq.com.ar/"
    fi

    echo "==> Reiniciando servicio $DEPLOY_SERVICE_NAME..."
    sudo systemctl restart "$DEPLOY_SERVICE_NAME"

    # 2 y 3. Comprobación local con código HTTP real, x-commit-sha y error sin enmascarar
    echo "==> Verificando salud local ($LOCAL_HEALTH_URL, commit $TARGET_COMMIT)..."
    MAX_WAIT=30
    INTERVAL=2
    ATTEMPTS=$((MAX_WAIT / INTERVAL))
    HEALTH_OK=false

    for i in $(seq 1 "$ATTEMPTS"); do
        sleep "$INTERVAL"
        # Dentro del `if`: suelto, `set -e` cortaría en el primer intento, sin reintentos ni rollback.
        if CHECK_OUTPUT=$(comprobar salud "$LOCAL_HEALTH_URL" "$TARGET_COMMIT" 2>&1); then
            HEALTH_OK=true
            echo "✅ Health-check OK ($CHECK_OUTPUT) en el intento $i."
            break
        fi
        echo "Intento $i/$ATTEMPTS: $CHECK_OUTPUT. Reintentando..."
    done

    # 6. Rollback verificado con el mismo check; error explícito si también falla
    if [ "$HEALTH_OK" != true ]; then
        echo "❌ ERROR: El health-check local falló después de ${MAX_WAIT}s. Ejecutando rollback a $PREVIOUS_COMMIT..."
        git reset --hard "$PREVIOUS_COMMIT"
        ./.venv/bin/pip install -r requirements.txt || true
        echo "==> Regenerando sitio estático con el commit anterior ($PREVIOUS_COMMIT)..."
        generar_y_verificar_public || ./.venv/bin/python3 -m src.infrastructure.cli.generar_sitio || true
        echo "==> Reiniciando servicio $DEPLOY_SERVICE_NAME con versión anterior..."
        sudo systemctl restart "$DEPLOY_SERVICE_NAME"

        echo "==> Verificando salud local tras rollback ($LOCAL_HEALTH_URL, commit $PREVIOUS_COMMIT)..."
        ROLLBACK_OK=false
        for i in $(seq 1 "$ATTEMPTS"); do
            sleep "$INTERVAL"
            if RB_OUTPUT=$(comprobar salud "$LOCAL_HEALTH_URL" "$PREVIOUS_COMMIT" 2>&1); then
                ROLLBACK_OK=true
                echo "✅ Rollback verificado OK ($RB_OUTPUT) en el intento $i."
                break
            fi
            echo "Intento rollback $i/$ATTEMPTS: $RB_OUTPUT. Reintentando..."
        done

        if [ "$ROLLBACK_OK" != true ]; then
            echo "🔥 CRITICAL ERROR: El rollback a $PREVIOUS_COMMIT TAMBIÉN falló. El servicio no responde o no volvió a la versión previa."
            exit 1
        fi

        echo "ERROR: Deploy fallido. Rollback a $PREVIOUS_COMMIT ejecutado y verificado exitosamente."
        exit 1
    fi

    echo "==> Verificando estado del servicio..."
    if ! systemctl is-active "$DEPLOY_SERVICE_NAME"; then
        echo "❌ ERROR: El servicio $DEPLOY_SERVICE_NAME no está activo tras el despliegue."
        exit 1
    fi

    # 5. Prueba de humo por el dominio público con User-Agent de navegador (avisa, no hace rollback)
    echo "==> Ejecutando prueba de humo por el dominio público ($PUBLIC_HEALTH_URL)..."

    comprobar humo "$PUBLIC_HEALTH_URL" "$IS_STAGING_ENV" || echo "⚠️ AVISO: Error en ejecución de prueba de humo (no bloqueante)."
EOF
then
    log "Despliegue exitoso."
else
    log "ERROR: El despliegue falló."
    exit 1
fi

# Purga la caché de Cloudflare tras un despliegue exitoso. No bloqueante si las
# credenciales (CF_API_TOKEN/CF_ZONE_ID) no están definidas; en CI provienen de
# los secrets de GitHub Actions.
log "Purgando caché de Cloudflare..."
python3 scripts/purge_cloudflare.py
