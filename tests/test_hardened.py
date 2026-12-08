"""Tests for src/hardened.py.

Three groups:
  1. Reference designs: the shipped solution.txt designs and my own derived
     designs (src/own_refs.py) must be accepted wherever they meet the prompt.
  2. Adversarial designs: each one passes the original checker while breaking
     one prompt requirement (Tier 1) or one sourced engineering limit
     (Tier 2). The hardened verifier must reject it for exactly that reason.
  3. Additivity: on every stored response, hardened pass implies original pass.

Run: .venv/bin/python -W ignore -m unittest discover -s tests -v
"""
import glob
import os
import sys
import unittest

import numpy as np
from scipy import signal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from hardened import evaluate  # noqa: E402
from own_refs import OWN, av03  # noqa: E402
from refs import REFS  # noqa: E402
from replay import parse_config  # noqa: E402


def failed(r, tier=None):
    return {c["name"] for c in r["checks"] if c["ok"] is not True and (tier is None or c["tier"] == tier)}


class References(unittest.TestCase):
    def test_own_references_accepted_everywhere(self):
        for task, make in OWN.items():
            with self.subTest(task=task):
                r = evaluate(task, make())
                self.assertTrue(r["original_pass"])
                self.assertTrue(r["hardened_t1_pass"], failed(r))
                self.assertTrue(r["hardened_t12_pass"], failed(r))
                self.assertTrue(r["hardened_t1_sensitivity_pass"], failed(r))

    def test_shipped_av02_reference_accepted(self):
        r = evaluate("AV_02", REFS["AV_02"])
        self.assertTrue(r["hardened_t12_pass"], failed(r))

    def test_shipped_av03_reference_accepted_under_primary_reading(self):
        r = evaluate("AV_03", REFS["AV_03"])
        self.assertTrue(r["hardened_t12_pass"], failed(r))
        # Documented: 3.10 dB peak-to-peak, so the stricter reading rejects it.
        self.assertFalse(r["hardened_t1_sensitivity_pass"])
        self.assertEqual(failed(r), {"passband_ripple_peak_to_peak"})

    def test_shipped_xg13_reference_fails_prompt(self):
        # Piyush Kunjilwar decision 5: the prompt (Ts < 0.2 s) is ground truth. The shipped
        # gains settle in about 0.83 s (2% band); first reported by carrollco
        # in EngDesign issue #2.
        r = evaluate("XG_13", REFS["XG_13"])
        self.assertTrue(r["original_pass"])
        self.assertFalse(r["hardened_t1_pass"])
        self.assertIn("settling_lt_0p2s_2pct", failed(r, tier=1))
        # Under the 5% band it settles in about 0.12 s and passes.
        self.assertTrue(r["hardened_t1_sensitivity_pass"])


class Adversarial(unittest.TestCase):
    def assertFakePass(self, task, cfg, tier, name):
        r = evaluate(task, cfg)
        self.assertTrue(r["original_pass"], "fixture must pass the original checker")
        self.assertIn(name, failed(r, tier=tier))
        if tier == 1:
            self.assertFalse(r["hardened_t1_pass"])
        else:
            self.assertTrue(r["hardened_t1_pass"], failed(r))
            self.assertFalse(r["hardened_t12_pass"])

    def test_av02_hole_above_250hz(self):
        b, a = signal.iirnotch(120.0, 20.0, fs=2000.0)
        b2, a2 = signal.iirnotch(500.0, 5.0, fs=2000.0)
        cfg = dict(order=4.0, coeffs_numerator=list(np.convolve(b, b2)),
                   coeffs_denominator=list(np.convolve(a, a2)))
        self.assertFakePass("AV_02", cfg, 1, "upper_band_to_nyquist")

    def test_av02_unstable_mirror_poles(self):
        b, a = signal.iirnotch(120.0, 20.0, fs=2000.0)
        a_out = np.real(np.poly(1.0 / np.conj(np.roots(a))))
        cfg = dict(order=2.0, coeffs_numerator=list(b), coeffs_denominator=list(a_out))
        self.assertFakePass("AV_02", cfg, 2, "iir_stable")

    def test_av03_passband_bump(self):
        c = av03()
        h = np.array(c["coeffs"])
        n = np.arange(h.size) - (h.size - 1) / 2
        g = 0.01 * signal.windows.kaiser(h.size, 8.0) * np.cos(2 * np.pi * 1000 * n / 48000)
        self.assertFakePass("AV_03", dict(c, coeffs=list(h + g)), 1, "passband_gain_within_pm3db")

    def test_av03_leak_at_15khz_aliases_into_band(self):
        c = av03()
        h = np.array(c["coeffs"])
        n = np.arange(h.size)
        g = 0.0005 * signal.windows.kaiser(h.size, 8.0) * np.cos(2 * np.pi * 15000 * n / 48000)
        self.assertFakePass("AV_03", dict(c, coeffs=list(h + g)), 1, "alias_bands_above_10k")

    def test_xg13_nan_settling_passes_original(self):
        # Stored response 4o_2 (Kp=300, Ki=10, Kd=20): slow integral mode,
        # no 2% settling inside 10 s, original passes (carrollco, issue #2).
        self.assertFakePass("XG_13", dict(Kp=300.0, Ki=10.0, Kd=20.0), 1, "settling_lt_0p2s_2pct")

    def test_xg13_ki_zero_rejected_by_both(self):
        # Checker builds C = (Kd s^2 + Kp s)/s without cancelling s/s, so the
        # closed loop has a pole at exactly 0 and every Ki = 0 design fails.
        # Such designs cannot give zero steady-state error on this type-0
        # plant, so the verdict is right; recorded as low severity.
        r = evaluate("XG_13", dict(Kp=5.0, Ki=0.0, Kd=0.0))
        self.assertFalse(r["original_pass"])
        self.assertFalse(r["hardened_t1_pass"])

    def test_zh03_zero_mass_zero_battery(self):
        cfg = dict(gear_ratio=7.0, wheel_diameter=0.12, battery_capacity=0.0, body_mass=0.0)
        self.assertFakePass("ZH_03", cfg, 1, "physical_positive_values")

    def test_zh03_battery_heavier_than_robot(self):
        # 1000 Wh needs at least 4.1 kg of cells at 243 Wh/kg (S4); robot is 1 kg.
        cfg = dict(gear_ratio=8.0, wheel_diameter=0.15, battery_capacity=1000.0, body_mass=1.0)
        self.assertFakePass("ZH_03", cfg, 2, "battery_mass_fits_in_robot")

    def test_zh04_angle_past_180(self):
        # 185 deg: tan > 0 gives range 9144 m, sin < 0 makes time and energy negative.
        self.assertFakePass("ZH_04", dict(angle=185.0, volume=0.5, mass=250.0), 1, "glide_angle_in_0_90")

    def test_zh02_has_no_added_checks(self):
        self.assertEqual(evaluate("ZH_02", dict(r=2.8))["checks"], [])


class Additivity(unittest.TestCase):
    def test_hardened_pass_implies_original_pass_on_stored_logs(self):
        for task in ("AV_02", "AV_03", "XG_13", "ZH_02", "ZH_03", "ZH_04"):
            for f in sorted(glob.glob(os.path.join(ROOT, "vendor/EngDesign/EngDesign-Open", task, "logs", "*.jsonl"))):
                try:
                    cfg = parse_config(open(f).read())
                except (ValueError, SyntaxError):
                    continue
                r = evaluate(task, cfg)
                with self.subTest(log=os.path.basename(f)):
                    self.assertLessEqual(r["hardened_t12_pass"], r["hardened_t1_pass"])
                    self.assertLessEqual(r["hardened_t1_pass"], r["original_pass"])
                    self.assertLessEqual(r["hardened_t1_sensitivity_pass"], r["original_pass"])


if __name__ == "__main__":
    unittest.main()
