"""Interface de linha de comando. Execute com python -m busca."""

import argparse
import io
import os
from pathlib import Path
import sqlite3
import sys

from .algorithms import ALGORITHMS, PreparedPattern, prepare_pattern
from .corpus import Registry
from .git import GitError
from .search import FileTotal, Occurrence, ReadWarning, RepositoryTotal, SearchTotal, search_corpus


DISPLAY_CONTROLS = {
    code: repr(chr(code))[1:-1] for code in (*range(32), *range(127, 160)) if code != 9
}


def _print_search(registry: Registry, query: PreparedPattern) -> int:
    for result in search_corpus(registry.list(), query):
        if isinstance(result, Occurrence):
            print(
                f"{result.repository}:{result.path.translate(DISPLAY_CONTROLS)}:"
                f"{result.line}:{result.column}: {result.content.translate(DISPLAY_CONTROLS)}"
            )
        elif isinstance(result, FileTotal):
            print(f"Total {result.repository}:{result.path.translate(DISPLAY_CONTROLS)}: {result.occurrences}")
        elif isinstance(result, RepositoryTotal):
            print(
                f"Total {result.repository}: {result.occurrences} "
                f"({result.searched} pesquisados, {result.ignored} ignorados)"
            )
        elif isinstance(result, ReadWarning):
            source = result.source.translate(DISPLAY_CONTROLS)
            detail = result.detail.translate(DISPLAY_CONTROLS)
            print(f"Aviso [{source}]: {detail}", file=sys.stderr)
        elif isinstance(result, SearchTotal):
            print(f"Total geral: {result.occurrences}")
            print(f"Arquivos pesquisados: {result.searched}")
            print(f"Arquivos ignorados: {result.ignored}")
            print(f"Comparações no pré-processamento: {result.preprocessing_comparisons}")
            print(f"Comparações na busca: {result.search_comparisons}")
            if result.inaccessible_repositories:
                print(f"Repositórios indisponíveis: {result.inaccessible_repositories}")
                return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="busca", description="Busca literal em cópias locais do GitHub.")
    default_home = Path(os.environ.get("BUSCA_HOME") or Path.home() / ".busca-github")
    parser.add_argument("--home", type=Path, default=default_home, help="diretório do cadastro e das cópias")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="cadastra e clona um repositório público")
    add.add_argument("url", help="URL HTTPS do GitHub")
    commands.add_parser("list", help="lista os repositórios cadastrados")
    search = commands.add_parser("search", help="localiza ocorrências no corpus local")
    search.add_argument("pattern", help="padrão literal, sensível a maiúsculas e minúsculas")
    search.add_argument("--algorithm", choices=ALGORITHMS, default="kmp")
    args = parser.parse_args(argv)

    if args.command == "search":
        try:
            query = prepare_pattern(args.pattern, args.algorithm)
        except ValueError as error:
            parser.error(str(error))

    try:
        registry = Registry(args.home)
        if args.command == "add":
            repository = registry.add(args.url)
            print(f"Cadastrado: {repository.identifier}")
        elif args.command == "list":
            repositories = registry.list()
            if not repositories:
                print("Nenhum repositório cadastrado.")
            for repository in repositories:
                print(f"{repository.identifier}\t{repository.url}")
        else:
            return _print_search(registry, query)
    except (ValueError, GitError, OSError, sqlite3.Error) as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    raise SystemExit(main())
