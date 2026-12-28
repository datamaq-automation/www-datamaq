"""tests/unit/test_template_conventions.py — Tests TDD de reglas del template."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import json
from pathlib import Path

from tests.test_architecture import (
    find_project_root,
    verify_arbol_canonico,
    verify_domain_isolation,
    verify_function_return_types,
    verify_no_absolute_external_paths_in_tests,
    verify_no_any_and_no_bare_collections,
    verify_ports_hygiene,
    verify_relative_path_headers,
)
from tests.test_clean_design import evaluate_baseline_ratchet, scan_clean_design


def test_required_template_config_files_exist() -> None:
    root = find_project_root()
    assert (root / "pyrightconfig.json").is_file()
    assert (root / ".vscode" / "settings.json").is_file()
    assert (root / "README.md").is_file()
    assert (root / "AGENTS.md").is_file()
    gitignore = (root / ".gitignore").read_text(encoding="utf-8")
    assert "!.vscode/settings.json" in gitignore


def test_domain_isolation_uses_strict_allowlist(tmp_path: Path) -> None:
    domain_dir = tmp_path / "src" / "domain" / "demo"
    domain_dir.mkdir(parents=True)
    (domain_dir / "entities.py").write_text(
        "# src/domain/demo/entities.py\nimport pandas\n",
        encoding="utf-8",
    )
    errors = verify_domain_isolation(tmp_path)
    assert any("pandas" in err for err in errors)


def test_ports_hygiene_accepts_port_suffix(tmp_path: Path) -> None:
    domain_dir = tmp_path / "src" / "domain" / "demo"
    domain_dir.mkdir(parents=True)
    (domain_dir / "ports.py").write_text(
        "# src/domain/demo/ports.py\n"
        "from abc import ABC, abstractmethod\n\n"
        "class MeterPort(ABC):\n"
        "    @abstractmethod\n"
        "    def read(self) -> int:\n"
        "        ...\n",
        encoding="utf-8",
    )
    assert verify_ports_hygiene(tmp_path) == []


def test_post_init_requires_return_type(tmp_path: Path) -> None:
    domain_dir = tmp_path / "src" / "domain" / "demo"
    domain_dir.mkdir(parents=True)
    (domain_dir / "entities.py").write_text(
        "# src/domain/demo/entities.py\n"
        "from dataclasses import dataclass\n\n"
        "@dataclass(frozen=True)\n"
        "class Item:\n"
        "    x: int\n"
        "    def __post_init__(self):\n"
        "        pass\n",
        encoding="utf-8",
    )
    errors = verify_function_return_types(tmp_path)
    assert any("__post_init__" in err for err in errors)


def test_no_any_and_bare_collections_in_src(tmp_path: Path) -> None:
    domain_dir = tmp_path / "src" / "domain" / "demo"
    domain_dir.mkdir(parents=True)
    (domain_dir / "entities.py").write_text(
        "# src/domain/demo/entities.py\n"
        "from typing import Any\n\n"
        "def f(items: list, raw: Any) -> dict:\n"
        "    return {}\n",
        encoding="utf-8",
    )
    errors = verify_no_any_and_no_bare_collections(tmp_path)
    assert len(errors) >= 3


def test_relative_path_headers_allows_shebang(tmp_path: Path) -> None:
    cli_dir = tmp_path / "src" / "infrastructure" / "cli"
    cli_dir.mkdir(parents=True)
    (cli_dir / "run.py").write_text(
        "#!/usr/bin/env python3\n# src/infrastructure/cli/run.py\n",
        encoding="utf-8",
    )
    assert verify_relative_path_headers(tmp_path) == []


def test_no_absolute_external_paths_in_tests(tmp_path: Path) -> None:
    tests_dir = tmp_path / "tests" / "unit"
    tests_dir.mkdir(parents=True)
    (tests_dir / "test_bad.py").write_text(
        "# tests/unit/test_bad.py\nPATH = '/home/alguien/secret'\n",
        encoding="utf-8",
    )
    errors = verify_no_absolute_external_paths_in_tests(tmp_path)
    assert any("/home/alguien" in err for err in errors)


def test_arbol_canonico_supports_cli_and_tech_infra(tmp_path: Path) -> None:
    for rel in (
        "src/infrastructure/cli/commands.py",
        "src/infrastructure/mqtt/client.py",
        "src/infrastructure/subprocess_runner/runner.py",
    ):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"# {rel}\n", encoding="utf-8")
    assert verify_arbol_canonico(tmp_path) == []


def test_clean_design_baseline_ratchet(tmp_path: Path) -> None:
    specs_dir = tmp_path / "specs"
    specs_dir.mkdir()
    (specs_dir / "diseno_baseline.json").write_text(
        json.dumps({"total_issues": 2}),
        encoding="utf-8",
    )
    assert evaluate_baseline_ratchet(tmp_path, total_issues=2) == []
    assert len(evaluate_baseline_ratchet(tmp_path, total_issues=3)) == 1


def test_clean_design_sigue_from_paquete_import_modulo(tmp_path: Path) -> None:
    """`from src.x import modulo` alcanza al módulo; uno que nadie importa sigue siendo huérfano."""
    for rel, texto in {
        "src/main.py": "from src.domain.demo import usado\n",
        "src/domain/demo/__init__.py": "",
        "src/domain/demo/usado.py": "A = 1\n",
        "src/domain/demo/huerfano.py": "A = 1\n",
    }.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(texto, encoding="utf-8")

    inalcanzables = {
        issue["file_path"] for issue in scan_clean_design(tmp_path)["issues"] if issue["code"] == "UNREACHABLE_FILE"
    }
    assert inalcanzables == {"src/domain/demo/huerfano.py"}
