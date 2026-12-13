"""tests/test_deploy_server_script.py

Pruebas unitarias para scripts/deploy-server.sh y .github/workflows/deploy.yml.
Verifica:
1. Sintaxis de bash válida en scripts/deploy-server.sh.
2. Definición explícita de DEPLOY_HEALTH_URL en deploy.yml (parseando el YAML, no el texto).
3. Presencia de la comprobación previa de importación (src.infrastructure.fastapi.app) antes de systemctl restart.
4. Lógica de verificación de salud local (código HTTP y x-commit-sha) y detección de mismatch.

Decisión: decisions/2026-10-27_cd-health-check-robusto.md
Issue: datamaq-automation/datamaq#82
"""

import subprocess
from pathlib import Path
from typing import Any, cast

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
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


def test_deploy_yml_dispara_solo_con_workflow_dispatch() -> None:
    """Desde 2026-11-21 el deploy es manual: deploy.yml solo se dispara con workflow_dispatch."""
    content = DEPLOY_YML.read_text(encoding="utf-8")

    assert _triggers_activos(content) == {"workflow_dispatch"}


def test_push_comentado_no_cuenta_como_trigger() -> None:
    """Un push comentado no es trigger; un push activo sí, y el test de arriba lo rechazaría."""
    content = DEPLOY_YML.read_text(encoding="utf-8")
    base = "on:\n  workflow_dispatch:"
    assert base in content, "el bloque on: cambió; actualizar el mutante"
    comentado = content.replace(base, "on:\n  # push:\n  #   branches: [main]\n  workflow_dispatch:")
    activo = content.replace(base, "on:\n  push:\n    branches: [main]\n  workflow_dispatch:")

    assert _triggers_activos(comentado) == {"workflow_dispatch"}
    assert _triggers_activos(activo) != {"workflow_dispatch"}


def test_deploy_yml_guard_exige_ejecutar_desde_main() -> None:
    """El job deploy corta si no corre desde main, antes del step que toca SSH y el VPS."""
    assert _guard_main_activo(DEPLOY_YML.read_text(encoding="utf-8"))


def test_guard_comentado_no_cuenta() -> None:
    """Si el step del guard queda comentado, el test anterior tiene que fallar."""
    content = DEPLOY_YML.read_text(encoding="utf-8")
    comentado = _comentar_lineas(content, desde=GUARD_STEP, hasta="      - name: Checkout")

    assert comentado != content, "el mutante no cambió el archivo"
    assert not _guard_main_activo(comentado)


def test_deploy_server_script_contains_pre_restart_import_check() -> None:
    """Verifica que el script corte la ejecución si falla la importación antes del restart."""
    script_path = REPO_ROOT / "scripts" / "deploy-server.sh"
    content = script_path.read_text(encoding="utf-8")

    assert "import src.infrastructure.fastapi.app" in content
    assert "systemctl restart" in content
    # Asegurar que la importación ocurra antes del reinicio del servicio
    import_idx = content.find("import src.infrastructure.fastapi.app")
    restart_idx = content.find('sudo systemctl restart "$DEPLOY_SERVICE_NAME"')
    assert import_idx != -1
    assert restart_idx != -1
    assert import_idx < restart_idx, "La comprobación de importación debe preceder al reinicio"


def test_deploy_server_script_checks_x_commit_sha_and_removes_masked_000() -> None:
    """Verifica que se valide x-commit-sha y no exista el enmascaramiento '|| echo 000'."""
    script_path = REPO_ROOT / "scripts" / "deploy-server.sh"
    content = script_path.read_text(encoding="utf-8")

    assert '|| echo "000"' not in content
    assert "|| echo 000" not in content
    assert "x-commit-sha" in content
    assert "check_local_health" in content


def test_deploy_server_script_handles_verified_rollback() -> None:
    """Verifica que el rollback sea comprobado y reporte error explícito si falla."""
    script_path = REPO_ROOT / "scripts" / "deploy-server.sh"
    content = script_path.read_text(encoding="utf-8")

    assert "CRITICAL ERROR: El rollback" in content
    assert "ROLLBACK_OK" in content


def test_deploy_server_script_contains_browser_ua_smoke_test() -> None:
    """Verifica que la prueba de humo pública use User-Agent de navegador y compruebe x-robots-tag."""
    script_path = REPO_ROOT / "scripts" / "deploy-server.sh"
    content = script_path.read_text(encoding="utf-8")

    assert "Mozilla/5.0" in content
    assert "x-robots-tag" in content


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
    """El job quality-gate corre en el runner propio (decisión 2026-11-21, ci-en-runner-autoalojado)."""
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
