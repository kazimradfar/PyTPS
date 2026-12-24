"""Independent checks of the physics and of the program state (errors found in version 0.2.4)."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pytps.core import phantoms
from pytps.core.beamdata import default_models
from pytps.core.beams import LEAF_CENTRES, Beam, ControlPoint, Frame, Wedge, opposing
from pytps.core.dose_pb import DoseEngine
from pytps.core.plan import Plan, calculate, dose_outdated, normalise

ISO = np.array([0.0, -50.0, 0.0])            # 10 cm deep in the 30 cm water phantom


@pytest.fixture(scope="module")
def water():
    img, ss = phantoms.water_box(sp=(2.5, 2.5, 2.5))
    return DoseEngine(ss, default_models(), 5.0)


def _line(axis, x):
    p = np.repeat(ISO[None], len(x), 0); p[:, axis] = x
    return p


def _edges(eng, b, axis, centre=0.0):
    """Positions of the 50 % dose on both sides of the field."""
    x = np.arange(-140, 140.01, 0.5)
    d = eng.beam_dose_per_mu(b, _line(axis, x)) / eng.beam_dose_per_mu(b, _line(axis, np.array([centre])))[0]
    i = np.where(d >= 0.5)[0]; a, c = i[0], i[-1]
    return (np.interp(0.5, d[a - 1:a + 1], x[a - 1:a + 1]), np.interp(-0.5, -d[c:c + 2], x[c:c + 2]))


# ---------------------------------------------------------------------------------------------- physics
@pytest.mark.parametrize("side", [20, 50, 100, 200])
def test_field_size_is_the_jaw_setting(water, side):
    b = Beam("t", ISO, x1=-side / 2, x2=side / 2, y1=-side / 2, y2=side / 2)
    for axis in (0, 2):
        lo, hi = _edges(water, b, axis)
        assert abs(hi - lo - side) < 0.6 and abs(hi + lo) < 0.1


def test_jaws_and_leaves_move_continuously(water):
    for x2 in (31.0, 32.0, 33.0):
        jaw = Beam("j", ISO, x1=-50, x2=x2)
        assert abs(_edges(water, jaw, 0, -10)[1] - x2) < 0.4
        mlc = Beam("m", ISO, x1=-60, x2=60, mlc_mode="manual", left=np.full(80, -50.0), right=np.full(80, x2))
        assert abs(_edges(water, mlc, 0, -10)[1] - x2) < 0.6


def test_output_factors_follow_the_beam_data(water):
    for e, m in water.models.items():
        for side in (50, 100, 200):
            b = Beam("t", np.array([0.0, -150.0, 0.0]), energy=e, x1=-side / 2, x2=side / 2, y1=-side / 2, y2=side / 2)
            d = water.beam_dose_per_mu(b, np.array([[0, -150 + m.dmax, 0.0]]))[0]
            assert abs(d - m.output[side]) < 0.006


@pytest.mark.parametrize("angle", [15, 30, 45, 60])
def test_wedge_angle(water, angle):
    for e, m in water.models.items():
        b = Beam("w", ISO, energy=e, wedge=Wedge(angle, "+X"))
        d = water.beam_dose_per_mu(b, ISO + np.array([[-25, 0, 0], [25, 0, 0], [0, -5, 0], [0, 5, 0], [0, 0, 0]], float))
        tilt = np.degrees(np.arctan(((d[1] - d[0]) / 50) / ((d[3] - d[2]) / 10)))
        assert abs(tilt - angle) < 1.0 and d[1] < d[0]                       # less dose under the thick end
        assert abs(d[4] / water.beam_dose_per_mu(Beam("o", ISO, energy=e), ISO[None])[0] - m.wedge_factors[angle]) < 0.01


def test_point_dose_equals_grid_dose(water):
    b = Beam("t", ISO, gantry=30, collimator=20, wedge=Wedge(30, "+Y"))
    full = water.beam_dose_per_mu(b)
    for n in np.argsort(-full)[::4000][:5]:
        assert abs(water.point_dose_per_mu(b, water.grid.pts[n]) - full[n]) < 0.004 * full.max()


def test_conformal_arc_follows_the_target():
    img, ss = phantoms.thorax((4.0, 4.0, 3.0))
    t = ss.add("Bar", np.zeros(img.shape, bool), type="PTV")
    k, j, i = [int(round(v)) for v in img.world_to_index((0, 0, 0))][::-1]
    t.mask[k - 5:k + 5, j - 3:j + 4, i - 12:i + 13] = True                   # wide in x, thin in y
    eng = DoseEngine(ss, default_models(), 8.0)
    b = Beam("a", np.zeros(3), kind="ARC", gantry=181, arc_stop=179, cp_spacing=30, mlc_mode="conformal", x1=-100, x2=100, y1=-60, y2=60)
    p = Plan(beams=[b]); p.rx.target = "Bar"; calculate(p, eng)
    row = int(np.argmin(np.abs(LEAF_CENTRES)))
    for c in b.control_points():                                              # bar of 96 x 24 mm + 2 x 5 mm margin
        g = np.radians(c.gantry)
        want = 96 * abs(np.cos(g)) + 24 * abs(np.sin(g)) + 10
        assert abs(c.right[row] - c.left[row] - want) < 5, c.gantry
    o = opposing(b)
    assert abs(o.arc_span() - b.arc_span()) < 1e-6 and o.arc_left is None


def test_optimiser_dose_agrees_with_the_final_dose():
    from pytps.core.optimise import CPOp, VoxelSet
    img, ss = phantoms.pelvis((4.0, 4.0, 4.0))
    eng = DoseEngine(ss, default_models(), 6.0)
    b = Beam("a", np.array([0.0, 10.0, 0.0]), gantry=40, x1=-40, x2=40, y1=-40, y2=40, mlc_mode="manual",
             left=np.full(80, -22.0), right=np.full(80, 31.0))
    vox = VoxelSet(eng, [], "PTV", False)
    op = CPOp(eng, b, b.control_points()[0], vox)
    D = np.zeros(len(vox.pts), np.float32); op.forward(op.aperture_map(b.left, b.right, eng.models["6X"].leaf_t), D)
    ref = eng.beam_dose_per_mu(b)[vox.index]
    m = ref > 0.5 * ref.max()
    assert np.abs(D[m] - ref[m]).mean() < 0.01 * ref.max()


# ---------------------------------------------------------------------------------------------- DICOM
def test_ct_with_missing_and_repeated_slices(tmp_path):
    import glob
    import shutil
    from pytps.core import dicomio
    img, _ = phantoms.thorax((6.0, 6.0, 3.0))
    dicomio.write_ct_series(str(tmp_path / "ct"), img)
    f = sorted(glob.glob(str(tmp_path / "ct" / "*")))
    shutil.copy(f[10], tmp_path / "again.dcm")
    got = dicomio.load_ct([x for n, x in enumerate(f) if n not in (40, 41)] + [str(tmp_path / "again.dcm")])
    assert got.shape == img.shape and np.allclose(got.axis("z"), img.axis("z"), atol=0.01)
    assert np.allclose(got.array[60], np.round(img.array[60])) and len(got.notes) == 2
    assert dicomio.load_ct(f).notes == []


def test_rtdose_offsets_and_direction(tmp_path):
    import pydicom
    from pytps.core import dicomio
    img, _ = phantoms.water_box()
    vol = np.random.default_rng(1).random((6, 5, 4)).astype(np.float32)
    p = str(tmp_path / "rd.dcm")
    dicomio.save_rtdose(p, vol, 5.0, (10.0, 20.0, -100.0), img)
    ds = pydicom.dcmread(p)
    ds.GridFrameOffsetVector = [-100 + 5 * k for k in range(6)]; ds.save_as(p)                  # z positions
    a, sp, org = dicomio.load_rtdose(p)
    assert np.allclose(org, (10, 20, -100)) and np.allclose(a, vol, atol=1e-4)
    # the same dose written for a prone patient: rows and columns run the other way
    ds.GridFrameOffsetVector = [5 * k for k in range(6)]
    ds.ImageOrientationPatient = [-1, 0, 0, 0, -1, 0]; ds.ImagePositionPatient = [10 + 15, 20 + 20, -100]
    ds.PixelData = ds.pixel_array[:, ::-1, ::-1].tobytes(); ds.save_as(p)
    a, sp, org = dicomio.load_rtdose(p)
    assert np.allclose(org, (10, 20, -100)) and np.allclose(a, vol, atol=1e-4)
    ds.DoseUnits = "RELATIVE"; ds.save_as(p)
    with pytest.raises(ValueError):
        dicomio.load_rtdose(p)


def test_arc_angles_and_wide_leaves_in_rtplan(tmp_path):
    import pydicom
    from pytps.core import dicomio
    img, _ = phantoms.water_box()
    b = Beam("A", np.zeros(3), kind="ARC", gantry=181, arc_stop=60, cp_spacing=10, mu=100.0)
    f = str(tmp_path / "rp.dcm")
    dicomio.save_rtplan(f, Plan(beams=[b]), img)
    c = dicomio.load_rtplan(f)[0][0]
    assert abs(c.gantry - 181) < 0.01
    for x, y in zip(b.control_points(), c.cps):
        assert abs((x.gantry - y.gantry + 180) % 360 - 180) < 0.02
    ds = pydicom.dcmread(f); bs = ds.BeamSequence[0]
    bs.BeamLimitingDeviceSequence[2].LeafPositionBoundaries = list(np.linspace(-200, 200, 41))   # 10 mm leaves
    left = np.where(np.arange(40) % 2, -30.0, -10.0)
    for cp in bs.ControlPointSequence:
        for q in getattr(cp, "BeamLimitingDevicePositionSequence", []):
            if q.RTBeamLimitingDeviceType == "MLCX":
                q.LeafJawPositions = list(left) + [30.0] * 40
    ds.save_as(f)
    assert np.allclose(dicomio.load_rtplan(f)[0][0].cps[0].left, np.repeat(left, 2))


# ---------------------------------------------------------------------------------------------- gamma
def test_gamma_index():
    from pytps.core.gamma import gamma_index
    Z, Y, X = np.meshgrid(*[np.arange(20) * 2.0] * 3, indexing="ij")
    ref = (10 + 0.5 * X).astype(np.float32)                                  # 0.5 Gy per mm
    pts = tuple(np.full(1, 10) for _ in range(3))
    g = lambda ev, tol=1.0, dta=3.0: float(gamma_index(ev, ref, 2.0, pts, tol, dta)[0])
    assert g(ref) == 0
    flat = np.full_like(ref, 20.0)
    assert abs(float(gamma_index(flat + 0.5, flat, 2.0, pts, 1.0, 3.0)[0]) - 0.5) < 1e-5
    # dose error e in a linear gradient G: gamma = e / sqrt(tol^2 + (G dta)^2)
    assert abs(g(ref + 1.0) - 1.0 / np.hypot(1.0, 0.5 * 3.0)) < 0.02
    assert g(ref + 50.0) == pytest.approx(1.5)


# ---------------------------------------------------------------------------------------------- program state
@pytest.fixture()
def win(monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance() or QApplication([])
    shown = []
    for n in ("information", "warning"):
        monkeypatch.setattr(QMessageBox, n, staticmethod(lambda *a: shown.append(a[2])))
    from pytps.gui.main_window import MainWindow
    from pytps.gui.planning import demo_beams
    w = MainWindow(); w.show(); w.shown = shown
    w.patient.load_phantom("Pelvis (prostate)"); demo_beams(w.state, [0, 90]); w.rx_panel.grid.setValue(8)
    yield w
    w.close(); app.processEvents()


def test_each_plan_keeps_its_prescription(win):
    w, st = win, win.state
    w.rx_panel.dose.setValue(60); w.rx_panel.calculate(); w.copy_plan(); second = st.plan
    w.rx_panel.dose.setValue(78); w.rx_panel.fx.setValue(39)
    assert (second.rx.dose, second.rx.fractions) == (78, 39)                 # known to the optimiser at once
    w.set_plan(st.plans[0]); assert w.rx_panel.dose.value() == 60
    w.rx_panel.calculate(); w.set_plan(second); w.rx_panel.calculate()
    assert [p.rx.dose for p in st.plans] == [60, 78] and not w.shown


def test_new_dose_grid_with_two_plans(win):
    w, st = win, win.state
    w.rx_panel.calculate(); w.copy_plan(); first = st.plans[0]; mean = first.dose.mean()
    w.rx_panel.grid.setValue(6); w.rx_panel.calculate()
    n = len(st.engine.grid.pts)
    assert len(first.dose) == n and abs(first.dose.mean() - mean) < 0.03 * mean     # still there for comparison
    w.set_plan(first); w.rx_panel.calculate()
    assert not w.shown and np.allclose(st.plans[0].dose, st.plans[1].dose, atol=1e-3)


def test_changed_density_reaches_every_plan(win):
    w, st = win, win.state
    w.rx_panel.calculate(); w.copy_plan()
    st.ss.get("Bladder").density = 0.1; st.ss.version += 1; st.changed.emit("density")
    assert st.dose_outdated(st.plans[0]) and st.dose_outdated(st.plans[1])
    w.rx_panel.calculate(); w.set_plan(st.plans[0]); w.rx_panel.calculate()
    assert np.allclose(st.plans[0].dose, st.plans[1].dose, atol=1e-3)


def test_edited_beam_data_change_the_dose(win):
    from pytps.gui.beamdata_dialog import BeamDataDialog
    w, st = win, win.state
    w.rx_panel.calculate(); mu = sum(b.mu for b in st.plan.beams)
    d = BeamDataDialog(st, w); d.cal.setValue(2.0); d.accept_models()
    for p in st.plans:
        p.beam_dose.clear()
    w.rx_panel.calculate()
    assert abs(sum(b.mu for b in st.plan.beams) - mu / 2) < 0.01 * mu


def test_out_of_date_dose_is_noticed(win):
    w, st = win, win.state
    w.rx_panel.calculate(); b = st.plan.beams[0]
    assert not st.dose_outdated() and "out of date" not in w.evaluation.summary.text()
    w.beams_panel._gantry(45, True)
    assert st.dose_outdated() and "out of date" in w.evaluation.summary.text()
    normalise(st.plan, st.engine)                                            # the moved beam is still missing
    assert st.dose_outdated()
    w.rx_panel.calculate(); assert not st.dose_outdated()
    b.name = "AP"; assert not st.dose_outdated()                             # a name does not matter
    w.rx_panel.fx.setValue(20); assert st.dose_outdated()
    assert not dose_outdated(Plan(kind="imported", dose=st.plan.dose), st.engine)


def test_save_and_open_case(win, tmp_path):
    from pytps.gui.main_window import MainWindow
    w, st = win, win.state
    w.rx_panel.calculate(); w.copy_plan()
    arc = Beam("Arc1", st.plan.beams[0].iso.copy(), kind="ARC", gantry=181, arc_stop=179, cp_spacing=60, mlc_mode="conformal")
    st.plan.beams = [arc]; w.rx_panel.calculate()
    arc.wedge = Wedge(30, "-Y"); st.changed.emit("plan")                      # saved with a dose that is out of date
    st.ss.get("Rectum").density = 0.9; st.ss.version += 1; w.set_plan(st.plans[0]); w.rx_panel.calculate()
    w.evaluation.goal_list = [("PTV", "V", 57.0, ">=", 95.0)]; st.points = [("P1", np.array([1.0, 2.0, 3.0]))]
    st.compare = st.plans[1]
    f = str(tmp_path / "a.pytps")
    assert w.save_case(f)
    v = MainWindow(); v.show(); assert v.open_case(f)
    s2 = v.state
    assert s2.image.shape == st.image.shape and np.allclose(s2.image.array, np.round(st.image.array))
    assert s2.ss.names() == st.ss.names() and all(np.array_equal(a.mask, b.mask) for a, b in zip(st.ss.structures, s2.ss.structures))
    assert [p.name for p in s2.plans] == [p.name for p in st.plans] and s2.compare is s2.plans[1]
    for a, b in zip(st.plans, s2.plans):
        assert np.array_equal(a.dose, b.dose) and st.dose_outdated(a) == s2.dose_outdated(b)
        for x, y in zip(a.beams, b.beams):
            assert (x.name, x.kind, x.wedge, x.mu, x.mlc_mode) == (y.name, y.kind, y.wedge, y.mu, y.mlc_mode)
    assert v.evaluation.goal_list == w.evaluation.goal_list and len(s2.points) == 1
    d0 = s2.plan.dose.copy(); v.rx_panel.calculate()
    assert np.allclose(s2.plan.dose, d0, atol=1e-3)                          # the opened case can be calculated again
    v.close()
    bad = tmp_path / "bad.pytps"; bad.write_bytes(b"nothing")
    assert not w.open_case(str(bad)) and w.shown


def test_gamma_in_evaluation(win):
    w, st = win, win.state
    w.rx_panel.calculate(); w.copy_plan(); st.compare = st.plans[0]; st.changed.emit("compare")
    assert w.evaluation.run_gamma()["pass"] == 100 and w.dose_ov.mode == "gamma"
    st.plan.beams[0].iso = st.plan.beams[0].iso + [15, 0, 0]; st.plan.beam_dose.clear(); w.rx_panel.calculate()
    assert st.gamma_values() is None                                         # belongs to the old dose
    assert w.evaluation.run_gamma()["pass"] < 98
    w.grab()
