"""Exemplos mínimos e determinísticos para o comparador de execuções."""
import unittest

import coala_eval


class Evaluation(unittest.TestCase):
    def test_pairs_and_cost(self):
        rows = list(coala_eval.demo())
        report = coala_eval.compare(rows, "v3", "v4")
        self.assertEqual(1, report["overall"]["rescues"])
        self.assertEqual(50, report["overall"]["gain_pp"])
        self.assertEqual(.24, report["overall"]["base"]["cost_per_solution"])
        self.assertEqual(report, coala_eval.compare(rows[::-1], "v3", "v4"))
        one = coala_eval.compare(rows[2:], "v3", "v4")
        self.assertIsNone(one["gain_pp_95pct_cluster_bootstrap"])
        self.assertIsNone(one["overall"]["base"]["cost_per_solution"])

    def test_invalid_runs(self):
        rows = list(coala_eval.demo())
        for bad in (rows[:-1], rows + rows[:1], rows + [dict(r, seed=2) for r in rows[:2]],
                    [dict(rows[0], cost=-1)] + rows[1:], [dict(rows[0], agent="x")] + rows[1:]):
            with self.assertRaises(ValueError):
                coala_eval.compare(bad, "v3", "v4")
