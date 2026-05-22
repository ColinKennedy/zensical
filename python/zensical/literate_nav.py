# Copyright (c) 2025-2026 Zensical and contributors

# SPDX-License-Identifier: MIT
# All contributions are certified under the DCO

from __future__ import annotations

import fnmatch
import os
import posixpath
import re
import urllib.parse
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any
from xml.etree import ElementTree

import markdown
from markdown.postprocessors import UnescapePostprocessor
from markdown.treeprocessors import Treeprocessor, UnescapeTreeprocessor

from zensical.config import ConfigurationError

if TYPE_CHECKING:
    from collections.abc import Iterator

try:
    _unescape = UnescapeTreeprocessor().unescape
except AttributeError:
    _unescape = UnescapePostprocessor().run  # type: ignore[attr-defined]

_LIST_TAGS = {"ul", "ol"}


class Wildcard:
    """A path pattern from a literate nav file."""

    trim_slash = False

    def __init__(self, root: str, path: str, *, fallback: bool = True) -> None:
        value = posixpath.normpath(posixpath.join(root, path).lstrip("/"))
        if path.endswith("/") and not self.trim_slash:
            value += "/"
        self.value = value
        self.fallback = path if fallback else None


class DirectoryWildcard(Wildcard):
    """A directory link that expands to a nested literate nav."""

    trim_slash = True


class MarkdownGlobber:
    """Glob documentation files with MkDocs-compatible path semantics."""

    def __init__(self, docs_dir: str) -> None:
        self.files: dict[PurePosixPath, bool] = {}
        self.dirs: dict[PurePosixPath, bool] = {}
        self.index_dirs: dict[PurePosixPath, PurePosixPath] = {}

        for root, _, files in os.walk(docs_dir):
            for file in sorted(files):
                if not file.endswith(".md"):
                    continue

                abs_path = os.path.join(root, file)
                rel_path = os.path.relpath(abs_path, docs_dir)
                src_path = rel_path.replace(os.sep, "/")
                path = PurePosixPath("/", src_path)
                self.files[path] = True

                tail, head = path.parent, path.name
                if path.stem == "index":
                    self.index_dirs[tail] = path
                while True:
                    self.dirs[tail] = True
                    if not head:
                        break
                    tail, head = tail.parent, tail.name

    def isdir(self, path: str) -> bool:
        return PurePosixPath("/", path) in self.dirs

    def glob(self, pattern: str) -> Iterator[str]:
        parts = PurePosixPath("/" + pattern).parts
        patterns = [re.compile(fnmatch.translate(part)) for part in parts]

        for collection in (self.files, self.dirs):
            for path in collection:
                if len(path.parts) != len(patterns):
                    continue

                pairs = zip(path.parts, patterns, strict=False)
                next(pairs)
                if all(pattern.match(part) for part, pattern in pairs):
                    yield str(path)[1:]

    def find_index(self, root: str) -> str | None:
        path = PurePosixPath("/", root)
        if path in self.index_dirs:
            return str(self.index_dirs[path])[1:]
        return None


class NavParser:
    """Parse SUMMARY.md files and expand them into regular nav data."""

    def __init__(
        self,
        docs_dir: str,
        *,
        nav_file: str = "SUMMARY.md",
        implicit_index: bool = False,
        markdown_config: dict[str, Any] | None = None,
    ) -> None:
        self.docs_dir = docs_dir
        self.nav_file = nav_file
        self.implicit_index = implicit_index
        self.markdown_config = markdown_config or {}
        self.globber = MarkdownGlobber(docs_dir)
        self.seen_items: set[str] = set()
        self.nav_files: set[str] = set()

    def markdown_to_nav(self, roots: tuple[str, ...] = (".",)) -> list:
        root = roots[0]
        nav_content = self._get_nav_for_dir(root)
        if nav_content is not None:
            nav = _extract_nav(self.markdown_config, nav_content)
            if nav is not None:
                self_path = posixpath.normpath(
                    posixpath.join(root, self.nav_file)
                )
                if not (
                    self.implicit_index
                    and self_path == self.globber.find_index(root)
                ):
                    self.seen_items.add(self_path)

                first_item: Wildcard | None = None
                if self.implicit_index and (
                    index := self.globber.find_index(root)
                ):
                    first_item = Wildcard(root, "/" + index, fallback=False)
                return self._resolve_wildcards(
                    self._list_to_nav(nav, root, first_item), roots
                )

        return self._resolve_wildcards(
            [Wildcard(root, "*", fallback=False)], roots
        )

    def resolve_yaml_nav(self, nav: list) -> list:
        if not isinstance(nav, list):
            return nav
        return self._resolve_wildcards(
            [self._resolve_yaml_item(item) for item in nav]
        )

    def _get_nav_for_dir(self, root: str) -> str | None:
        rel_path = posixpath.normpath(posixpath.join(root, self.nav_file))
        abs_path = os.path.join(self.docs_dir, *rel_path.split("/"))
        if not os.path.isfile(abs_path):
            return None

        self.nav_files.add(abs_path)
        with open(abs_path, encoding="utf-8-sig") as file:
            return file.read()

    def _list_to_nav(
        self,
        section: ElementTree.Element,
        root: str,
        first_item: Wildcard | str | None = None,
    ) -> list:
        result: list = []
        if first_item is not None:
            if isinstance(first_item, str):
                self.seen_items.add(first_item)
            result.append(first_item)

        for item in section:
            out_title = item.text
            out_item: Any = None
            error = ""
            children = _children_without_tail(item)

            try:
                child = next(children)
                if not out_title and child.tag == "a":
                    if link := child.get("href"):
                        out_item = self._resolve_string_item(root, link)
                        out_title = _unescape("".join(child.itertext()))
                    child = next(children)
                if child.tag in _LIST_TAGS:
                    out_item = self._list_to_nav(child, root, out_item)
                    child = next(children)
            except StopIteration:
                pass
            else:
                error = (
                    "Expected no more elements, "
                    f"but got {_short_xml(child)}."
                )

            if out_title is None:
                error = "Did not find any title specified."
            elif out_item is None:
                if "*" in out_title:
                    out_item = Wildcard(root, out_title)
                    out_title = None
                else:
                    error = (
                        "Did not find any item or section content specified."
                    )
            if error:
                raise ConfigurationError(
                    "Invalid literate navigation item: "
                    f"{error}\n\n{_short_xml(item)}"
                )

            if type(out_item) in {
                str,
                list,
                DirectoryWildcard,
            } and out_title is not None:
                result.append({out_title: out_item})
            else:
                result.append(out_item)

        return result

    def _resolve_string_item(self, root: str, link: str) -> Wildcard | str:
        parsed = urllib.parse.urlsplit(link)
        if parsed.scheme or parsed.netloc:
            return link

        abs_link = posixpath.normpath(posixpath.join(root, link))
        self.seen_items.add(abs_link)
        if link.endswith("/") and self.globber.isdir(abs_link):
            return DirectoryWildcard(root, link)
        return abs_link

    def _resolve_yaml_item(self, item: Any) -> Any:
        if isinstance(item, str) and "*" in item:
            return Wildcard("", item)
        if isinstance(item, dict):
            [(key, value)] = item.items()
            if isinstance(value, list):
                return {
                    key: [
                        self._resolve_yaml_item(child)
                        for child in value
                    ]
                }
            if isinstance(value, str):
                if "*" in value:
                    return {key: Wildcard("", value)}
                return {key: self._resolve_string_item("", value)}
        return item

    def _resolve_wildcards(
        self, nav: list, roots: tuple[str, ...] = (".",)
    ) -> list:
        for entry in nav:
            item = entry
            if isinstance(item, dict) and len(item) == 1:
                [(_, value)] = item.items()
                if isinstance(value, str):
                    item = value
            if isinstance(item, str):
                self.seen_items.add(item)

        resolved = []
        for entry in nav:
            if isinstance(entry, dict) and len(entry) == 1:
                [(key, value)] = entry.items()
                new_value = None
                if isinstance(value, list):
                    new_value = self._resolve_wildcards(value, roots)
                elif isinstance(value, DirectoryWildcard):
                    if value.value not in roots:
                        new_value = self.markdown_to_nav((value.value, *roots))
                    else:
                        new_value = value.fallback
                elif isinstance(value, Wildcard):
                    new_value = (
                        self._resolve_wildcards([value], roots)
                        or value.fallback
                    )
                else:
                    new_value = value
                if new_value:
                    resolved.append({key: new_value})
                continue

            if not isinstance(entry, Wildcard):
                resolved.append(entry)
                continue

            any_matches = False
            for item in self.globber.glob(entry.value.rstrip("/")):
                any_matches = True
                if item in self.seen_items:
                    continue
                if self.globber.isdir(item):
                    title = _path_to_title(posixpath.basename(item))
                    if subitems := self.markdown_to_nav((item, *roots)):
                        resolved.append({title: subitems})
                elif not entry.value.endswith("/"):
                    resolved.append({None: item})
                self.seen_items.add(item)

            if not any_matches and entry.fallback:
                resolved.append(entry.fallback)

        return resolved


def resolve_literate_nav(
    docs_dir: str,
    nav: list,
    *,
    nav_file: str = "SUMMARY.md",
    implicit_index: bool = False,
    markdown_config: dict[str, Any] | None = None,
) -> tuple[list, set[str]]:
    """Resolve literate navigation and return files that contributed to it."""
    parser = NavParser(
        docs_dir,
        nav_file=nav_file,
        implicit_index=implicit_index,
        markdown_config=markdown_config,
    )
    if not nav or parser._get_nav_for_dir(".") is not None:
        return parser.markdown_to_nav(), parser.nav_files
    return parser.resolve_yaml_nav(nav), parser.nav_files


def _extract_nav(
    markdown_config: dict[str, Any], markdown_content: str
) -> ElementTree.Element | None:
    md = markdown.Markdown(**markdown_config)
    md.inlinePatterns.deregister("html", strict=False)
    md.inlinePatterns.deregister("entity", strict=False)
    marker = _NavMarker(md)
    md.preprocessors.register(marker, "zensical_literate_nav", priority=25)
    finder = _NavFinder(md, marker)
    md.treeprocessors.register(finder, "zensical_literate_nav", priority=19)
    md.convert(markdown_content)
    return finder.nav


class _NavMarker(markdown.preprocessors.Preprocessor):
    placeholder: str | None = None

    def run(self, lines: list[str]) -> list[str]:
        for index, line in enumerate(lines):
            if line.strip() == "<!--nav-->":
                self.placeholder = self.md.htmlStash.store("")
                lines[index] = self.placeholder + "\n"
        return lines


class _NavFinder(Treeprocessor):
    def __init__(self, md: markdown.Markdown, marker: _NavMarker) -> None:
        super().__init__(md)
        self.marker = marker
        self.nav: ElementTree.Element | None = None

    def run(self, root: ElementTree.Element) -> None:
        if self.marker.placeholder is not None:
            elements = iter(root)
            elements = _drop_until_marker(elements, self.marker.placeholder)
        else:
            elements = reversed(root)

        for element in elements:
            if element.tag in _LIST_TAGS:
                self.nav = element
                return


def _drop_until_marker(
    elements: Iterator[ElementTree.Element], marker: str
) -> Iterator[ElementTree.Element]:
    for element in elements:
        if element.text == marker:
            break
    yield from elements


def _children_without_tail(
    element: ElementTree.Element,
) -> Iterator[ElementTree.Element]:
    for child in element:
        yield child
        if child.tail and child.tail.strip():
            raise ConfigurationError(
                "Invalid literate navigation item: "
                "Expected no text after "
                f"{_short_xml(child)}, got {child.tail!r}."
            )


def _short_xml(element: ElementTree.Element) -> str:
    copy = ElementTree.Element(element.tag, element.attrib)
    copy.text = element.text
    for child in element:
        summary = ElementTree.SubElement(copy, child.tag, child.attrib)
        summary.text = "[...]"
    return ElementTree.tostring(copy, encoding="unicode")


def _path_to_title(path: str) -> str:
    title = path.removesuffix(".md").replace("-", " ").replace("_", " ")
    first = title[:1]
    if title.lower() == title and first.isascii() and first.isalpha():
        return first.upper() + title[1:]
    return title
