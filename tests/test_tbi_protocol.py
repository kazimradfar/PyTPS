"""VMAT-TBI thesis protocol: geometry and structures follow the thesis requirements (no optimisation here)."""
import numpy as np
import pytest

from pytps.core import tbi_protocol as T
from pytps.core.phantoms import PHANTOMS


@pytest.fixture(scope="module")
def tbi():
    img, ss = PHANTOMS["Whole body 90 cm (TBI)"]()
    lay = T.make_structures(ss)
    return img, ss, lay, T.make_beams(ss, lay)


def test_structures(tbi):
    img, ss, lay, _ = tbi
    ptv, lungs, lo = ss.get(T.PTV).mask, ss.get("Lungs").mask, ss.get("Lungs_opt").mask
    assert ss.get(T.PTV).type == "PTV"
    assert not (ptv & lungs).any()                               # the PTV excludes the lungs
    assert lo.any() and not (lo & ~lungs).any()    # Lungs_opt = lungs contracted by 2 mm (no change on 4 mm voxels)
    body = ss.external().mask
    assert not (ptv & ~body).any() and ptv.sum() < body.sum()   # PTV inside the body, skin removed
    subs = [ss.get(f"PTV_{n}").mask for n in "ABC"]
    assert sum(int(m.sum()) for m in subs) == int(ptv.sum())    # the three sub-volumes split the PTV exactly
    assert not (subs[0] & subs[1]).any() and not (subs[1] & subs[2]).any()
    z = img.axis("z")
    for name, (a, b) in (("J_AB", lay[:2]), ("J_BC", lay[1:])):
        j = ss.get(name).mask
        kz = np.nonzero(j.any(axis=(1, 2)))[0]
        assert j.any() and not (j & ~ptv).any()
        assert z[kz].max() - z[kz].min() <= T.OVERLAP + img.spacing[2]   # a 2 cm band at the boundary
        assert abs((z[kz].max() + z[kz].min()) / 2 - a[1]) <= img.spacing[2]


def test_beam_arrangement(tbi):
    img, ss, lay, beams = tbi
    isos = sorted({tuple(np.round(b.iso, 1)) for b in beams}, key=lambda t: -t[2])
    assert len(isos) == 3 and len(beams) == 6
    assert len({(x, y) for x, y, _ in isos}) == 1               # only longitudinal couch shifts
    for (name, lo, hi, c, y1, y2), iso in zip(lay, isos):
        assert abs(iso[2] - (lo + hi) / 2) <= 0.1               # isocentre at the centre of its sub-volume
        bs = [b for b in beams if abs(b.iso[2] - iso[2]) < 0.05]
        assert {b.arc_dir for b in bs} == {"CW", "CCW"} and all(b.kind == "ARC" and b.energy == "6X" for b in bs)
        assert all(b.y2 - b.y1 <= T.MAX_FIELD for b in bs)
        assert all(c + b.y1 <= lo + 0.01 and c + b.y2 >= hi - 0.01 for b in bs)   # the field covers its sub-volume
    ov = T.overlaps(beams)
    assert len(ov) == 2 and all(19.5 <= o <= 20.0 for o in ov)   # junctions of (up to) 2.0 cm
    z0, z1 = T.body_z(ss)
    top = max(b.iso[2] + b.y2 for b in beams); bottom = min(b.iso[2] + b.y1 for b in beams)
    assert top >= z1 + T.FLASH - 0.1 and bottom <= z0 - T.FLASH + 0.1    # whole body covered, with flash


def test_costs_follow_table_3_4(tbi):
    _, _, lay, _ = tbi
    c = {(x.structure, x.type): x for x in T.costs(lay)}
    assert c[(T.PTV, "Target Penalty")].dose == 12.0 and c[(T.PTV, "Target Penalty")].param == 95
    assert c[(T.PTV, "Quadratic Overdose")].dose == pytest.approx(13.2)
    assert all(c[(f"PTV_{n}", "Target Penalty")].dose == 12.0 for n in "ABC")
    assert c[("Lungs_opt", "Parallel")].dose == 8.0 and c[("Lungs_opt", "Parallel")].param == 25.0
    assert c[("Lungs_opt", "Quadratic Overdose")].dose == 10.0
    assert c[("BODY", "Maximum Dose")].dose == 13.5
    assert c[("J_AB", "Quadratic Overdose")].dose == 12.6 and c[("J_BC", "Quadratic Overdose")].dose == 12.6
    assert T.settings().dose_rate == 250.0 and T.settings().vmat_apertures == 8 and T.settings().smoothing == 0.6
