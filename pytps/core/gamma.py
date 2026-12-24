"""Gamma comparison of two dose distributions (Low et al., Med Phys 1998;25:656-661).

For every reference point the evaluated dose is searched in a sphere around it; gamma is the smallest combined
distance  sqrt((dose difference / dose criterion)^2 + (distance / distance criterion)^2).  Gamma <= 1 passes.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage

CAP = 1.5                       # larger values are not searched and shown as 1.5


def gamma_index(evaluated, reference, spacing, points, dose_tol, dta, cap=CAP, step=None):
    """Gamma at the voxels points = (k, j, i) of the reference volume. Both volumes are on the same grid (Gy);
    spacing and dta in mm, dose_tol in Gy (global criterion). The evaluated dose is interpolated linearly."""
    ev = np.asarray(evaluated, np.float32)
    k, j, i = (np.asarray(q) for q in points)
    ref = np.asarray(reference, np.float32)[k, j, i]
    step = step or dta / 5
    n = int(np.ceil(cap * dta / step))
    r = step * np.arange(-n, n + 1)
    Z, Y, X = (q.ravel() for q in np.meshgrid(r, r, r, indexing="ij"))
    d2 = X ** 2 + Y ** 2 + Z ** 2
    order = np.argsort(d2, kind="stable")
    order = order[d2[order] <= (cap * dta) ** 2 + 1e-9]
    best = np.full(len(ref), cap ** 2, np.float32)
    act = np.arange(len(ref))
    last = -1.0
    for o in order:
        far = d2[o] / dta ** 2
        if far > last + 1e-9:                                # next shell: finished points cannot improve any more
            act = act[best[act] > far]; last = far
            if not len(act):
                break
        d = ndimage.map_coordinates(ev, [k[act] + Z[o] / spacing, j[act] + Y[o] / spacing, i[act] + X[o] / spacing],
                                    order=1, mode="nearest")
        best[act] = np.minimum(best[act], ((d - ref[act]) / dose_tol) ** 2 + far)
    return np.sqrt(best)


def gamma_plans(plan, reference, grid, percent=3.0, dta=3.0, threshold=10.0):
    """Compare two plans on the same dose grid. percent and threshold refer to the prescription of the plan.
    Returns the gamma value of every dose-grid point (NaN below the threshold) and a summary."""
    rx = plan.rx.dose
    sel = np.maximum(reference.dose, plan.dose) >= threshold / 100 * rx
    out = np.full(len(plan.dose), np.nan, np.float32)
    if sel.any():
        k, j, i = np.nonzero(grid.inside)
        out[sel] = gamma_index(grid.to_volume(plan.dose, extend=True), grid.to_volume(reference.dose, extend=True),
                               grid.spacing, (k[sel], j[sel], i[sel]), percent / 100 * rx, dta)
    g = out[sel]
    return out, {"points": int(sel.sum()), "pass": float(100 * (g <= 1).mean()) if len(g) else float("nan"),
                 "mean": float(g.mean()) if len(g) else float("nan"), "percent": percent, "dta": dta, "threshold": threshold}
