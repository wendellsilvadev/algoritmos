"""Coordena a consulta e produz resultados independentes da interface."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from .algorithms import LINE_BREAKS, PreparedPattern, SearchComparisons
from .corpus import Repository, read_tracked_text, tracked_files
from .git import GitError


@dataclass(frozen=True)
class Occurrence:
    repository: str
    path: str
    line: int
    column: int
    content: str


@dataclass(frozen=True)
class FileTotal:
    repository: str
    path: str
    occurrences: int


@dataclass(frozen=True)
class RepositoryTotal:
    repository: str
    occurrences: int
    searched: int
    ignored: int


@dataclass(frozen=True)
class SearchTotal:
    occurrences: int
    searched: int
    ignored: int
    preprocessing_comparisons: int
    search_comparisons: int
    inaccessible_repositories: int


@dataclass(frozen=True)
class ReadWarning:
    source: str
    detail: str


def _line_spans(text: str) -> Iterator[tuple[int, int]]:
    start = 0
    while start < len(text):
        end = start
        while end < len(text) and text[end] not in LINE_BREAKS:
            end += 1
        yield start, end
        start = end + 1
        if start < len(text) and text[end] == "\r" and text[start] == "\n":
            start += 1


def _locate(text: str, positions: Iterator[int]) -> Iterator[tuple[int, int, str]]:
    lines = enumerate(_line_spans(text), start=1)
    line_number = line_start = line_end = 0
    content = ""
    for position in positions:
        if position >= line_end:
            while position >= line_end:
                line_number, (line_start, line_end) = next(lines)
            content = text[line_start:line_end]
        yield line_number, position - line_start + 1, content


def search_corpus(
    repositories: Iterable[Repository], query: PreparedPattern
) -> Iterator[Occurrence | FileTotal | RepositoryTotal | SearchTotal | ReadWarning]:
    total_searched = total_ignored = total_occurrences = inaccessible = 0
    comparisons = SearchComparisons()
    for repository in repositories:
        identifier = repository.identifier
        searched = ignored = occurrences = 0
        try:
            files = tracked_files(repository)
        except (GitError, OSError) as error:
            inaccessible += 1
            files = {}
            yield ReadWarning(identifier, f"Falha ao listar arquivos versionados. {error}")

        for path, mode in files.items():
            try:
                text = read_tracked_text(repository, path, mode)
            except OSError as error:
                text = None
                yield ReadWarning(f"{identifier}:{path}", str(error))
            if text is None:
                ignored += 1
                continue

            searched += 1
            matches = 0
            for line, column, content in _locate(text, query.find(text, comparisons)):
                matches += 1
                yield Occurrence(identifier, path, line, column, content)
            if matches:
                occurrences += matches
                yield FileTotal(identifier, path, matches)

        total_searched += searched
        total_ignored += ignored
        total_occurrences += occurrences
        yield RepositoryTotal(identifier, occurrences, searched, ignored)

    yield SearchTotal(
        total_occurrences, total_searched, total_ignored, query.preprocessing_comparisons,
        comparisons.value, inaccessible,
    )
