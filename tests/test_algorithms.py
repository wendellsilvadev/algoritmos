import unittest

from busca.algorithms import ALGORITHMS, SearchComparisons, prepare_pattern


class AlgorithmTests(unittest.TestCase):
    def test_expected_positions(self):
        cases = (
            ("", "ABA", []),
            ("AB", "ABA", []),
            ("ABA", "ABA", [0]),
            ("banana", "a", [1, 3, 5]),
            ("ABABABA", "ABA", [0, 2, 4]),
            ("AAAAA", "AAA", [0, 1, 2]),
            ("AAAAAAAB", "AAAAB", [3]),
            ("ABABABABC", "ABABABC", [2]),
            ("ABABABA", "ABB", []),
            ("abc abc", "ABC", []),
            ("Eu já fui! já fui?", "já fui!", [3]),
            (".x+ - .x+", ".x+", [0, 6]),
            ("é e\u0301", "é", [0]),
        )
        for algorithm in ALGORITHMS:
            for text, pattern, expected in cases:
                with self.subTest(algorithm=algorithm, text=text, pattern=pattern):
                    query = prepare_pattern(pattern, algorithm)
                    self.assertEqual(list(query.find(text, SearchComparisons())), expected)

    def test_invalid_patterns(self):
        for algorithm in ALGORITHMS:
            for pattern in ("", "a\nb", "\r", "a\r\nb", "\u2028"):
                with self.subTest(algorithm=algorithm, pattern=pattern):
                    with self.assertRaises(ValueError):
                        prepare_pattern(pattern, algorithm)

    def test_prefix_table_and_exact_comparisons(self):
        kmp = prepare_pattern("AAAAB", "kmp")
        self.assertEqual(kmp.prefix, (0, 1, 2, 3, 0))
        self.assertEqual(kmp.preprocessing_comparisons, 7)
        naive = prepare_pattern("AAAAB", "naive")
        self.assertEqual(naive.preprocessing_comparisons, 0)
        for query, expected in ((kmp, 11), (naive, 20)):
            stats = SearchComparisons()
            self.assertEqual(list(query.find("AAAAAAAB", stats)), [3])
            self.assertEqual(stats.value, expected)

    def test_reusable_pattern_resets_state_and_accumulates_comparisons(self):
        for algorithm, expected in (("kmp", 10), ("naive", 8)):
            query = prepare_pattern("ABA", algorithm)
            stats = SearchComparisons()
            self.assertEqual(list(query.find("ZZAB", stats)), [])
            self.assertEqual(list(query.find("AZABA", stats)), [2])
            self.assertEqual(stats.value, expected)
