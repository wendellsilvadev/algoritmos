"""Cadastro local e seleção de arquivos a partir do índice do Git."""

from contextlib import closing
from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import sqlite3
import stat
from urllib.parse import urlsplit
from uuid import uuid4

from .git import GitError, clone_repository, run_git


@dataclass(frozen=True)
class Repository:
    identifier: str
    url: str
    folder: Path


class DuplicateRepository(ValueError):
    pass


def github_url(value: str) -> tuple[str, str]:
    url = urlsplit(value)
    parts = url.path.removeprefix("/").removesuffix("/").split("/")
    if (
        url.scheme != "https"
        or url.netloc.lower() != "github.com"
        or url.query
        or url.fragment
        or len(parts) != 2
    ):
        raise ValueError("Informe uma URL HTTPS do GitHub no formato proprietário/repositório.")
    owner, name = parts
    if name.lower().endswith(".git"):
        name = name[:-4]
    letters_and_digits = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    if (
        not owner or any(character not in letters_and_digits + "-" for character in owner)
        or name in {"", ".", ".."}
        or any(character not in letters_and_digits + "-_." for character in name)
    ):
        raise ValueError("Proprietário ou nome de repositório inválido.")
    identifier = f"{owner}/{name}"
    return identifier, f"https://github.com/{identifier}.git"


class Registry:
    def __init__(self, home: Path):
        self.home = home.expanduser().resolve()
        self.clones = self.home / "repos"
        self.clones.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS repositories (
                    key TEXT PRIMARY KEY,
                    identifier TEXT NOT NULL,
                    url TEXT NOT NULL,
                    folder TEXT NOT NULL UNIQUE
                )
            """)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.home / "registry.sqlite3")

    def list(self) -> list[Repository]:
        with closing(self._connect()) as connection:
            return [
                Repository(identifier, url, self.clones / folder)
                for identifier, url, folder in connection.execute(
                    "SELECT identifier, url, folder FROM repositories ORDER BY key"
                )
            ]

    def add(self, value: str) -> Repository:
        identifier, url = github_url(value)
        key = identifier.lower()
        duplicate = f"Repositório já cadastrado: {identifier}"
        with closing(self._connect()) as connection:
            if connection.execute("SELECT 1 FROM repositories WHERE key = ?", (key,)).fetchone():
                raise DuplicateRepository(duplicate)

        folder = self.clones / uuid4().hex
        folder.mkdir()
        try:
            clone_repository(url, folder)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise

        try:
            with closing(self._connect()) as connection, connection:
                connection.execute(
                    "INSERT INTO repositories VALUES (?, ?, ?, ?)",
                    (key, identifier, url, folder.name),
                )
        except sqlite3.Error as error:
            shutil.rmtree(folder, ignore_errors=True)
            if isinstance(error, sqlite3.IntegrityError):
                raise DuplicateRepository(duplicate) from error
            raise
        return Repository(identifier, url, folder)


def _is_link(metadata: os.stat_result) -> bool:
    attributes = getattr(metadata, "st_file_attributes", 0)
    return stat.S_ISLNK(metadata.st_mode) or bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def tracked_files(repository: Repository) -> dict[str, bytes]:
    root = repository.folder.lstat()
    if _is_link(root) or not stat.S_ISDIR(root.st_mode):
        raise GitError("A cópia local precisa ser um diretório regular.")
    # Exige o .git desta cópia. Se ele sumir, o Git não pode usar um índice de um diretório pai.
    git_dir = (repository.folder / ".git").lstat()
    if _is_link(git_dir) or not stat.S_ISDIR(git_dir.st_mode):
        raise GitError("Diretório .git da cópia local inválido.")
    entries = run_git("--git-dir=.git", "ls-files", "--stage", "-z", cwd=repository.folder)
    files = {}
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.split(b"\t", 1)
        mode, _, stage = metadata.split()
        relative = os.fsdecode(path)
        if stage == b"0":
            files[relative] = mode
        else:
            files.setdefault(relative, b"")
    return files


def read_tracked_text(repository: Repository, relative: str, mode: bytes) -> str | None:
    if mode not in {b"100644", b"100755"}:
        return None
    parts = relative.split("/")
    if any(part.lower() in {"", ".", "..", ".git"} for part in parts):
        return None
    if os.name == "nt" and any("\\" in part or ":" in part or part != part.rstrip(" .") for part in parts):
        return None

    path = repository.folder
    for index, part in enumerate(parts):
        path = path / part
        metadata = path.lstat()
        if _is_link(metadata):
            return None
        is_expected_type = stat.S_ISREG if index == len(parts) - 1 else stat.S_ISDIR
        if not is_expected_type(metadata.st_mode):
            return None

    data = path.read_bytes()
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None
