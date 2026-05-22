from __future__ import annotations

import collections
import os
import pathlib
import shutil
from dataclasses import dataclass
from typing import IO, TYPE_CHECKING, Any, ClassVar

import yaml

if TYPE_CHECKING:
    from collections.abc import Iterable, MutableMapping


@dataclass
class Config:
    """Minimal build configuration needed by generated file scripts."""

    docs_dir: str
    site_dir: str
    use_directory_urls: bool


@dataclass
class File:
    """A source file tracked by the generated files editor."""

    src_uri: str
    src_dir: str
    dest_dir: str
    use_directory_urls: bool

    @property
    def name(self) -> str:
        return pathlib.PurePosixPath(self.src_uri).stem

    @property
    def abs_src_path(self) -> str:
        return os.path.join(self.src_dir, self.src_uri)


class Files(list[File]):
    """A small MkDocs-like collection of source files."""

    def get_file_from_path(self, path: str) -> File | None:
        path = pathlib.PurePath(path).as_posix()
        for file in self:
            if file.src_uri == path:
                return file
        return None


def file_sort_key(file: File) -> tuple[str, ...]:
    """Sort files like mkdocs-gen-files."""
    parts = pathlib.PurePosixPath(file.src_uri).parts
    return tuple(
        chr(file.name != "index" if i == len(parts) - 1 else 2) + part
        for i, part in enumerate(parts)
    )


class FilesEditor:
    """Edit generated files during a Zensical build."""

    config: Config
    directory: str
    edit_paths: MutableMapping[str, str | None]

    def open(
        self,
        name: str | os.PathLike[str],
        mode: str,
        buffering: int = -1,
        encoding: str | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> IO[Any]:
        path = self._get_file(os.fspath(name), new=_mode_writes(mode))
        if encoding is None and "b" not in mode:
            encoding = "utf-8"
        return open(path, mode, buffering, encoding, *args, **kwargs)

    def _get_file(self, name: str, *, new: bool = False) -> str:
        new_file = File(
            pathlib.PurePath(name).as_posix(),
            src_dir=self.directory,
            dest_dir=self.config.site_dir,
            use_directory_urls=self.config.use_directory_urls,
        )
        normname = pathlib.PurePath(name).as_posix()

        if new or normname not in self._files:
            os.makedirs(os.path.dirname(new_file.abs_src_path), exist_ok=True)
            self._files[normname] = new_file
            self.edit_paths.setdefault(normname, None)
            return new_file.abs_src_path

        file = self._files[normname]
        if file.abs_src_path != new_file.abs_src_path:
            os.makedirs(os.path.dirname(new_file.abs_src_path), exist_ok=True)
            self._files[normname] = new_file
            self.edit_paths.setdefault(normname, None)
            if os.path.exists(file.abs_src_path):
                shutil.copyfile(file.abs_src_path, new_file.abs_src_path)
            return new_file.abs_src_path

        return file.abs_src_path

    def set_edit_path(
        self,
        name: str | os.PathLike[str],
        edit_name: str | os.PathLike[str] | None,
    ) -> None:
        path = pathlib.PurePath(os.fspath(name)).as_posix()
        self.edit_paths[path] = (
            None if edit_name is None else os.fspath(edit_name)
        )

    def __init__(
        self,
        files: Iterable[File],
        config: Config,
        directory: str | None = None,
    ) -> None:
        self._files: MutableMapping[str, File] = collections.ChainMap(
            {}, {file.src_uri: file for file in files}
        )
        self.config = config
        self.directory = directory or config.docs_dir
        self.edit_paths = {}

    _current: ClassVar[FilesEditor | None] = None
    _default: ClassVar[FilesEditor | None] = None

    @classmethod
    def current(cls) -> FilesEditor:
        if cls._current:
            return cls._current
        if not cls._default:
            cls._default = FilesEditor([], _load_default_config())
        return cls._default

    def __enter__(self) -> FilesEditor:  # noqa: PYI034
        type(self)._current = self
        return self

    def __exit__(self, *exc: object) -> None:
        type(self)._current = None

    @property
    def files(self) -> Files:
        return Files(sorted(self._files.values(), key=file_sort_key))


def _mode_writes(mode: str) -> bool:
    return any(flag in mode for flag in ("w", "a", "x", "+"))


def _load_default_config() -> Config:
    path = pathlib.Path("mkdocs.yml")
    data = {}
    if path.exists():
        with path.open(encoding="utf-8") as file:
            data = yaml.safe_load(file) or {}
    docs_dir = os.fspath(data.get("docs_dir", "docs"))
    site_dir = os.fspath(data.get("site_dir", "site"))
    use_directory_urls = bool(data.get("use_directory_urls", True))
    return Config(docs_dir, site_dir, use_directory_urls)
