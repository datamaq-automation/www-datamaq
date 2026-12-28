"""tests/unit/test_deploy_server_script.py

Pruebas unitarias para scripts/deploy-server.sh y .github/workflows/deploy.yml.
Verifica:
1. Sintaxis de bash válida en scripts/deploy-server.sh.
2. Definición explícita de DEPLOY_HEALTH_URL en deploy.yml (parseando el YAML, no el texto).
3. Corrida completa del script con un servidor falso: reintentos, rollback y comprobaciones antes de reiniciar.

Las comprobaciones en sí se prueban en tests/unit/test_comprobar_despliegue.py.

Decisión: decisions/2026-10-27_cd-health-check-robusto.md
Issue: datamaq-automation/datamaq#82
"""

import subprocess
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEPLOY_YML = REPO_ROOT / ".github" / "workflows" / "deploy.yml"
GUARD_STEP = "Verificar que el deploy sea desde main"
CI_PR_YML = REPO_ROOT / ".github" / "workflows" / "ci-pr.yml"


def _parse_yaml(text: str) -> dict[str, Any]:
    """Parsea un workflow con yaml.safe_load: los comentarios YAML no llegan al resultado."""
    doc: Any = yaml.safe_load(text)
    assert isinstance(doc, dict), "el workflow debe ser un mapa YAML"
    return cast(dict[str, Any], doc)


def _health_url_activa(text: str) -> str | None:
    """DEPLOY_HEALTH_URL del env del step 'Deploy to VPS', solo si está activo (no comentado)."""
    for step in _parse_yaml(text)["jobs"]["deploy"]["steps"]:
        if step.get("name") == "Deploy to VPS":
            valor = step.get("env", {}).get("DEPLOY_HEALTH_URL")
            return None if valor is None else str(valor)
    return None


def _triggers_activos(text: str) -> set[str]:
    """Eventos activos de `on`. PyYAML lee la clave `on` como True."""
    doc: dict[Any, Any] = _parse_yaml(text)
    on: Any = doc.get(True, doc.get("on"))
    if isinstance(on, dict):
        return {str(evento) for evento in cast(dict[str, Any], on)}
    if isinstance(on, list):
        return {str(evento) for evento in cast(list[str], on)}
    if isinstance(on, str):
        return {on}
    return set()


def _comentar_lineas(text: str, desde: str, hasta: str) -> str:
    """Convierte en comentario YAML el bloque que empieza en la línea con `desde` y termina antes de `hasta`."""
    lines = text.splitlines(keepends=True)
    inicio = next(n for n, linea in enumerate(lines) if desde in linea)
    fin = next(n for n in range(inicio + 1, len(lines)) if hasta in lines[n])
    for n in range(inicio, fin):
        contenido = lines[n].lstrip()
        if contenido.strip():
            sangria = lines[n][: len(lines[n]) - len(contenido)]
            lines[n] = f"{sangria}# {contenido}"
    return "".join(lines)


def _guard_main_activo(text: str) -> bool:
    """Hay un step activo que corta (exit 1) si no se ejecuta desde main, y va antes de 'Deploy to VPS'."""
    steps: list[dict[str, Any]] = _parse_yaml(text)["jobs"]["deploy"]["steps"]
    nombres = [str(step.get("name", "")) for step in steps]
    if GUARD_STEP not in nombres or "Deploy to VPS" not in nombres:
        return False
    guard = steps[nombres.index(GUARD_STEP)]
    return (
        guard.get("if") == "github.ref != 'refs/heads/main'"
        and "exit 1" in str(guard.get("run", ""))
        and nombres.index(GUARD_STEP) < nombres.index("Deploy to VPS")
    )


def test_deploy_server_script_syntax() -> None:
    """Verifica que scripts/deploy-server.sh tenga sintaxis bash válida."""
    script_path = REPO_ROOT / "scripts" / "deploy-server.sh"
    assert script_path.exists(), "scripts/deploy-server.sh no existe"

    result = subprocess.run(
        ["bash", "-n", str(script_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"Error de sintaxis en deploy-server.sh: {result.stderr}"


def test_deploy_yml_solo_se_dispara_a_mano() -> None:
    """deploy.yml corre solo con workflow_dispatch: el dueño lo lanza sobre main y aprueba en production.

    Decisión: decisions/2026-12-14_release-www-desde-boton-de-github.md (repo padre).
    """
    content = DEPLOY_YML.read_text(encoding="utf-8")

    assert _triggers_activos(content) == {"workflow_dispatch"}


def test_push_a_main_reagregado_se_detecta() -> None:
    """Si alguien vuelve a sumar push a main, el test anterior tiene que fallar."""
    content = DEPLOY_YML.read_text(encoding="utf-8")
    base = "on:\n  workflow_dispatch:"
    assert base in content, "el bloque on: cambió; actualizar el mutante"
    mutante = content.replace(base, "on:\n  push:\n    branches: [main]\n  workflow_dispatch:")

    assert _triggers_activos(mutante) == {"push", "workflow_dispatch"}


VERIFICACION_STEP = "Verificar x-commit-sha en producción"
SHA_DESPLEGADO = "e215c01361aa000a78f0821ea5ba8c5119273d18"


def _verificacion_run() -> str:
    """`run` del step de verificación externa; tiene que ir después de 'Deploy to VPS'."""
    steps: list[dict[str, Any]] = _parse_yaml(DEPLOY_YML.read_text(encoding="utf-8"))["jobs"]["deploy"]["steps"]
    nombres = [str(step.get("name", "")) for step in steps]
    assert nombres.index(VERIFICACION_STEP) > nombres.index("Deploy to VPS")
    return str(steps[nombres.index(VERIFICACION_STEP)]["run"])


def _correr_verificacion(tmp_path: Path, respuestas: list[str]) -> tuple[subprocess.CompletedProcess[str], int]:
    """Ejecuta el `run` real con curl y sleep falsos. Cada respuesta es un x-commit-sha ('' = sin cabecera).

    Devuelve el proceso y la cantidad de veces que se llamó a curl.
    """
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (tmp_path / "respuestas").write_text("\n".join(respuestas) + "\n", encoding="utf-8")
    (bin_dir / "curl").write_text(
        "#!/bin/bash\n"
        f'[ "${{*: -1}}" = "https://datamaq.com.ar/" ] || exit 2\n'
        f'n=$(cat "{tmp_path}/llamadas" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "{tmp_path}/llamadas"\n'
        f'sha=$(sed -n "${{n}}p" "{tmp_path}/respuestas")\n'
        "printf 'HTTP/2 200\\r\\n'\n"
        '[ -n "$sha" ] && printf \'X-Commit-Sha: %s\\r\\n\' "$sha"\n'
        "printf '\\r\\n'\n",
        encoding="utf-8",
    )
    (bin_dir / "sleep").write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    for exe in ("curl", "sleep"):
        (bin_dir / exe).chmod(0o755)
    entorno = {"PATH": f"{bin_dir}:/usr/bin:/bin", "GITHUB_SHA": SHA_DESPLEGADO}
    res = subprocess.run(["bash", "-c", _verificacion_run()], capture_output=True, text=True, env=entorno, check=False)
    llamadas = int((tmp_path / "llamadas").read_text(encoding="utf-8").strip())
    return res, llamadas


def test_verificacion_pasa_cuando_produccion_sirve_el_commit(tmp_path: Path) -> None:
    res, llamadas = _correr_verificacion(tmp_path, ["8f095d2", "", SHA_DESPLEGADO[:7]])
    assert res.returncode == 0, res.stderr
    assert llamadas == 3


def test_verificacion_falla_tras_seis_intentos_con_otro_commit(tmp_path: Path) -> None:
    res, llamadas = _correr_verificacion(tmp_path, ["8f095d2"] * 6)
    assert res.returncode == 1
    assert llamadas == 6
    assert "desplegado; decidir rollback" in res.stderr


def test_deploy_yml_guard_exige_ejecutar_desde_main() -> None:
    """El job deploy corta si no corre desde main, antes del step que toca SSH y el VPS."""
    assert _guard_main_activo(DEPLOY_YML.read_text(encoding="utf-8"))


def test_guard_comentado_no_cuenta() -> None:
    """Si el step del guard queda comentado, el test anterior tiene que fallar."""
    content = DEPLOY_YML.read_text(encoding="utf-8")
    comentado = _comentar_lineas(content, desde=GUARD_STEP, hasta="      - name: Checkout")

    assert comentado != content, "el mutante no cambió el archivo"
    assert not _guard_main_activo(comentado)


COMMIT_NUEVO = "b" * 40
COMMIT_ANTERIOR = "a" * 40


def _desplegar(tmp_path: Path, **falla: str) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    """Corre el script entero con ssh, git, systemctl y Python falsos. Devuelve el proceso y lo que se llamó.

    `falla` puede llevar `importar`, `sitio` (cualquier valor) y `salud_nuevo` o `salud_anterior`: cuántos
    intentos seguidos fallan con ese commit.
    """
    repo, bin_dir = tmp_path / "repo", tmp_path / "bin"
    venv = repo / ".venv" / "bin"
    for carpeta in (repo / ".git", repo / "src/infrastructure/cli", venv, bin_dir):
        carpeta.mkdir(parents=True)
    (repo / "src/infrastructure/cli/comprobar_despliegue.py").touch()
    (repo / "commit").write_text(COMMIT_ANTERIOR, encoding="utf-8")
    registro = tmp_path / "registro"
    anotar = f'echo "$(basename "$0") $*" >> "{registro}"\n'
    python = f"""{anotar}
[ "$1" = "-m" ] && {{ mkdir -p "$PUBLIC_DIR"; exit 0; }}
case "$2" in
    importar) [ -z "{falla.get("importar", "")}" ] ;;
    sitio) [ -z "{falla.get("sitio", "")}" ] ;;
    salud)
        case "$4" in b*) tope={falla.get("salud_nuevo", "0")} ;; *) tope={falla.get("salud_anterior", "0")} ;; esac
        n=$(cat "{tmp_path}/n-$4" 2>/dev/null || echo 0); echo $((n + 1)) > "{tmp_path}/n-$4"
        [ "$n" -ge "$tope" ] ;;
esac
"""
    git = f"""{anotar}
case "$1" in
    rev-parse) cat commit ;;
    pull) printf {COMMIT_NUEVO} > commit ;;
    reset) printf '%s' "$3" > commit; rm -f src/infrastructure/cli/comprobar_despliegue.py ;;
esac
"""
    ejecutables = {
        bin_dir / "ssh": 'while [ "${1#DEPLOY_}" = "$1" ]; do shift; done\nexec env "$@"\n',
        bin_dir / "git": git,
        bin_dir / "sudo": anotar,
        bin_dir / "systemctl": anotar,
        bin_dir / "sleep": "exit 0\n",
        bin_dir / "python3": anotar,
        venv / "pip": anotar,
        venv / "alembic": anotar,
        venv / "python3": python,
    }
    for ruta, cuerpo in ejecutables.items():
        ruta.write_text(f"#!/bin/bash\n{cuerpo}", encoding="utf-8")
        ruta.chmod(0o755)
    entorno = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "DEPLOY_SSH_HOST": "servidor.example.test",
        "DEPLOY_SSH_PORT": "22",
        "DEPLOY_SSH_USER": "despliegue",
        "DEPLOY_REMOTE_DIR": str(repo),
        "DEPLOY_SERVICE_NAME": "sitio-de-prueba",
    }
    script = REPO_ROOT / "scripts" / "deploy-server.sh"
    res = subprocess.run(["bash", str(script)], capture_output=True, text=True, env=entorno, cwd=tmp_path, check=False)
    return res, registro.read_text(encoding="utf-8").splitlines()


REINICIO = "sudo systemctl restart sitio-de-prueba"
ROLLBACK = f"git reset --hard {COMMIT_ANTERIOR}"
PURGA = "python3 scripts/purge_cloudflare.py"


def test_despliegue_espera_a_que_el_servicio_arranque(tmp_path: Path) -> None:
    """Un primer intento fallido no termina el despliegue: reintenta."""
    res, llamadas = _desplegar(tmp_path, salud_nuevo="3")
    assert res.returncode == 0, res.stdout + res.stderr
    assert "en el intento 4" in res.stdout
    assert llamadas.count(REINICIO) == 1
    assert ROLLBACK not in llamadas
    assert llamadas[-1] == PURGA


def test_despliegue_que_no_responde_vuelve_al_commit_anterior(tmp_path: Path) -> None:
    """El rollback se comprueba aunque el commit anterior no tenga el comprobador."""
    res, llamadas = _desplegar(tmp_path, salud_nuevo="99", salud_anterior="1")
    assert res.returncode == 1
    assert "ejecutado y verificado exitosamente" in res.stdout
    assert llamadas.count(REINICIO) == 2
    assert ROLLBACK in llamadas
    assert PURGA not in llamadas


def test_rollback_que_tampoco_responde_se_avisa(tmp_path: Path) -> None:
    res, _ = _desplegar(tmp_path, salud_nuevo="99", salud_anterior="99")
    assert res.returncode == 1
    assert "CRITICAL ERROR: El rollback" in res.stdout


@pytest.mark.parametrize("falla", ["importar", "sitio"])
def test_no_se_reinicia_si_falla_una_comprobacion_previa(tmp_path: Path, falla: str) -> None:
    res, llamadas = _desplegar(tmp_path, **{falla: "sí"})
    assert res.returncode == 1
    assert ROLLBACK in llamadas
    assert REINICIO not in llamadas


def test_la_configuracion_se_comprueba_antes_de_tocar_la_base(tmp_path: Path) -> None:
    """Sin una variable obligatoria: no migra, no reinicia y el código vuelve a la versión que está andando."""
    _, llamadas = _desplegar(tmp_path, importar="sí")
    assert not [llamada for llamada in llamadas if llamada.startswith("alembic")]
    assert ROLLBACK in llamadas
    assert REINICIO not in llamadas


def test_deploy_yml_defines_health_url_explicitly() -> None:
    """DEPLOY_HEALTH_URL debe estar activo en el env del step 'Deploy to VPS' (parseado como YAML)."""
    content = DEPLOY_YML.read_text(encoding="utf-8")

    assert _health_url_activa(content) == "http://127.0.0.1:8001/"


def test_health_url_en_comentario_no_cuenta() -> None:
    """Si la línea queda comentada, el test anterior tiene que fallar: el valor no está activo."""
    content = DEPLOY_YML.read_text(encoding="utf-8")
    comentado = content.replace(
        "DEPLOY_HEALTH_URL: http://127.0.0.1:8001/",
        "# DEPLOY_HEALTH_URL: http://127.0.0.1:8001/",
    )

    assert comentado != content, "el mutante no cambió el archivo"
    assert _health_url_activa(comentado) != "http://127.0.0.1:8001/"


def test_deploy_server_script_no_sudo_on_readonly_commands() -> None:
    """Verifica que no se use sudo en comandos de solo lectura y que is-active no requiera sudo."""
    script_path = REPO_ROOT / "scripts" / "deploy-server.sh"
    content = script_path.read_text(encoding="utf-8")

    # Prohibido usar sudo en comandos de solo lectura de systemctl
    readonly_commands = ["is-active", "status", "cat", "show", "is-failed", "is-enabled"]
    for cmd in readonly_commands:
        assert f"sudo systemctl {cmd}" not in content, f"Prohibido usar sudo con 'systemctl {cmd}'"

    # Verificar que is-active se invoque sin sudo y valide que el servicio esté activo
    assert "systemctl is-active" in content
    assert "sudo systemctl is-active" not in content
    assert 'if ! systemctl is-active "$DEPLOY_SERVICE_NAME"' in content

    # Verificar que los únicos usos ejecutables de sudo sean 'systemctl restart'
    for line_num, line in enumerate(content.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("echo"):
            continue
        if "sudo " in stripped:
            assert "sudo systemctl restart" in stripped, (
                f"Línea {line_num} contiene sudo no permitido: '{stripped}'. "
                "Solo se permite sudo para 'systemctl restart'."
            )


def _ci_pr_branches_activas(text: str) -> list[str] | None:
    """Ramas de `on.pull_request.branches` si están activas; None si no hay branches activo."""
    doc: dict[Any, Any] = _parse_yaml(text)
    on: Any = doc.get(True, doc.get("on"))
    if not isinstance(on, dict):
        return None
    pull_request: Any = cast(dict[str, Any], on).get("pull_request")
    if not isinstance(pull_request, dict):
        return None
    branches: Any = cast(dict[str, Any], pull_request).get("branches")
    if not isinstance(branches, list):
        return None
    return [str(rama) for rama in cast(list[Any], branches)]


def test_ci_pr_corre_en_pull_request_hacia_develop_y_main() -> None:
    """ci-pr.yml corre en PR hacia develop y main (CI-2, decisión 2026-11-27, datamaq#241)."""
    content = CI_PR_YML.read_text(encoding="utf-8")

    assert _ci_pr_branches_activas(content) == ["develop", "main"]


def test_branches_comentado_no_cuenta() -> None:
    """Si `branches` queda comentado, el test anterior tiene que fallar."""
    content = CI_PR_YML.read_text(encoding="utf-8")
    comentado = content.replace(
        "  pull_request:\n    branches: [develop, main]",
        "  pull_request:\n    # branches: [develop, main]",
    )

    assert comentado != content, "el mutante no cambió el archivo"
    assert _ci_pr_branches_activas(comentado) != ["develop", "main"]


def _quality_gate_runs_on(text: str) -> list[str] | None:
    """`runs-on` del job quality-gate si está activo; None si falta."""
    jobs: dict[str, Any] = cast(dict[str, Any], _parse_yaml(text).get("jobs", {}))
    job: Any = jobs.get("quality-gate", {})
    if not isinstance(job, dict):
        return None
    runs_on: Any = cast(dict[str, Any], job).get("runs-on")
    if not isinstance(runs_on, list):
        return None
    return [str(etiqueta) for etiqueta in cast(list[Any], runs_on)]


def test_quality_gate_corre_en_runner_de_github() -> None:
    """El job quality-gate corre en runners estándar de GitHub Actions (ubuntu-latest)."""
    content = CI_PR_YML.read_text(encoding="utf-8")

    assert _quality_gate_runs_on(content) == ["ubuntu-latest"]


def test_runs_on_comentado_no_cuenta() -> None:
    """Si `runs-on` queda comentado, el test anterior tiene que fallar."""
    content = CI_PR_YML.read_text(encoding="utf-8")
    comentado = content.replace(
        "    runs-on: [ubuntu-latest]",
        "    # runs-on: [ubuntu-latest]",
    )

    assert comentado != content, "el mutante no cambió el archivo"
    assert _quality_gate_runs_on(comentado) is None
