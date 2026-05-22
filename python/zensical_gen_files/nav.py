from __future__ import annotations

import dataclasses
import os
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


class Nav:
    """A helper for building literate navigation files."""

    def __init__(self) -> None:
        self._data: dict[str | None, Any] = {}

    def __setitem__(self, keys: str | tuple[str, ...], value: str) -> None:
        if isinstance(keys, str):
            keys = (keys,)
        cur: dict[str | None, Any] = self._data
        for key in keys:
            if not isinstance(key, str):
                raise TypeError(
                    "The navigation path must consist of strings, "
                    f"but got a {type(key)}"
                )
            if not key:
                raise ValueError(
                    "The navigation name parts must not be empty "
                    f"(got {keys!r})"
                )
            cur = cur.setdefault(key, {})
        cur[None] = os.fspath(value)

    def items(self) -> Iterable[Item]:
        if None in self._data:
            yield self.Item(level=0, title="", filename=self._data[None])
        yield from self._items(self._data, 0)

    @classmethod
    def _items(cls, data: Mapping, level: int) -> Iterable[Item]:
        for key, value in data.items():
            if key is not None:
                yield cls.Item(
                    level=level, title=key, filename=value.get(None)
                )
                yield from cls._items(value, level + 1)

    _markdown_escape_chars = tuple("!#()*+-[\\]_`{}")

    def build_literate_nav(self, indentation: int | str = "") -> Iterable[str]:
        if isinstance(indentation, int):
            indentation = " " * indentation
        for item in self.items():
            line = item.title
            if line.startswith(self._markdown_escape_chars):
                line = "\\" + line
            if item.filename is not None:
                line = f"[{line}]({item.filename})"
            yield indentation + "    " * item.level + "* " + line + "\n"

    @dataclasses.dataclass
    class Item:
        """A flattened navigation item."""

        level: int
        title: str
        filename: str | None


Item = Nav.Item
