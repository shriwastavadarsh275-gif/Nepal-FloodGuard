"""Ground-motion estimate: Atkinson & Boore (2003), global subduction-INTERFACE model, PGA.

Why this model: Hough et al. (2016) found 2015 Gorkha mainshock PGA within 200 km consistent with it.
Coefficients/caps verified against the OpenQuake reference implementation (AtkinsonBoore2003SInter):
  log10 Y(cm/s^2) = c1 + c2*M + c3*h + c4*R - g*log10(R)      (rock site: no soil terms)
  R = sqrt(Rrup^2 + delta^2),  delta = 0.00724*10^(0.507*M),  g = 10^(1.2 - 0.18*M)
  M capped at 8.5, depth h capped at 100 km, total sigma = 0.23 (log10 units).
Calibrated for M 5-8.3. Output is a *median rock-site* estimate, not a measurement.
"""
import math

C1, C2, C3, C4 = 2.991, 0.03525, 0.00759, -0.00206
SIGMA_LOG10 = 0.23
CM_S2_PER_G = 981.0
M_MIN_CALIBRATED = 5.0


def pga_median_g(mag: float, depth_km: float, rrup_km: float) -> float:
    m = min(mag, 8.5)
    h = min(max(depth_km, 0.0), 100.0)
    delta = 0.00724 * 10 ** (0.507 * m)
    r = math.sqrt(rrup_km ** 2 + delta ** 2)
    g = 10 ** (1.2 - 0.18 * m)
    log_y = C1 + C2 * m + C3 * h + C4 * r - g * math.log10(r)
    return (10 ** log_y) / CM_S2_PER_G


def pga_plus_1sigma_g(median_g: float) -> float:
    return median_g * 10 ** SIGMA_LOG10
