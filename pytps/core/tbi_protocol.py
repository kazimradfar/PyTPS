"""VMAT-TBI plan following the thesis protocol (proposal and thesis draft, Chapter 3), without the user interface.

Requirements taken from the documents (values marked [TBC] there are starting values to be confirmed):
* Phantom supine, head first, whole-body CT.
* Structures: BODY; Lungs (right + left); PTV = BODY contracted by 3 mm, excluding the lungs; Lungs_opt = lungs
  contracted by 2 mm (ribs and chest wall keep their dose); one PTV sub-volume per isocentre along the body axis;
  junction control structures = bands of PTV in the overlap regions.
* Beams: three isocentres along the body axis with the same lateral and vertical coordinates (only longitudinal
  couch shifts), each at the centre of its PTV sub-volume; two full arcs per isocentre (CW and CCW), 6 MV; jaws
  cover the sub-volume and the overlap region; field length at most 40 cm; neighbouring fields overlap by up to
  2.0 cm; all arcs optimised together.
* Prescription 12 Gy in 6 fractions of 2 Gy; mean dose rate 250 MU/min.
* Cost functions (Table 3.4): PTV target penalty 12 Gy (95 %), PTV quadratic overdose 13.2 Gy (RMS 0.3 Gy),
  sub-PTVs target penalty 12 Gy, Lungs_opt parallel 8 Gy / 25 % [TBC], Lungs_opt quadratic overdose 10 Gy,
  BODY maximum 13.5 Gy [TBC], junction structures quadratic overdose 12.6 Gy [TBC].
* Objectives (Table 3.5): PTV V90% (>= 10.8 Gy) >= 95 %; dose within +-10 % of the prescription along the body
  axis; mean lung dose <= 10 Gy; D2% and D98% reported (D2% < 110 % and D98% > 90 % as examples [TBC]);
  no hot spot above 110-115 % in the junctions [TBC].
"""
from __future__ import annotations

import numpy as np

from .beams import Beam
from .optimise import Cost, OptSettings

RX, FX = 12.0, 6
PTV = "PTV_Body"        # own name, so the PTV_TBI of the quick exercise is not changed
N_ISO = 3
OVERLAP = 20.0          # mm, junction width between neighbouring fields ("up to 2.0 cm")
MAX_FIELD = 400.0       # mm, maximum field length (40 cm)
DOSE_RATE = 250.0       # MU/min (proposal: mean 250, range 50-600)
GRID_MM = 8.0           # dose grid of the teaching engine for a 90 cm body (thesis: Monte Carlo, 0.3 cm [TBC])


def body_z(ss):
    img, m = ss.image, ss.external().mask
    ks = np.nonzero(m.any(axis=(1, 2)))[0]
    z = img.axis("z")
    return float(z[ks[0]]), float(z[ks[-1]])


def body_centre_xy(ss):
    img, m = ss.image, ss.external().mask
    out = []
    for a, ax in (("x", (0, 1)), ("y", (0, 2))):
        idx = np.nonzero(m.any(axis=ax))[0]
        c = img.axis(a)
        out.append(round(float((c[idx[0]] + c[idx[-1]]) / 2)))
    return out


FLASH = 20.0            # mm, the first and last fields extend beyond the body (head, feet)


def layout(ss, n=N_ISO, overlap=OVERLAP, flash=FLASH):
    """Isocentres at the centres of n equal PTV sub-volumes along the body. Each field covers its sub-volume plus
    half the overlap towards each neighbour; the first and last fields also extend `flash` beyond the body
    (asymmetric Y jaws). Returns [(name, z_lo, z_hi, iso_z, y1, y2)] with y1, y2 relative to the isocentre (mm)."""
    z0, z1 = body_z(ss)                      # feet, vertex
    L = (z1 - z0) / n
    out = []
    for k in range(n):                       # A at the head
        hi = z1 - k * L
        lo = hi - L
        c = round((hi + lo) / 2, 1)
        h = np.floor(((hi - lo) / 2 + overlap / 2) * 10) / 10      # overlap not above the limit
        y2 = h if k > 0 else round(hi + flash - c, 1)
        y1 = -h if k < n - 1 else round(lo - flash - c, 1)
        if y2 - y1 > MAX_FIELD:
            raise ValueError(f"field of {(y2 - y1) / 10:.1f} cm is longer than 40 cm: use more isocentres")
        out.append((chr(65 + k), lo, hi, c, y1, y2))
    return out


def lung_contraction(img, mm=2.0):
    """The thesis contracts the lungs by 2 mm for optimisation. On a CT whose pixels are larger than 2 mm such a
    contraction removes nothing, so it is rounded up to one pixel (4 mm on the 90 cm practice phantom)."""
    return max(mm, float(min(img.spacing[0], img.spacing[1])))


def make_structures(ss, n=N_ISO, overlap=OVERLAP):
    """Lungs, Lungs_opt, PTV_Body, PTV_A/B/C (sub-volumes) and J_AB, J_BC (junction bands). Returns the layout."""
    img = ss.image
    lungs = None
    for name in ("Lung_R", "Lung_L"):
        s = ss.get(name)
        if s is not None:
            lungs = s.mask.copy() if lungs is None else lungs | s.mask
    if lungs is None:
        raise RuntimeError("No lung contours (Lung_R, Lung_L)")

    def put(name, mask, color, typ):
        s = ss.get(name)
        if s is None:
            ss.add(name, mask, color, typ)
        else:
            s.mask = mask
            s.type = typ

    put("Lungs", lungs, (79, 216, 255), "ORGAN")
    put("Lungs_opt", ss.margin(lungs, -lung_contraction(img)), (40, 160, 230), "AVOIDANCE")
    ptv = ss.margin(ss.external().mask, -3) & ~lungs
    put(PTV, ptv, (255, 64, 64), "PTV")
    z = img.axis("z")[:, None, None]
    lay = layout(ss, n, overlap)
    colors = [(255, 140, 60), (255, 210, 70), (200, 120, 255), (120, 230, 140)]
    for k, (name, lo, hi, c, _y1, _y2) in enumerate(lay):
        lo_e = -np.inf if k == len(lay) - 1 else lo          # the end sub-volumes take the first and last slice
        hi_e = np.inf if k == 0 else hi
        put(f"PTV_{name}", ptv & (z > lo_e) & (z <= hi_e), colors[k % len(colors)], "PTV")
    for (na, lo_a, *_), (nb, *_) in zip(lay[:-1], lay[1:]):
        zb = lo_a                                # boundary between the two sub-volumes
        put(f"J_{na}{nb}", ptv & (z >= zb - overlap / 2) & (z <= zb + overlap / 2), (255, 255, 255), "CONTROL")
    ss.version += 1
    return lay


def make_beams(ss, lay):
    """Two full arcs (CW 181->179, CCW 179->181) per isocentre, same x and y for all isocentres, 6 MV,
    X jaws +-20 cm, Y jaws (along the body) from the layout, MLC optimised."""
    cx, cy = body_centre_xy(ss)
    beams = []
    for name, lo, hi, c, y1, y2 in lay:
        for k, d in enumerate(("CW", "CCW")):
            b = Beam(f"{name}{k + 1}", np.array([float(cx), float(cy), c]), energy="6X", kind="ARC",
                     gantry=181.0 if d == "CW" else 179.0, arc_stop=179.0 if d == "CW" else 181.0, arc_dir=d,
                     x1=-200.0, x2=200.0, y1=float(y1), y2=float(y2))
            b.mlc_mode = "optimised"
            beams.append(b)
    return beams


def costs(lay, lung_mod=25.0, weights=None, junction_dose=12.6):
    """Starting cost functions of Table 3.4 of the thesis draft."""
    w = {"ptv": 1.0, "sub": 1.0, "ptv_od": 1.0, "lung_par": 1.0, "lung_od": 0.5, "body": 1.0, "junc": 1.0}
    w.update(weights or {})
    out = [Cost(PTV, "Target Penalty", RX, 95, w["ptv"]),
           Cost(PTV, "Quadratic Overdose", 1.1 * RX, 0.3, w["ptv_od"])]
    for name, *_ in lay:
        out.append(Cost(f"PTV_{name}", "Target Penalty", RX, 95, w["sub"]))
    out = [c for c in out if c.weight > 0]
    out += [Cost("Lungs_opt", "Parallel", 8.0, lung_mod, w["lung_par"]),
            Cost("Lungs_opt", "Quadratic Overdose", 10.0, 0.5, w["lung_od"]),
            Cost("BODY", "Maximum Dose", 13.5, 0.0, w["body"])]
    for (na, *_), (nb, *_) in zip(lay[:-1], lay[1:]):
        out.append(Cost(f"J_{na}{nb}", "Quadratic Overdose", junction_dose, 0.3, w["junc"]))
    return [c for c in out if c.weight > 0]


# Weights found in PyTPS so that the objectives of Table 3.5 are met (the cost-function types and doses are those of
# Table 3.4; the thesis says the values are refined during planning). Lungs_opt parallel: 70 % mean organ damage
# instead of the 25 % [TBC] starting value, which spared the lungs (mean 7 Gy) at the cost of PTV coverage (V90% 89 %).
TUNED_WEIGHTS = {"ptv": 2.0, "sub": 1.0, "ptv_od": 4.0, "lung_par": 1.0, "lung_od": 1.0, "body": 3.0, "junc": 4.0}
TUNED_LUNG_MOD = 70.0


def settings(iterations=80, stage2=20, apertures=8, arc_spacing=8.0, smoothing=0.6):
    """Optimisation settings of the protocol plan (smoothing 0.6 = "Medium" in the Optimisation tab)."""
    return OptSettings(iterations=iterations, stage2_iterations=stage2, arc_spacing=arc_spacing, vmat_apertures=apertures,
                       smoothing=smoothing, dose_rate=DOSE_RATE)


def evaluate(plan, eng, lay):
    """Objectives of Table 3.5 and the junction checks."""
    from .plan import dvh
    d = dvh(plan, eng, PTV)
    lung = dvh(plan, eng, "Lungs")
    res = {"V90": d["V"](0.9 * RX), "D2": d["D"](2), "D98": d["D"](98), "D50": d["D"](50), "mean": d["mean"],
           "lung_mean": lung["mean"] if lung else float("nan")}
    for (na, *_), (nb, *_) in zip(lay[:-1], lay[1:]):
        j = dvh(plan, eng, f"J_{na}{nb}")
        if j:
            res[f"J_{na}{nb}_max"] = j["D"](0.1) if "D" in j else j["max"]
            res[f"J_{na}{nb}_min"] = j["D"](99.9)
    res["ok"] = bool(res["V90"] >= 95 and res["lung_mean"] <= 10 and res["D2"] <= 1.1 * RX)
    return res


def overlaps(beams):
    """Field overlaps between neighbouring isocentres at the isocentre plane (mm), head to feet."""
    G = {}
    for b in beams:
        G.setdefault(round(float(b.iso[2]), 1), []).append(b)
    spans = sorted(((min(b.iso[2] + b.y1 for b in bs), max(b.iso[2] + b.y2 for b in bs)) for bs in G.values()),
                   key=lambda s: -s[1])
    return [hi2 - lo1 for (lo1, _h1), (_l2, hi2) in zip(spans[:-1], spans[1:])]
