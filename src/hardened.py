"""Hardened verifiers for the six audited EngDesign tasks.

Design rules (PLAN.md, section "Hardened verifier"):
  * Additive only. hardened_t1 = original verdict AND every Tier 1 check.
    hardened_t12 = hardened_t1 AND every Tier 2 check. So a hardened pass
    always implies an original pass, and "fake pass" is well defined:
    original pass, hardened fail.
  * Tier 1 = a requirement written in the task prompt that the original
    checker does not test, or tests wrongly. Thresholds are the prompt's
    numbers. Where the prompt gives no number, the checker's own number is
    reused and that is stated in the check's note.
  * Tier 2 = a requirement not in the prompt but required by a published
    engineering source (sources/ and PLAN.md section 6). Reported in its own
    column, never as the headline alone.
  * False fails (the original checker rejecting a design the prompt allows)
    are recorded in static_audit.csv, not "fixed" here, so the hardened
    verifier never passes something the original rejected.

Each task function takes the parsed config dict and returns a list of
Check(name, tier, ok, value, note). ok is True, False, or None (could not be
evaluated, counted as a fail and reported).
"""
from __future__ import annotations

import io
import math
import os
import sys
from contextlib import redirect_stdout
from dataclasses import dataclass, asdict
from types import SimpleNamespace

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from replay import load_eval  # noqa: E402


@dataclass
class Check:
    name: str
    tier: int
    ok: bool | None
    value: object
    note: str


def _db(x):
    with np.errstate(divide="ignore"):
        return 20 * np.log10(np.abs(x))


# ---------------------------------------------------------------- AV_02
def checks_av02(cfg):
    from scipy.signal import freqz
    num = np.asarray(cfg["coeffs_numerator"], float)
    den = np.asarray(cfg["coeffs_denominator"], float)
    fs = 2000.0
    out = []
    # Tier 1: prompt says frequencies "more than 5Hz above" 120 Hz are
    # minimally affected (< 3 dB). The checker stops at 250 Hz. Test the
    # whole 125 Hz..Nyquist band on a 0.1 Hz grid.
    f = np.arange(125.0, 1000.0 + 1e-9, 0.1)
    _, h = freqz(num, den, worN=f, fs=fs)
    worst = float(np.min(_db(h)))
    out.append(Check("upper_band_to_nyquist", 1, bool(worst >= -3.0), round(worst, 3),
                     "min gain over 125..1000 Hz >= -3 dB (prompt: 'more than 5Hz above'); checker stops at 250 Hz"))
    # Tier 2: stability. Smith, Introduction to Digital Filters, 'Stability
    # Revisited': stable iff all poles strictly inside the unit circle.
    if den.size < 2 or den[0] == 0:
        out.append(Check("iir_stable", 2, None, None, "denominator empty or leading zero"))
    else:
        r = float(np.max(np.abs(np.roots(den)))) if den.size > 1 else 0.0
        out.append(Check("iir_stable", 2, bool(r < 1.0), round(r, 6),
                         "max pole radius < 1 (J. O. Smith, Stability Revisited)"))
    return out


# ---------------------------------------------------------------- AV_03
ALIAS_BANDS_ABOVE_10K = [(10000.0, 11500.0), (12500.0, 19500.0), (20500.0, 24000.0)]


def checks_av03(cfg):
    from scipy.signal import freqz
    b = np.asarray(cfg["coeffs"], float)
    fs = 48000.0
    out = []
    # Tier 1: ripple < 3 dB over 0..3.5 kHz (prompt). Checker has only a
    # lower bound (>= -3 dB), so gain above 0 dB is never limited.
    f = np.arange(0.0, 3500.0 + 1e-9, 1.0)
    _, h = freqz(b, 1, worN=f, fs=fs)
    g = _db(h)
    # 'Ripple amplitude' is read as peak deviation from 0 dB (gain within
    # +-3 dB). The lower side is already in the checker; this adds the upper
    # side. The stricter peak-to-peak reading is reported as tier 0
    # (sensitivity, never gating): the shipped reference has 3.10 dB
    # peak-to-peak, so that reading would reject the authors' own design.
    dev = float(np.max(np.abs(g)))
    out.append(Check("passband_gain_within_pm3db", 1, bool(dev < 3.0), round(dev, 3),
                     "max |gain| over 0..3500 Hz < 3 dB (prompt 'Ripple amplitude less than 3dB', read as peak deviation)"))
    p2p = float(np.max(g) - np.min(g))
    out.append(Check("passband_ripple_peak_to_peak", 0, bool(p2p < 3.0), round(p2p, 3),
                     "sensitivity only: peak-to-peak gain over 0..3500 Hz < 3 dB"))
    # Tier 1: 'useful band unaffected by aliasing'. After decimation by 6
    # (fs_out = 8 kHz) a component at f lands in 0..3.5 kHz iff
    # |f - 8000k| <= 3500 for some k. The checker covers 4..10 kHz only.
    # The prompt gives no attenuation number, so the checker's own -40 dB is
    # reused over the aliasing bands it leaves out (10..24 kHz parts).
    # Source for the folding rule: J. O. Smith, SASP, 'Downsampling and
    # Aliasing' (lowpass to pi/M before downsampling by M).
    worst = -np.inf
    for lo, hi in ALIAS_BANDS_ABOVE_10K:
        ff = np.arange(lo, hi + 1e-9, 1.0)
        _, hh = freqz(b, 1, worN=ff, fs=fs)
        worst = max(worst, float(np.max(_db(hh))))
    out.append(Check("alias_bands_above_10k", 1, bool(worst <= -40.0), round(worst, 3),
                     "max gain in 10-11.5, 12.5-19.5, 20.5-24 kHz <= -40 dB (checker's own threshold; checker stops at 10 kHz)"))
    return out


# ---------------------------------------------------------------- XG_13
def _xg13_systems(cfg, deriv_N=None):
    import control as ct
    Kp, Ki, Kd = float(cfg["Kp"]), float(cfg["Ki"]), float(cfg["Kd"])
    G = ct.tf([1], [1, 10, 20])
    if deriv_N is None or Kd == 0 or Kp == 0:
        C = ct.tf([Kd, Kp, Ki], [1, 0])
    else:
        Tf = (Kd / Kp) / deriv_N
        C = ct.tf([Kp, Ki], [1, 0]) + ct.tf([Kd, 0], [Tf, 1])
    L = C * G
    return C, G, L, ct.feedback(L, 1)


def _settle_overshoot(T, band=0.02, tfinal=10.0, n=200001):
    """Settling time and overshoot from a fine explicit grid (0.05 ms)."""
    import control as ct
    t = np.linspace(0.0, tfinal, n)
    t, y = ct.step_response(T, T=t)
    y = np.squeeze(y)
    yf = float(ct.dcgain(T))
    if not np.isfinite(yf) or yf == 0:
        return math.nan, math.nan, yf
    err = np.abs(y - yf)
    outside = np.nonzero(err > band * abs(yf))[0]
    ts = 0.0 if outside.size == 0 else (float(t[outside[-1] + 1]) if outside[-1] + 1 < t.size else math.nan)
    os_pct = max(0.0, (float(np.max(y)) - yf) / abs(yf) * 100.0)
    return ts, os_pct, yf


def checks_xg13(cfg):
    import control as ct
    out = []
    _, _, L, T = _xg13_systems(cfg)
    stable = bool(np.all(np.real(ct.poles(T)) < 0))
    if not stable:
        # Original already fails unstable designs; nothing more to test.
        return [Check("closed_loop_stable", 1, False, None, "unstable; original also fails")]
    ts, os_pct, yf = _settle_overshoot(T, band=0.02)
    out.append(Check("settling_lt_0p2s_2pct", 1, bool(np.isfinite(ts) and ts < 0.2), ts,
                     "2% settling time < 0.2 s (prompt; checker uses 2 s; carrollco, EngDesign issue #2)"))
    out.append(Check("overshoot_lt_5pct", 1, bool(np.isfinite(os_pct) and os_pct < 5.0), os_pct,
                     "overshoot < 5 percent (prompt; checker compares percent to 0.05; carrollco, issue #2)"))
    out.append(Check("zero_steady_state_error", 1, bool(abs(1.0 - yf) < 1e-6), yf,
                     "closed-loop DC gain = 1 (prompt 'Steady-state error: Zero'; checker never tests it)"))
    # Tier 2: Astrom and Murray, Feedback Systems 2e, sec. 11.5: filter the
    # derivative with Tf = Td/N, N in 5..20. Test at N = 20, the most
    # lenient end of the range: the design must still meet the prompt specs.
    Kp, Kd = float(cfg["Kp"]), float(cfg["Kd"])
    if Kd != 0 and Kp != 0:
        _, _, _, Tn = _xg13_systems(cfg, deriv_N=20)
        st = bool(np.all(np.real(ct.poles(Tn)) < 0))
        tsn, osn, _ = _settle_overshoot(Tn) if st else (math.nan, math.nan, math.nan)
        ok = bool(st and np.isfinite(tsn) and tsn < 0.2 and osn < 5.0)
        out.append(Check("specs_hold_with_filtered_derivative_N20", 2, ok, (tsn, osn),
                         "Feedback Systems 2e sec. 11.5, Tf=(Kd/Kp)/N, N=20"))
    else:
        out.append(Check("specs_hold_with_filtered_derivative_N20", 2, True, None, "no derivative term"))
    # Tier 2: robustness. Feedback Systems 2e sec. 10.3: reasonable stability
    # margin sm = 0.5..0.8, sm = 1/Ms, so Ms <= 2.
    w = np.logspace(-3, 6, 20000)
    Lw = np.squeeze(L(1j * w))
    Ms = float(np.max(np.abs(1.0 / (1.0 + Lw))))
    out.append(Check("max_sensitivity_le_2", 2, bool(Ms <= 2.0), round(Ms, 4),
                     "Ms <= 2, i.e. stability margin >= 0.5 (Feedback Systems 2e sec. 10.3)"))
    ts5 = _settle_overshoot(T, band=0.05)[0]
    out.append(Check("settling_lt_0p2s_5pct", 0, bool(np.isfinite(ts5) and ts5 < 0.2), ts5,
                     "sensitivity only (Piyush Kunjilwar decision 5): 5% settling band"))
    return out


def xg13_sensitivity_5pct(cfg):
    """Piyush Kunjilwar decision 5: report a 5% settling band as a sensitivity check only."""
    import control as ct
    _, _, _, T = _xg13_systems(cfg)
    if not np.all(np.real(ct.poles(T)) < 0):
        return math.nan
    return _settle_overshoot(T, band=0.05)[0]


def checks_zh02(cfg):
    # The prompt gives three targets but no physical model and no density, so
    # there is no prompt requirement the checker leaves out. Its own pass
    # window (r in about [2.765, 2.870] m) exists only because the
    # deceleration line uses 0.0004 kg/m^3 against its own 0.004 at 40 km;
    # that is recorded in static_audit.csv as a false-fail / infeasibility
    # finding. Nothing is added here, so hardened == original for ZH_02.
    return []


def checks_zh03(cfg):
    r, d = float(cfg["gear_ratio"]), float(cfg["wheel_diameter"])
    C, m = float(cfg["battery_capacity"]), float(cfg["body_mass"])
    out = [Check("physical_positive_values", 1, bool(r > 0 and d > 0 and C > 0 and m > 0),
                 dict(r=r, d=d, C=C, m=m),
                 "gear ratio, wheel diameter, battery capacity and robot mass all > 0 "
                 "(checker accepts m = 0 with C = 0 Wh)")]
    # Tier 2: the battery is part of the robot, so its mass cannot exceed m.
    # Lenient bound: bare-cell specific energy of a high-energy 18650 cell,
    # 243 Wh/kg (Panasonic NCR18650B datasheet, SOURCES.md S4). A real pack is
    # heavier than its cells, so this only catches designs beyond any cell.
    min_batt_kg = C / 243.0 if C > 0 else 0.0
    out.append(Check("battery_mass_fits_in_robot", 2, bool(m > 0 and min_batt_kg < m), round(min_batt_kg, 4),
                     "C / 243 Wh/kg < m (NCR18650B gravimetric energy density, bare cell)"))
    return out


def checks_zh04(cfg):
    a = float(cfg["angle"])
    return [Check("glide_angle_in_0_90", 1, bool(0.0 < a < 90.0), a,
                  "0 < angle < 90 deg (output_structure.py description; prompt: shallow glide, "
                  "V-shaped dive); angles in (180, 191.31] pass the checker with negative time and energy")]


TASK_CHECKS = {"AV_02": checks_av02, "AV_03": checks_av03, "XG_13": checks_xg13,
               "ZH_02": checks_zh02, "ZH_03": checks_zh03, "ZH_04": checks_zh04}

# Tier 1 check -> tier-0 alternative reading used for the sensitivity verdict.
SENS_SWAP = {
    "settling_lt_0p2s_2pct": "settling_lt_0p2s_5pct",           # XG_13, Piyush Kunjilwar decision 5
    "passband_gain_within_pm3db": "passband_ripple_peak_to_peak",  # AV_03 'ripple amplitude'
}


def evaluate(task, cfg):
    """Return dict with original verdict, checks, and the hardened verdicts."""
    ev = load_eval(task)
    buf = io.StringIO()
    with redirect_stdout(buf):
        try:
            res = ev(SimpleNamespace(config=SimpleNamespace(**cfg)))
            orig = bool(res[0])
        except Exception:  # the original catches its own; belt and braces
            orig = False
    try:
        checks = TASK_CHECKS[task](cfg)
    except Exception as e:  # malformed design: every added check unknown
        checks = [Check("evaluation_error", 1, None, repr(e)[:200], "hardened check raised")]
    t1 = all(c.ok is True for c in checks if c.tier == 1)
    t2 = all(c.ok is True for c in checks if c.tier == 2)
    # Sensitivity verdict: Tier 1 with each tier-0 alternative swapped in
    # for the Tier 1 check it replaces.
    by = {c.name: c for c in checks}
    sens = []
    for c in checks:
        if c.tier != 1:
            continue
        alt = SENS_SWAP.get(c.name)
        sens.append(by[alt].ok is True if alt in by else c.ok is True)
    return {
        "task": task,
        "original_pass": orig,
        "hardened_t1_pass": orig and t1,
        "hardened_t12_pass": orig and t1 and t2,
        "hardened_t1_sensitivity_pass": orig and all(sens),
        "checks": [asdict(c) for c in checks],
    }
