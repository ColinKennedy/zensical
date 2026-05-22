# Copyright (c) 2025-2026 Zensical and contributors

# SPDX-License-Identifier: MIT
# All contributions are certified under the DCO

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from zensical import config

if TYPE_CHECKING:
    from pathlib import Path


def write(path: Path, content: str = "# Page\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def parsed_nav(
    root: Path, plugins: list[Any] | None = None, nav: list[Any] | None = None
) -> list:
    result = config._apply_defaults(
        {
            "site_name": "Test",
            "plugins": plugins or ["literate-nav"],
            "nav": nav or [],
        },
        str(root / "zensical.toml"),
    )
    return result["nav"]


def page(title: str | None, url: str) -> dict:
    return {
        "title": title,
        "url": url,
        "canonical_url": None,
        "meta": None,
        "children": [],
        "is_index": url in ("index.md", "README.md"),
        "active": False,
    }


def section(title: str, children: list) -> dict:
    return {
        "title": title,
        "url": None,
        "canonical_url": None,
        "meta": None,
        "children": children,
        "is_index": False,
        "active": False,
    }


def test_reads_summary_markdown_list(tmp_path: Path) -> None:
    write(tmp_path / "docs" / "index.md")
    write(tmp_path / "docs" / "guide.md")
    write(
        tmp_path / "docs" / "SUMMARY.md",
        """
# Docs

* [Home](index.md)
* [Guide](guide.md)
""",
    )

    assert parsed_nav(tmp_path) == [
        page("Home", "index.md"),
        page("Guide", "guide.md"),
    ]


def test_expands_nested_directory_summary(tmp_path: Path) -> None:
    write(tmp_path / "docs" / "index.md")
    write(tmp_path / "docs" / "guide" / "intro.md")
    write(tmp_path / "docs" / "guide" / "advanced.md")
    write(
        tmp_path / "docs" / "SUMMARY.md",
        """
* [Home](index.md)
* [Guide](guide/)
""",
    )
    write(
        tmp_path / "docs" / "guide" / "SUMMARY.md",
        """
* [Intro](intro.md)
* [Advanced](advanced.md)
""",
    )

    assert parsed_nav(tmp_path) == [
        page("Home", "index.md"),
        section(
            "Guide",
            [
                page("Intro", "guide/intro.md"),
                page("Advanced", "guide/advanced.md"),
            ],
        ),
    ]


def test_expands_wildcards_without_repeating_explicit_items(
    tmp_path: Path,
) -> None:
    write(tmp_path / "docs" / "index.md")
    write(tmp_path / "docs" / "alpha.md")
    write(tmp_path / "docs" / "beta.md")
    write(
        tmp_path / "docs" / "SUMMARY.md",
        """
* [Home](index.md)
* [Beta](beta.md)
* *.md
""",
    )

    assert parsed_nav(tmp_path) == [
        page("Home", "index.md"),
        page("Beta", "beta.md"),
        page(None, "alpha.md"),
    ]


def test_resolves_directory_in_config_nav(tmp_path: Path) -> None:
    write(tmp_path / "docs" / "index.md")
    write(tmp_path / "docs" / "guide" / "intro.md")
    write(
        tmp_path / "docs" / "guide" / "SUMMARY.md",
        """
* [Intro](intro.md)
""",
    )

    assert parsed_nav(
        tmp_path,
        nav=[{"Home": "index.md"}, {"Guide": "guide/"}],
    ) == [
        page("Home", "index.md"),
        section("Guide", [page("Intro", "guide/intro.md")]),
    ]
