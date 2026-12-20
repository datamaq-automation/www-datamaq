#!/bin/bash
set -e

# Cargar configuración desde .env.deploy si existe. Si no, se espera que las
# variables estén definidas como entorno (por ejemplo, en GitHub Actions).
if [ -f "scripts/.env.deploy" ]; then
    source scripts/.env.deploy
fi

# Rama a desplegar y URL del health-check. Los defaults son producción (main, :8001);
# staging (www-dev) los sobreescribe desde deploy-staging.yml.
DEPLOY_BRANCH="${DEPLOY_BRANCH:-main}"
DEPLOY_HEALTH_URL="${DEPLOY_HEALTH_URL:-http://127.0.0.1:8001/}"
DEPLOY_PUBLIC_URL="${DEPLOY_PUBLIC_URL:-}"

# Validaciones mínimas
if [ -z "$DEPLOY_SSH_HOST" ] || [ -z "$DEPLOY_SSH_PORT" ] || [ -z "$DEPLOY_SSH_USER" ] || [ -z "$DEPLOY_REMOTE_DIR" ] || [ -z "$DEPLOY_SERVICE_NAME" ]; then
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
ssh -T -p "$DEPLOY_SSH_PORT" "$DEPLOY_SSH_USER@$DEPLOY_SSH_HOST" \
    DEPLOY_REMOTE_DIR="$DEPLOY_REMOTE_DIR" \
    DEPLOY_SERVICE_NAME="$DEPLOY_SERVICE_NAME" \
    DEPLOY_BRANCH="$DEPLOY_BRANCH" \
    DEPLOY_HEALTH_URL="$DEPLOY_HEALTH_URL" \
    DEPLOY_PUBLIC_URL="$DEPLOY_PUBLIC_URL" \
    bash <<'EOF'
    set -e

    echo "==> Cambiando a $DEPLOY_REMOTE_DIR"
    cd "$DEPLOY_REMOTE_DIR" || { echo "Error: no se pudo entrar a $DEPLOY_REMOTE_DIR"; exit 1; }

    echo "==> Guardando commit actual para posible rollback..."
    PREVIOUS_COMMIT=$(git rev-parse HEAD)

    echo "==> Verificando permisos de escritura sobre el repositorio git..."
    NOT_WRITABLE=$(find .git -maxdepth 2 ! -writable 2>/dev/null | head -1)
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

    echo "==> Instalando dependencias..."
    ./.venv/bin/pip install -r requirements.txt

    echo "==> Aplicando migraciones de base de datos..."
    ./.venv/bin/alembic upgrade head

    # 4. Verificación de importación previa al reinicio (evita bucles si faltan dependencias o sintaxis)
    echo "==> Verificando importación de la aplicación antes de reiniciar..."
    if ! ./.venv/bin/python -c "import src.infrastructure.fastapi.app"; then
        echo "ERROR: Falló la importación de src.infrastructure.fastapi.app."
        echo "El servicio NO será reiniciado para evitar bucle de fallos. Abortando deploy..."
        git reset --hard "$PREVIOUS_COMMIT"
        exit 1
    fi
    echo "✅ Importación de la aplicación exitosa."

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
        if ! ./.venv/bin/python3 -c "
import pathlib, sys
from src.infrastructure.settings import config

raiz = pathlib.Path(sys.argv[1])
is_staging = sys.argv[2].lower() == 'true'
requeridos = [
    raiz / 'index.html',
    raiz / '404.html',
    raiz / 'sitemap.xml',
    raiz / 'landing' / 'calidad-energia' / 'index.html',
]
faltantes = [str(p) for p in requeridos if not p.is_file()]
if faltantes:
    print(f'ERROR: Faltan archivos generados: {faltantes}')
    sys.exit(1)

index_html = (raiz / 'index.html').read_text(encoding='utf-8')
base_url = config.BASE_URL.rstrip('/')
if base_url not in index_html:
    print(f'ERROR: BASE_URL ({base_url}) no aparece en {raiz / \"index.html\"}')
    sys.exit(1)

tiene_noindex = \"<meta name='robots' content='noindex, nofollow'>\" in index_html
if is_staging and not tiene_noindex:
    print('ERROR: En staging falta meta robots noindex en index.html')
    sys.exit(1)
if not is_staging and tiene_noindex:
    print('ERROR: En producción index.html contiene noindex')
    sys.exit(1)
print(f'✅ Verificación de {raiz} OK (BASE_URL={base_url}, staging={is_staging}).')
" "$destino" "$IS_STAGING_ENV"; then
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

    # 2 y 3. Comprobación local con código HTTP real, x-commit-sha y excepción sin enmascarar
    check_local_health() {
        local url="$1"
        local expected_commit="$2"
        ./.venv/bin/python3 -c "
import sys, urllib.request, urllib.error
url = sys.argv[1]
expected_sha = sys.argv[2][:7].lower() if len(sys.argv) > 2 and sys.argv[2] else ''
try:
    req = urllib.request.Request(url, headers={'User-Agent': 'Datamaq-Deploy-HealthCheck/1.0'})
    with urllib.request.urlopen(req, timeout=5) as resp:
        status = resp.status
        sha = resp.headers.get('x-commit-sha', '').strip().lower()
        if status == 200:
            if expected_sha and sha != expected_sha:
                print(f'MISMATCH: status=200 pero x-commit-sha={sha} (esperado={expected_sha})')
                sys.exit(2)
            print(f'OK: status=200 x-commit-sha={sha}')
            sys.exit(0)
        else:
            print(f'HTTP_STATUS: {status}')
            sys.exit(1)
except urllib.error.HTTPError as e:
    sha = e.headers.get('x-commit-sha', '').strip().lower() if e.headers else ''
    print(f'HTTP_ERROR: {e.code} ({e.reason}) sha={sha}')
    sys.exit(1)
except urllib.error.URLError as e:
    print(f'URL_ERROR: {e.reason}')
    sys.exit(1)
except Exception as e:
    print(f'EXCEPTION: {type(e).__name__}: {e}')
    sys.exit(1)
" "$url" "$expected_commit"
    }

    echo "==> Verificando salud local ($LOCAL_HEALTH_URL, commit $TARGET_COMMIT)..."
    MAX_WAIT=30
    INTERVAL=2
    ATTEMPTS=$((MAX_WAIT / INTERVAL))
    HEALTH_OK=false

    for i in $(seq 1 "$ATTEMPTS"); do
        sleep "$INTERVAL"
        CHECK_OUTPUT=$(check_local_health "$LOCAL_HEALTH_URL" "$TARGET_COMMIT" 2>&1)
        CHECK_STATUS=$?
        if [ $CHECK_STATUS -eq 0 ]; then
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
            RB_OUTPUT=$(check_local_health "$LOCAL_HEALTH_URL" "$PREVIOUS_COMMIT" 2>&1)
            RB_STATUS=$?
            if [ $RB_STATUS -eq 0 ]; then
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

    ./.venv/bin/python3 -c "
import sys, urllib.request, urllib.error
public_url = sys.argv[1]
is_staging = sys.argv[2].lower() == 'true'
user_agent = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

try:
    req = urllib.request.Request(public_url, headers={'User-Agent': user_agent})
    with urllib.request.urlopen(req, timeout=10) as resp:
        status = resp.status
        robots_tag = resp.headers.get('x-robots-tag', '').strip()
        sha = resp.headers.get('x-commit-sha', '').strip()
        print(f'Prueba de humo pública: status={status}, sha={sha}')
        if is_staging:
            if 'noindex' in robots_tag.lower():
                print(f'✅ x-robots-tag verificado en staging: {robots_tag}')
            else:
                print(f'⚠️ AVISO: En staging x-robots-tag no contiene noindex (header: \"{robots_tag}\")')
except Exception as e:
    print(f'⚠️ AVISO: La prueba de humo por el dominio público falló: {e}')
    print('Nota: El servicio local está sano; el fallo en el dominio público no bloquea el deploy (puede deberse a DNS, CDN o red).')
" "$PUBLIC_HEALTH_URL" "$IS_STAGING_ENV" || echo "⚠️ AVISO: Error en ejecución de prueba de humo (no bloqueante)."
EOF

if [ $? -eq 0 ]; then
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
