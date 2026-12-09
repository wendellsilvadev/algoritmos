import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from busca.algorithms import ALGORITHMS, prepare_pattern
from busca.corpus import DuplicateRepository, Registry, Repository, github_url, read_tracked_text
from busca.git import GitError, run_git
from busca.search import FileTotal, Occurrence, ReadWarning, RepositoryTotal, SearchTotal, search_corpus


class UrlTests(unittest.TestCase):
    def test_github_url(self):
        self.assertEqual(
            github_url("https://GITHUB.com/Org/demo.git/"),
            ("Org/demo", "https://github.com/Org/demo.git"),
        )
        for invalid in (
            "git@github.com:Org/demo.git", "https://other.com/Org/demo", "https://github.com/Org",
            "https://github.com/Org/demo/tree/main", "https://github.com/Org/../", "https://github.com/Org/demo?x=1",
        ):
            with self.subTest(url=invalid), self.assertRaises(ValueError):
                github_url(invalid)


@unittest.skipUnless(shutil.which("git"), "Git é necessário para os testes de integração")
class CorpusTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def make_repository(self, name, files):
        folder = self.root / name
        folder.mkdir()
        run_git("init", "--quiet", "--template=", cwd=folder)
        for relative, data in files.items():
            path = folder / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        run_git("add", "--", ".", cwd=folder)
        run_git("-c", "user.name=Testes", "-c", "user.email=testes@example.invalid",
                "commit", "--quiet", "-m", "Corpus de teste", cwd=folder)
        return Repository(f"org/{name}", f"https://github.com/org/{name}.git", folder)

    def test_search_aggregates_unicode_boundaries_and_ignored_files(self):
        first = self.make_repository("a", {
            "a_left.txt": b"ZZAB",
            "b_right.txt": b"AZZ",
            "c_end.txt": b"ZZAB",
            "dir/ação.txt": "𠀀é ABA ABA\r\n\nABA!\rúltima ABA\u2028𠀀ABA".encode("utf-8"),
            "empty.txt": b"",
            "binary.dat": b"ABA\0",
            "invalid.txt": b"ABA\xff",
            "missing.txt": b"ABA",
            "zz_tail.txt": b"ZZAB",
        })
        second = self.make_repository("b", {"first.txt": b"AZZ"})
        (first.folder / "ignored-by-git.txt").write_bytes(b"ABA")
        (first.folder / ".git" / "hidden.txt").write_bytes(b"ABA")
        (first.folder / "missing.txt").unlink()

        # Simula o checkout Windows de um link versionado, armazenado em arquivo regular.
        (first.folder / "link.txt").write_bytes(b"ABA")
        blob = run_git("hash-object", "-w", "link.txt", cwd=first.folder).decode("ascii").strip()
        run_git("update-index", "--add", "--cacheinfo", f"120000,{blob},link.txt", cwd=first.folder)

        expected = [
            Occurrence("org/a", "dir/ação.txt", 1, 4, "𠀀é ABA ABA"),
            Occurrence("org/a", "dir/ação.txt", 1, 8, "𠀀é ABA ABA"),
            Occurrence("org/a", "dir/ação.txt", 3, 1, "ABA!"),
            Occurrence("org/a", "dir/ação.txt", 4, 8, "última ABA"),
            Occurrence("org/a", "dir/ação.txt", 5, 2, "𠀀ABA"),
        ]
        for algorithm in ALGORITHMS:
            with self.subTest(algorithm=algorithm):
                events = list(search_corpus([first, second], prepare_pattern("ABA", algorithm)))
                self.assertEqual([event for event in events if isinstance(event, Occurrence)], expected)
                self.assertEqual([event for event in events if isinstance(event, FileTotal)], [
                    FileTotal("org/a", "dir/ação.txt", 5),
                ])
                self.assertEqual([event for event in events if isinstance(event, RepositoryTotal)], [
                    RepositoryTotal("org/a", 5, 6, 4), RepositoryTotal("org/b", 0, 1, 0),
                ])
                warnings = [event.source for event in events if isinstance(event, ReadWarning)]
                self.assertEqual(warnings, ["org/a:missing.txt"])
                total = events[-1]
                self.assertIsInstance(total, SearchTotal)
                self.assertEqual((total.occurrences, total.searched, total.ignored), (5, 7, 4))
                self.assertEqual(total.preprocessing_comparisons, 2 if algorithm == "kmp" else 0)

    def test_unavailable_repository_does_not_stop_other_results(self):
        good = self.make_repository("good", {"a.txt": b"ABA"})
        bad = Repository("org/bad", "https://github.com/org/bad.git", self.root / "missing")
        events = list(search_corpus([bad, good], prepare_pattern("ABA", "kmp")))
        self.assertIsInstance(events[0], ReadWarning)
        self.assertEqual(events[1], RepositoryTotal("org/bad", 0, 0, 0))
        self.assertEqual(events[2], Occurrence("org/good", "a.txt", 1, 1, "ABA"))
        self.assertEqual(events[-1], SearchTotal(1, 1, 0, 2, 3, 1))

    def test_never_follows_worktree_links(self):
        repository = self.make_repository("links", {"a.txt": b"x"})
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "a.txt").write_bytes(b"ABA")
        if os.name == "nt":
            junction = subprocess.run(
                ["cmd.exe", "/d", "/c", "mklink", "/J", "nested", r"..\outside"],
                cwd=repository.folder, capture_output=True,
            )
            if junction.returncode != 0:
                self.skipTest("Sistema não permite criar uma junção neste diretório.")
        else:
            (repository.folder / "nested").symlink_to(outside, target_is_directory=True)
            (repository.folder / "worktree-link.txt").symlink_to(outside / "a.txt")
            self.assertIsNone(read_tracked_text(repository, "worktree-link.txt", b"100644"))
        self.assertIsNone(read_tracked_text(repository, "nested/a.txt", b"100644"))

    def test_registry_preserves_data_and_cli_searches_offline(self):
        source = self.make_repository("demo", {"a.txt": b"ABABABA"})
        registry = Registry(self.root / "data")
        with patch("busca.corpus.clone_repository") as clone:
            clone.side_effect = lambda url, folder: run_git(
                "clone", "--quiet", "--template=", "--", str(source.folder), str(folder)
            )
            stored = registry.add(source.url)
            with self.assertRaises(DuplicateRepository):
                registry.add("https://github.com/ORG/DEMO.git/")
            clone.assert_called_once()
            clone.side_effect = GitError("Falha simulada.")
            with self.assertRaises(GitError):
                registry.add("https://github.com/org/another")

        self.assertEqual(Registry(registry.home).list(), [stored])
        self.assertEqual(list(registry.clones.iterdir()), [stored.folder])

        def cli(*args):
            return subprocess.run(
                [sys.executable, "-m", "busca", "--home", str(registry.home), *args],
                env={**os.environ, "GIT_ALLOW_PROTOCOL": ""}, capture_output=True, encoding="utf-8",
            )

        self.assertEqual(cli("list").stdout, "org/demo\thttps://github.com/org/demo.git\n")
        search = cli("search", "ABA", "--algorithm", "naive")
        self.assertEqual(search.returncode, 0, search.stderr)
        self.assertEqual(search.stdout.splitlines()[:4], [
            "org/demo:a.txt:1:1: ABABABA", "org/demo:a.txt:1:3: ABABABA", "org/demo:a.txt:1:5: ABABABA",
            "Total org/demo:a.txt: 3",
        ])
        self.assertIn("Total geral: 3", search.stdout)
        absent = cli("search", "ausente")
        self.assertEqual(absent.returncode, 0, absent.stderr)
        self.assertIn("Total geral: 0", absent.stdout)
        invalid = cli("search", "")
        self.assertEqual(invalid.returncode, 2)
        self.assertIn("O padrão não pode ser vazio.", invalid.stderr)
