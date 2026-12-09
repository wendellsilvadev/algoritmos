"""Recria o corpus e compara os algoritmos sem medir tempos."""

import argparse
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from busca.algorithms import SearchComparisons, prepare_pattern
from busca.corpus import Repository, read_tracked_text, tracked_files
from busca.git import run_git

DEFAULT_OUTPUT = Path("output/experimentos")
MANIFEST = Path(__file__).with_name("corpus.json")


@dataclass(frozen=True)
class SourceFile:
    repository: str
    path: str
    text: str


def load_corpus(workdir: Path) -> tuple[list[list[SourceFile]], list[dict]]:
    groups = []
    metadata = []
    sources = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for index, source in enumerate(sources, start=1):
        identifier, url, commit = (source[key] for key in ("identifier", "url", "commit"))
        print(f"Preparando {identifier} @ {commit}", flush=True)
        folder = workdir / str(index)
        folder.mkdir()
        run_git("init", "--quiet", "--template=", cwd=folder)
        run_git("fetch", "--quiet", "--depth=1", "--no-tags", "--", url, commit, cwd=folder)
        run_git("checkout", "--quiet", "--detach", "FETCH_HEAD", cwd=folder)
        checked_out = run_git("rev-parse", "HEAD", cwd=folder).decode("ascii").strip()
        if checked_out != commit:
            raise RuntimeError(f"Commit diferente do especificado para {identifier}.")

        repository = Repository(identifier, url, folder)
        tracked = tracked_files(repository)
        files = []
        for path, mode in tracked.items():
            text = read_tracked_text(repository, path, mode)
            if text is not None:
                files.append(SourceFile(identifier, path, text))
        groups.append(files)
        metadata.append({
            **source,
            "files": len(files),
            "ignored": len(tracked) - len(files),
            "characters": sum(len(file.text) for file in files),
        })
    return groups, metadata


def measure(series: str, configuration: str, files: list[SourceFile], pattern: str) -> dict:
    naive = prepare_pattern(pattern, "naive")
    kmp = prepare_pattern(pattern, "kmp")
    naive_comparisons = SearchComparisons()
    kmp_comparisons = SearchComparisons()
    occurrences = 0
    for file in files:
        naive_positions = tuple(naive.find(file.text, naive_comparisons))
        kmp_positions = tuple(kmp.find(file.text, kmp_comparisons))
        if naive_positions != kmp_positions:
            raise RuntimeError(
                f"Posições divergentes em {file.repository}:{file.path} para {pattern!r}."
            )
        occurrences += len(kmp_positions)
    return {
        "series": series,
        "configuration": configuration,
        "pattern": pattern,
        "m": len(pattern),
        "characters": sum(len(file.text) for file in files),
        "files": len(files),
        "occurrences": occurrences,
        "naive_preprocessing": naive.preprocessing_comparisons,
        "naive_search": naive_comparisons.value,
        "kmp_preprocessing": kmp.preprocessing_comparisons,
        "kmp_search": kmp_comparisons.value,
    }


def run_experiments(groups: list[list[SourceFile]]) -> list[dict]:
    results = []
    corpus = []
    for number, group in enumerate(groups, start=1):
        corpus.extend(group)
        results.append(measure("N", f"N{number}", corpus, "import "))

    reference = "def convert_real_to_text("
    for index, length in enumerate((1, 4, len(reference)), start=1):
        results.append(measure("m", f"M{index}", corpus, reference[:length]))
    results.append(measure("extra", "A1", corpus, "__BUSCA_EXPERIMENTO_AUSENTE_42__"))
    return results


def write_csv(path: Path, records: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="diretório dos arquivos CSV")
    args = parser.parse_args()
    try:
        with TemporaryDirectory(prefix="busca-benchmark-") as directory:
            groups, metadata = load_corpus(Path(directory))
            results = run_experiments(groups)
        args.output.mkdir(parents=True, exist_ok=True)
        write_csv(args.output / "corpus.csv", metadata)
        write_csv(args.output / "comparacoes.csv", results)
    except (OSError, RuntimeError) as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1
    print(f"Posições idênticas nas {len(results)} configurações. CSVs em {args.output}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
