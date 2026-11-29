"""Constraints table (menu bar), DVH reading of V at a dose with % / cc axis, and show/hide tick box of each field."""
import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_constraint_table_and_matching():
    from pytps.gui.constraints import CONSTRAINTS, constraint_text, goals_for, matching_structures
    sites = {c[0] for c in CONSTRAINTS}
    assert {"CNS", "Head and neck", "Thorax", "Abdomen", "Pelvis"} <= sites
    for c in CONSTRAINTS:
        assert c[3] in ("Dmax", "Dmean", "V", "D", "info") and c[5] in ("<=", ">=") and c[6] > 0 and c[2]
        assert constraint_text(c)
    names = ["BODY", "Lung_L", "Lung_R", "Lungs", "SpinalCord", "Brainstem", "Brain", "Parotid_L", "Parotid R", "Heart"]
    assert matching_structures(["brain"], names) == ["Brain"]                      # not the brainstem
    assert matching_structures(["parotid"], names) == ["Parotid_L", "Parotid R"]   # both sides
    assert matching_structures(["lungs"], names) == ["Lungs"]                      # both lungs, not Lung_L
    v20 = next(c for c in CONSTRAINTS if c[1].startswith("Lungs (both") and c[3] == "V" and c[4] == 20)
    assert goals_for(v20, names) == [("Lungs", "V", 20.0, "<=", 30.0)]
    cord = next(c for c in CONSTRAINTS if c[1] == "Spinal cord")
    assert constraint_text(cord) == "Dmax ≤ 45 Gy" and goals_for(cord, names)[0][0] == "SpinalCord"


def test_constraints_dvh_reader_and_beam_tick(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QMessageBox
    from pytps.gui.main_window import MainWindow
    from pytps.gui.planning import demo_beams
    app = QApplication.instance() or QApplication([])
    QMessageBox.information = staticmethod(lambda *a, **k: None)
    w = MainWindow(); w.resize(1366, 768); w.show()
    w.patient.load_phantom("Thorax (lung tumour)")
    st = w.state
    demo_beams(st, [0, 180])
    w.rx_panel.refresh(); w.rx_panel.target.setCurrentText("PTV"); w.rx_panel.calculate(); app.processEvents()

    # menu bar: Constraints next to Help
    titles = [a.text().replace("&", "") for a in w.menuBar().actions()]
    assert titles.index("Constraints") == titles.index("Help") - 1
    dlg = w.show_constraints(); app.processEvents()
    dlg.search.setText("spinal"); app.processEvents()
    assert dlg.table.rowCount() == 1 and dlg.table.item(0, 5).text() == "SpinalCord"
    dlg.table.selectRow(0); dlg.add_goals(); app.processEvents()
    assert ("SpinalCord", "Dmax", 0.0, "<=", 45.0) in w.evaluation.goal_list
    dlg.close()

    # DVH: read V at 20 Gy, volume in % and in cc
    dv = w.dvh
    assert dv.has_data() and dv.read_value() is None
    dv.read_dose.setValue(25); app.processEvents()             # changing the dose switches the reading on
    assert dv.read_on.isChecked() and dv.read_value() == 25
    dv.read_dose.setValue(20); app.processEvents()
    assert dv.read_value() == 20
    dv.resize(900, 300); dv.repaint(); app.processEvents()
    assert dv._geo is not None
    dv.vol_unit.setCurrentIndex(1); dv.repaint(); app.processEvents()
    assert dv.in_cc()
    dv.save_image(str(tmp_path / "dvh_cc.png"))
    assert (tmp_path / "dvh_cc.png").stat().st_size > 5000

    # tick box per field: hide B1 in the views (it still counts in the dose)
    bp = w.beams_panel; bp.refresh(); app.processEvents()
    item = bp.table.item(0, 0)
    assert item.flags() & Qt.ItemIsUserCheckable and item.checkState() == Qt.Checked
    name = item.text()
    item.setCheckState(Qt.Unchecked); app.processEvents()          # the table is rebuilt afterwards
    b1 = st.plan.beams[0]
    assert b1.visible is False and b1.name == name
    assert bp.table.item(0, 0).checkState() == Qt.Unchecked
    v = w.views[0]
    st.cur_beam = b1.name
    assert all(q is not b1 for q in v._beams_for_hit())
    item = bp.table.item(0, 0); item.setCheckState(Qt.Checked); app.processEvents()
    assert st.plan.beams[0].visible is True
    w.close()


def test_plan_templates():
    from pytps.gui.plan_templates import TEMPLATES, template_text
    names = " ".join(TEMPLATES).lower()
    for site in ("prostate", "lung", "oesophagus", "breast", "head and neck", "rectum", "brain", "tbi"):
        assert site in names
    for n in TEMPLATES:
        t = template_text(n)
        assert "Prescription" in t or "schedule" in t or "Common" in t
        assert "How to do it in PyTPS" in t and "Not for clinical use" in t


def test_templates_tab_and_dicom_practice_case(tmp_path):
    pytest.importorskip("pydicom")
    from PySide6.QtWidgets import QApplication, QMessageBox
    from pytps.core import dicomio, phantoms
    from pytps.gui import panels
    from pytps.gui.main_window import MainWindow
    app = QApplication.instance() or QApplication([])
    QMessageBox.information = staticmethod(lambda *a, **k: None)
    QMessageBox.warning = staticmethod(lambda *a, **k: None)
    w = MainWindow(); w.resize(1366, 768); w.show()

    dlg = w.show_constraints(); app.processEvents()
    assert dlg.tabs.tabText(1) == "Plan templates"
    dlg.show_template("Lung (thorax), 3D conformal"); app.processEvents()
    assert "RTOG 0617" in dlg.template.toPlainText() and dlg.tabs.currentIndex() == 1
    dlg.close()

    # a DICOM folder (CT + RT Structure Set) added as a practice case, loaded from the list
    img, ss = phantoms.thorax()
    folder = tmp_path / "case1"
    dicomio.write_ct_series(str(folder), img)
    dicomio.save_rtstruct(str(folder / "RS.dcm"), ss)
    keep = panels.saved_cases()
    try:
        pp = w.patient
        assert pp.add_case(str(folder), "Thorax test")
        assert pp.ph.currentText() == "Case: Thorax test"
        assert any(c["name"] == "Thorax test" for c in panels.saved_cases())
        assert pp.load_phantom("Case: Thorax test")
        app.processEvents()
        st = w.state
        assert st.image is not None and st.image.shape == img.shape and st.ss.get("PTV") is not None
        pp.remove_case(); app.processEvents()
        assert all(c["name"] != "Thorax test" for c in panels.saved_cases())
        assert pp.ph.findText("Case: Thorax test") < 0
    finally:
        panels.save_cases(keep)
    w.close()
