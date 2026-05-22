from __future__ import annotations

import logging
from typing import IO, TYPE_CHECKING, Any

from zensical_gen_files.editor import FilesEditor
from zensical_gen_files.nav import Nav

if TYPE_CHECKING:
    from os import PathLike

__version__ = "0.1.0"
__all__ = ["FilesEditor", "Nav", "open", "set_edit_path"]

log = logging.getLogger(f"zensical.plugins.{__name__}")


def open(
    name: str | PathLike[str],
    mode: str,
    buffering: int = -1,
    encoding: str | None = None,
    *args: Any,
    **kwargs: Any,
) -> IO[Any]:
    """Open a generated file in the current generated files editor."""
    return FilesEditor.current().open(
        name, mode, buffering, encoding, *args, **kwargs
    )


def set_edit_path(
    name: str | PathLike[str],
    edit_name: str | PathLike[str] | None,
) -> None:
    """Set the edit path for a generated file."""
    FilesEditor.current().set_edit_path(name, edit_name)


def __getattr__(name: str) -> Any:
    return getattr(FilesEditor.current(), name)
