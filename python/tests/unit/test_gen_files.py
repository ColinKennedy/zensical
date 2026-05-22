from __future__ import annotations

from pathlib import Path

from zensical_gen_files import Nav

from zensical.config import parse_mkdocs_config


def test_gen_files_runs_scripts_into_docs_overlay(tmp_path: Path) -> None:
    docs_dir = tmp_path / "docs"
    scripts_dir = tmp_path / "scripts"
    docs_dir.mkdir()
    scripts_dir.mkdir()
    (docs_dir / "index.md").write_text("# Home\n", encoding="utf-8")
    (scripts_dir / "gen_pages.py").write_text(
        "import zensical_gen_files as gen_files\n"
        "\n"
        "with gen_files.open('reference/api.md', 'w') as fd:\n"
        "    print('# API', file=fd)\n"
        "gen_files.set_edit_path('reference/api.md', 'src/api.py')",
        encoding="utf-8",
    )
    config_file = tmp_path / "mkdocs.yml"
    config_file.write_text(
        "site_name: Example\n"
        "plugins:\n"
        "  - gen-files:\n"
        "      scripts:\n"
        "        - scripts/gen_pages.py",
        encoding="utf-8",
    )

    config = parse_mkdocs_config(str(config_file))

    generated_file = Path(config["gen_files_dir"]) / "reference" / "api.md"
    assert generated_file.read_text(encoding="utf-8") == "# API\n"
    assert config["gen_files_edit_paths"] == {"reference/api.md": "src/api.py"}
    assert (str(scripts_dir / "gen_pages.py"),) == tuple(
        path for path, _ in config["watched_files"]
    )


def test_nav_builds_literate_navigation() -> None:
    nav = Nav()
    nav["Reference", "API"] = "reference/api.md"
    nav["Reference", "CLI"] = "reference/cli.md"

    assert list(nav.build_literate_nav()) == [
        "* Reference\n",
        "    * [API](reference/api.md)\n",
        "    * [CLI](reference/cli.md)\n",
    ]
