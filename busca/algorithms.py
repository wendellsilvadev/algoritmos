"""Busca literal sobre str, com posições em pontos de código Unicode."""

from collections.abc import Iterator
from dataclasses import dataclass

LINE_BREAKS = frozenset("\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029")
ALGORITHMS = ("kmp", "naive")


@dataclass
class SearchComparisons:
    value: int = 0


@dataclass(frozen=True)
class PreparedPattern:
    text: str
    prefix: tuple[int, ...] | None
    preprocessing_comparisons: int

    def find(self, text: str, comparisons: SearchComparisons) -> Iterator[int]:
        """Produz posições iniciais em ordem, inclusive nas sobreposições."""
        if len(text) < len(self.text):
            return
        if self.prefix is None:
            yield from _naive(text, self.text, comparisons)
        else:
            yield from _kmp(text, self.text, self.prefix, comparisons)


def prepare_pattern(pattern: str, algorithm: str) -> PreparedPattern:
    if not pattern:
        raise ValueError("O padrão não pode ser vazio.")
    if any(character in LINE_BREAKS for character in pattern):
        raise ValueError("O padrão não pode conter quebras de linha.")
    if algorithm == "naive":
        return PreparedPattern(pattern, None, 0)
    if algorithm != "kmp":
        raise ValueError(f"Algoritmo desconhecido: {algorithm}")

    prefix = [0] * len(pattern)
    matched = comparisons = 0
    for index in range(1, len(pattern)):
        while True:
            comparisons += 1
            if pattern[index] == pattern[matched]:
                matched += 1
                break
            if matched == 0:
                break
            matched = prefix[matched - 1]
        prefix[index] = matched
    return PreparedPattern(pattern, tuple(prefix), comparisons)


def _naive(text: str, pattern: str, comparisons: SearchComparisons) -> Iterator[int]:
    width = len(pattern)
    for start in range(len(text) - width + 1):
        for offset in range(width):
            comparisons.value += 1
            if text[start + offset] != pattern[offset]:
                break
        else:
            yield start


def _kmp(
    text: str, pattern: str, prefix: tuple[int, ...], comparisons: SearchComparisons
) -> Iterator[int]:
    width = len(pattern)
    matched = 0
    for index, character in enumerate(text):
        while True:
            comparisons.value += 1
            if character == pattern[matched]:
                matched += 1
                break
            if matched == 0:
                break
            matched = prefix[matched - 1]
        if matched == width:
            matched = prefix[width - 1]
            yield index - width + 1
