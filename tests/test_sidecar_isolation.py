"""Tests for the sidecar isolation analysis statistical helpers.

Run with the analysis/ dir on PYTHONPATH:
    PYTHONPATH=src:. python -m unittest tests.test_sidecar_isolation
"""

from __future__ import annotations

import unittest

from analysis.sidecar_isolation import (
    BOOTSTRAP_SEED,
    bootstrap_mean_ci,
    sign_test_p_value,
)


class TestBootstrapMeanCI(unittest.TestCase):
    def test_deterministic_given_seed(self) -> None:
        vals = [10, 5, -2, 3, 0, -1, 7, 4, 12, -3]
        a = bootstrap_mean_ci(vals, iters=1000, seed=BOOTSTRAP_SEED)
        b = bootstrap_mean_ci(vals, iters=1000, seed=BOOTSTRAP_SEED)
        self.assertEqual(a.lo, b.lo)
        self.assertEqual(a.hi, b.hi)
        self.assertEqual(a.mean, b.mean)

    def test_mean_matches_sample_mean(self) -> None:
        vals = [5, 5, 5, 5, 5]
        ci = bootstrap_mean_ci(vals, iters=100, seed=1)
        self.assertEqual(ci.mean, 5.0)
        # Constant sample => CI is degenerate at the mean.
        self.assertEqual(ci.lo, 5.0)
        self.assertEqual(ci.hi, 5.0)

    def test_lo_below_hi(self) -> None:
        # Random-looking input: lo must be <= hi.
        vals = [-10, -5, 0, 5, 10, 15, -2, 3, 7, -1]
        ci = bootstrap_mean_ci(vals, iters=2000, seed=42)
        self.assertLessEqual(ci.lo, ci.hi)
        self.assertGreaterEqual(ci.mean, ci.lo)
        self.assertLessEqual(ci.mean, ci.hi)

    def test_empty_input_safe(self) -> None:
        ci = bootstrap_mean_ci([], iters=10, seed=1)
        self.assertEqual(ci.mean, 0.0)


class TestSignTest(unittest.TestCase):
    def test_all_positive_low_p(self) -> None:
        pos, neg, zero, p = sign_test_p_value([1, 2, 3, 4, 5])
        self.assertEqual(pos, 5)
        self.assertEqual(neg, 0)
        self.assertEqual(zero, 0)
        # P(>=5 successes in 5 trials | p=0.5) = 1/32; two-sided = 1/16 = 0.0625.
        self.assertAlmostEqual(p, 2 * (1 / 32), places=6)

    def test_all_zero_returns_one(self) -> None:
        pos, neg, zero, p = sign_test_p_value([0, 0, 0])
        self.assertEqual((pos, neg, zero), (0, 0, 3))
        self.assertEqual(p, 1.0)

    def test_balanced_high_p(self) -> None:
        # 3 positive, 3 negative => p should be close to 1 (clearly inconclusive).
        _, _, _, p = sign_test_p_value([1, 1, 1, -1, -1, -1])
        self.assertGreater(p, 0.5)

    def test_zeros_ignored(self) -> None:
        # 4 positive, 1 negative, 5 zero: same p-value as 4-vs-1 without zeros.
        _, _, _, p_with_zeros = sign_test_p_value([1, 1, 1, 1, -1, 0, 0, 0, 0, 0])
        _, _, _, p_without = sign_test_p_value([1, 1, 1, 1, -1])
        self.assertAlmostEqual(p_with_zeros, p_without, places=6)


if __name__ == "__main__":
    unittest.main()
