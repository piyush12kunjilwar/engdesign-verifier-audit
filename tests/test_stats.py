import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from stats import cluster_bootstrap, fake_pass_share, pass_hat_k, pass_rate  # noqa: E402


def rows(spec):
    """spec: {task: [(orig, hard), ...]}"""
    return [dict(task=t, original_pass=o, hardened=h) for t, v in spec.items() for o, h in v]


class Stats(unittest.TestCase):
    def test_pass_rate_and_fake_share(self):
        r = rows({"A": [(1, 1), (1, 0), (0, 0)], "B": [(1, 0)]})
        self.assertAlmostEqual(pass_rate(r, "original_pass"), 0.75)
        self.assertAlmostEqual(pass_rate(r, "hardened"), 0.25)
        self.assertAlmostEqual(fake_pass_share(r, "hardened"), 2 / 3)

    def test_fake_share_nan_without_original_passes(self):
        self.assertTrue(fake_pass_share(rows({"A": [(0, 0)]}), "hardened") != fake_pass_share(rows({"A": [(0, 0)]}), "hardened"))

    def test_pass_hat_k(self):
        r = rows({"A": [(1, 1)] * 3 + [(0, 0)] * 2, "B": [(1, 1)] * 5})
        # A: C(3,2)/C(5,2) = 3/10; B: 1. Mean 0.65.
        self.assertAlmostEqual(pass_hat_k(r, "original_pass", 2), 0.65)
        self.assertAlmostEqual(pass_hat_k(r, "original_pass", 1), 0.8)

    def test_bootstrap_degenerate_and_ordered(self):
        r = rows({"A": [(1, 1)] * 4, "B": [(1, 1)] * 4})
        p, lo, hi, n = cluster_bootstrap(r, lambda x: pass_rate(x, "hardened"), B=200)
        self.assertEqual((p, lo, hi, n), (1.0, 1.0, 1.0, 0))
        r = rows({"A": [(1, 1)] * 4, "B": [(0, 0)] * 4, "C": [(1, 0), (0, 0)]})
        p, lo, hi, _ = cluster_bootstrap(r, lambda x: pass_rate(x, "original_pass"), B=2000, seed=1)
        self.assertLessEqual(lo, p)
        self.assertLessEqual(p, hi)
        self.assertGreater(hi - lo, 0.3)  # 3 tasks: wide by construction

    def test_bootstrap_is_seeded(self):
        r = rows({"A": [(1, 0), (0, 0)], "B": [(1, 1), (1, 0)]})
        f = lambda x: pass_rate(x, "original_pass")  # noqa: E731
        self.assertEqual(cluster_bootstrap(r, f, B=300, seed=7), cluster_bootstrap(r, f, B=300, seed=7))


if __name__ == "__main__":
    unittest.main()
