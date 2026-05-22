from __future__ import annotations

import logging
from typing import Any

from zensical_gen_files.editor import FilesEditor
from zensical_gen_files.nav import Nav

__version__ = "0.1.0"
__all__ = ["FilesEditor", "Nav"]

log = logging.getLogger(f"zensical.plugins.{__name__}")


def __getattr__(name: str) -> Any:
    return getattr(FilesEditor.current(), name)
