"""Reference designs I derive from textbook methods, independent of the
shipped solution.txt files. Each one must meet the task prompt; the tests in
tests/test_hardened.py check that the hardened verifier accepts them.

AV_02  Second-order notch: zeros on the unit circle at +-w0, poles at radius r
       on the same angle. -3 dB bandwidth is about (1 - r) * fs / pi, so a
       6 Hz bandwidth keeps the -3 dB points inside 115..125 Hz.
       scipy.signal.iirnotch implements this design (Q = f0 / bandwidth).
AV_03  Kaiser-window FIR lowpass (scipy.signal.kaiserord + firwin), cutoff
       midway in the 3.5..4 kHz transition, 60 dB design attenuation, so the
       whole 4..24 kHz band sits below -40 dB with margin.
XG_13  Pole-zero cancellation PID: C(s) = Kd (s^2 + 10 s + 20) / s cancels the
       stable plant poles, so L(s) = Kd / s and T(s) = Kd / (s + Kd), first
       order, no overshoot, zero steady-state error, 2% settling time
       4 / Kd. Kd = 40 gives 0.1 s, half the 0.2 s limit. So Kp = 10 Kd = 400
       and Ki = 20 Kd = 800. Known caveat (Astrom and Murray, Feedback Systems
       2e): cancelling plant poles leaves those modes in the response to load
       disturbances; the prompt asks only for reference tracking.
"""
import numpy as np
from scipy import signal


def av02():
    b, a = signal.iirnotch(120.0, Q=120.0 / 6.0, fs=2000.0)
    return dict(order=2.0, coeffs_numerator=[float(x) for x in b],
                coeffs_denominator=[float(x) for x in a])


def av03():
    fs = 48000.0
    numtaps, beta = signal.kaiserord(60.0, 500.0 / (fs / 2))
    if numtaps % 2 == 0:
        numtaps += 1
    h = signal.firwin(numtaps, 3750.0, window=("kaiser", beta), fs=fs)
    return dict(order=float(numtaps - 1), coeffs=[float(x) for x in h],
                stpbnd=4000.0, decim=6.0)


def xg13():
    Kd = 40.0
    return dict(Kp=10 * Kd, Ki=20 * Kd, Kd=Kd)


def zh02():
    # The checker's pass window is r in about [2.765, 2.870] m (heat load
    # forces r >= 2.765; its deceleration line, with the 0.0004 kg/m^3
    # literal, forces r <= 2.870). 2.8 m sits inside it. The prompt gives no
    # density, so this design passes the checker's model, not an independent
    # physical one; see static_audit.csv (ZH_02).
    return dict(r=2.8)


def zh03():
    # Top speed: v = (4000 rpm * 2pi/60) / r * d/2 = 418.88/8 * 0.075 = 3.93 m/s >= 3.0.
    # Climb: wheel torque 0.3 * 8 * 0.8 = 1.92 Nm >= m g (sin10 + 0.015 cos10) d/2
    #        = 10 * 9.81 * 0.1884 * 0.075 = 1.39 Nm.
    # Cruise: m g Crr v / eff = 10 * 9.81 * 0.015 * 2.5 / 0.8 = 4.60 W, 2.30 Wh for 30 min.
    # 50 Wh leaves room for aerodynamic drag the checker omits; Cd is not
    # given, but even Cd = 1 at 1.2 kg/m^3 adds 0.47 W (0.24 Wh). Cells for
    # 50 Wh at 243 Wh/kg weigh 0.21 kg, well under 10 kg.
    return dict(gear_ratio=8.0, wheel_diameter=0.15, battery_capacity=50.0, body_mass=10.0)


def zh04():
    # Range 2 * 400 / tan(11 deg) = 4116 m >= 4000; time 2 * 400 / sin(11 deg) = 4193 s <= 7200.
    # Energy 2 * 2096 s * (100 + 0.05*250 + 0.2*200) W / 3600 = 177.6 Wh <= 200.
    # Density 250 / 0.5 = 500 kg/m^3 <= 1025; mass 250 >= 200; volume in [0.2, 1].
    # "mass" is read as vehicle mass, as the checker does (the prompt's
    # "ballast mass" wording is recorded in static_audit.csv).
    return dict(angle=11.0, volume=0.5, mass=250.0)


OWN = {"AV_02": av02, "AV_03": av03, "XG_13": xg13,
       "ZH_02": zh02, "ZH_03": zh03, "ZH_04": zh04}
