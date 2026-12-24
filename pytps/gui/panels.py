"""Workspace panels: Patient (import, phantoms, CT-to-density) and Contouring (structure set and tools)."""
from __future__ import annotations

import json
import os

import numpy as np
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog, QFrame,
                               QScrollArea, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QMessageBox,
                               QProgressDialog, QPushButton, QTableWidget, QTableWidgetItem, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget, QApplication)

from ..core import dicomio
from ..core.phantoms import PHANTOMS
from ..core.structures import STRUCT_TYPES, StructureSet


CASE_PREFIX = "Case: "
CASES_KEY = "practice_cases"


def saved_cases() -> list[dict]:
    """Practice cases from DICOM: [{"name", "folder"}], remembered on this computer (only the folder path)."""
    try:
        v = QSettings("PyTPS", "PyTPS").value(CASES_KEY, "[]")
        out = json.loads(v) if isinstance(v, str) else []
        return [c for c in out if isinstance(c, dict) and c.get("name") and c.get("folder")]
    except (ValueError, TypeError):
        return []


def save_cases(cases: list[dict]) -> None:
    QSettings("PyTPS", "PyTPS").setValue(CASES_KEY, json.dumps(cases))


def _btn(text, slot, tip=""):
    b = QPushButton(text)
    b.clicked.connect(slot)
    if tip:
        b.setToolTip(tip)
    return b


class PatientPanel(QWidget):
    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self.series = []
        inner = QWidget()                              # scrolls on small screens instead of squeezing the groups
        lay = QVBoxLayout(inner); lay.setSpacing(10)
        g = QGroupBox("Import DICOM")
        gl = QVBoxLayout(g)
        gl.addWidget(_btn("Select folder…", self.choose_folder, "Read a folder with CT, RT Structure Set (and RT Plan / RT Dose) files"))
        self.tree = QTreeWidget(); self.tree.setHeaderLabels(["Series", "Files"]); self.tree.setRootIsDecorated(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch); self.tree.setMinimumHeight(110)
        gl.addWidget(self.tree)
        gl.addWidget(_btn("Load selected CT + structures", self.load_selected))
        note = QLabel("Read on this computer only; names and IDs become an anonymous code.")
        note.setToolTip("Files are read on this computer only. Names and IDs are replaced by an anonymous code. "
                        "Use de-identified data and follow your hospital's rules.")
        note.setWordWrap(True); note.setStyleSheet("color:#6b7785;font-size:11px")
        gl.addWidget(note)
        lay.addWidget(g)
        g2 = QGroupBox("Practice phantoms and cases")
        g2v = QVBoxLayout(g2)
        g2l = QHBoxLayout()
        self.ph = QComboBox(); self.fill_practice()
        g2l.addWidget(self.ph, 1); g2l.addWidget(_btn("Load", lambda: self.load_phantom(self.ph.currentText())))
        g2v.addLayout(g2l)
        g2b = QHBoxLayout()
        g2b.addWidget(_btn("Add DICOM case…", self.add_case,
                           "Add a folder with a real (de-identified) CT and structures to this list, e.g. a case from "
                           "The Cancer Imaging Archive. Only the folder path is remembered."))
        g2b.addWidget(_btn("Remove case", self.remove_case, "Remove the chosen case from the list (the files stay)"))
        g2v.addLayout(g2b)
        cn = QLabel("A case is a DICOM folder (CT + structures), e.g. from cancerimagingarchive.net.")
        cn.setToolTip("Cases are DICOM folders on this computer: a CT with an RT Structure Set. Free de-identified "
                      "examples: The Cancer Imaging Archive (cancerimagingarchive.net), e.g. LCTSC (thorax) or "
                      "HNC-IMRT-70-33 (head and neck). Cite the dataset when you use it. See the user manual, 6.2.")
        cn.setWordWrap(True); cn.setStyleSheet("color:#6b7785;font-size:11px"); g2v.addWidget(cn)
        lay.addWidget(g2)
        g3 = QGroupBox("Patient and image")
        g3l = QVBoxLayout(g3)
        self.info = QLabel("—"); self.info.setWordWrap(True); self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        g3l.addWidget(self.info)
        lay.addWidget(g3)
        g4 = QGroupBox("CT number to relative electron density")
        g4l = QVBoxLayout(g4)
        self.ctab = QTableWidget(0, 2); self.ctab.setHorizontalHeaderLabels(["HU", "ρe (rel.)"])
        self.ctab.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); self.ctab.verticalHeader().hide(); self.ctab.setMinimumHeight(150); self.ctab.setMaximumHeight(220)
        g4l.addWidget(self.ctab)
        g4l.addWidget(_btn("Apply table", self.apply_ct_table, "Used by the dose calculation"))
        lay.addWidget(g4)
        lay.addStretch(1)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); sc.setWidget(inner)
        outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0); outer.addWidget(sc)
        state.changed.connect(lambda w: self.refresh() if w == "image" else None)

    # ------------------------------------------------------------------ actions
    def choose_folder(self, folder=None):
        folder = folder or QFileDialog.getExistingDirectory(self, "Folder with DICOM files")
        if not folder:
            return
        dlg = QProgressDialog("Scanning DICOM files…", None, 0, 100, self); dlg.setWindowModality(Qt.WindowModal); dlg.show()
        try:
            self.series = dicomio.scan_folder(folder, lambda n, t: (dlg.setMaximum(t), dlg.setValue(n), QApplication.processEvents()))
        except Exception as e:
            QMessageBox.warning(self, "Import", str(e)); return
        finally:
            dlg.close()
        self.tree.clear()
        for s in self.series:
            it = QTreeWidgetItem([f"{s.modality} · {s.description or '(no description)'} · {s.patient_code}", str(len(s.files))])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(0, Qt.Checked if s.modality in ("CT", "RTSTRUCT") else Qt.Unchecked)
            self.tree.addTopLevelItem(it)
        if not self.series:
            QMessageBox.information(self, "Import", "No CT, RT Structure Set, RT Plan or RT Dose files were found.")

    def load_selected(self):
        chosen = [s for i, s in enumerate(self.series) if self.tree.topLevelItem(i).checkState(0) == Qt.Checked]
        cts = [s for s in chosen if s.modality == "CT"]
        if len(cts) != 1:
            QMessageBox.warning(self, "Import", "Select exactly one CT series."); return
        self._load(cts[0], [s for s in chosen if s.modality == "RTSTRUCT"])

    def _load(self, ct, structs, source="DICOM"):
        """Load one CT series and its RT Structure Sets."""
        cts, chosen = [ct], list(structs)
        dlg = QProgressDialog("Loading CT…", None, 0, 100, self); dlg.setWindowModality(Qt.WindowModal); dlg.show()
        try:
            img = dicomio.load_ct(cts[0].files, progress=lambda n, t: (dlg.setMaximum(t), dlg.setValue(n), QApplication.processEvents()))
            ss = StructureSet(img)
            for s in chosen:
                if s.modality == "RTSTRUCT":
                    dlg.setLabelText("Converting contours…")
                    dicomio.load_rtstruct(s.files[0], ss, lambda n, t: (dlg.setMaximum(t), dlg.setValue(n), QApplication.processEvents()))
            if ss.external() is None:
                body = ss.add("BODY", ss.external_from_threshold(), (127, 220, 127), "EXTERNAL")
                ss.structures.remove(body); ss.structures.insert(0, body)
                self.state.message.emit("No external contour in the structure set: BODY was created from the CT (threshold −350 HU)")
        except Exception as e:
            QMessageBox.warning(self, "Import", f"Could not load the data:\n{e}"); return False
        finally:
            dlg.close()
        self.state.set_case(img, ss, source)
        for n in img.notes:
            self.state.message.emit(n)
        if img.notes:
            QMessageBox.information(self, "Import", "\n".join(img.notes))
        return True

    # ------------------------------------------------------------------ practice phantoms and DICOM cases
    def fill_practice(self, select=None):
        cur = select or self.ph.currentText()
        self.ph.blockSignals(True); self.ph.clear()
        self.ph.addItems(list(PHANTOMS) + [CASE_PREFIX + c["name"] for c in saved_cases()])
        if cur and self.ph.findText(cur) >= 0:
            self.ph.setCurrentText(cur)
        self.ph.blockSignals(False)

    def load_phantom(self, name):
        if name.startswith(CASE_PREFIX):
            case = next((c for c in saved_cases() if c["name"] == name[len(CASE_PREFIX):]), None)
            return self.load_case(case["folder"], case["name"]) if case else False
        img, ss = PHANTOMS[name]()
        self.state.set_case(img, ss, f"phantom: {name}")
        return True

    @staticmethod
    def pick_series(series):
        """The CT with most slices and the RT Structure Set(s) on the same frame of reference."""
        cts = [s for s in series if s.modality == "CT"]
        if not cts:
            return None, []
        ct = max(cts, key=lambda s: len(s.files))
        rts = [s for s in series if s.modality == "RTSTRUCT"
               and (not s.frame_uid or not ct.frame_uid or s.frame_uid == ct.frame_uid)]
        return ct, rts[:1]

    def load_case(self, folder, name=None):
        if not os.path.isdir(folder):
            QMessageBox.warning(self, "Practice case", f"The folder of this case is not there any more:\n{folder}")
            return False
        series = self._scan(folder)
        ct, rts = self.pick_series(series or [])
        if ct is None:
            QMessageBox.warning(self, "Practice case", "No CT series in this folder."); return False
        return self._load(ct, rts, f"case: {name or os.path.basename(folder)}")

    def _scan(self, folder):
        dlg = QProgressDialog("Scanning DICOM files…", None, 0, 100, self); dlg.setWindowModality(Qt.WindowModal); dlg.show()
        try:
            return dicomio.scan_folder(folder, lambda n, t: (dlg.setMaximum(t), dlg.setValue(n), QApplication.processEvents()))
        except Exception as e:  # noqa: BLE001 - unreadable folder: say so
            QMessageBox.warning(self, "Practice case", str(e)); return None
        finally:
            dlg.close()

    def add_case(self, folder=None, name=None):
        folder = folder or QFileDialog.getExistingDirectory(self, "Folder of one patient (CT and RT Structure Set)")
        if not folder:
            return False
        ct, rts = self.pick_series(self._scan(folder) or [])
        if ct is None:
            QMessageBox.warning(self, "Practice case", "No CT series in this folder."); return False
        if name is None:
            name, ok = QInputDialog.getText(self, "Practice case", "Name in the list", text=os.path.basename(os.path.normpath(folder)))
            if not ok or not name.strip():
                return False
        name = name.strip()
        cases = [c for c in saved_cases() if c["name"] != name] + [{"name": name, "folder": os.path.abspath(folder)}]
        save_cases(cases)
        self.fill_practice(CASE_PREFIX + name)
        self.state.message.emit(f"Practice case added: {name} ({len(ct.files)} CT slices"
                                + (", with structures)" if rts else ", no structure set)"))
        return True

    def remove_case(self):
        name = self.ph.currentText()
        if not name.startswith(CASE_PREFIX):
            QMessageBox.information(self, "Practice case", "Choose a case (Case: …) in the list first."); return
        save_cases([c for c in saved_cases() if c["name"] != name[len(CASE_PREFIX):]])
        self.fill_practice()
        self.state.message.emit(f"Removed from the list: {name} (the files are not touched)")

    def refresh(self):
        st = self.state
        if st.image is None:
            return
        img = st.image
        e = img.extent()
        self.info.setText(f"<b>{img.patient.get('id', 'ANON')}</b> · {st.source}<br>{img.patient.get('description', '')}<br>"
                          f"Patient position {img.orientation}<br>Grid {img.shape[2]} × {img.shape[1]} × {img.shape[0]} voxels, "
                          f"{img.spacing[0]:.2f} × {img.spacing[1]:.2f} × {img.spacing[2]:.2f} mm<br>"
                          f"Extent {(e[0][1] - e[0][0]) / 10:.1f} × {(e[1][1] - e[1][0]) / 10:.1f} × {(e[2][1] - e[2][0]) / 10:.1f} cm")
        self.ctab.setRowCount(len(img.ct_to_red))
        for r, (hu, d) in enumerate(sorted(img.ct_to_red)):
            self.ctab.setItem(r, 0, QTableWidgetItem(f"{hu:g}")); self.ctab.setItem(r, 1, QTableWidgetItem(f"{d:g}"))

    def apply_ct_table(self):
        st = self.state
        if st.image is None:
            return
        try:
            rows = [(float(self.ctab.item(r, 0).text()), float(self.ctab.item(r, 1).text())) for r in range(self.ctab.rowCount())]
        except Exception:
            QMessageBox.warning(self, "CT to density", "All cells must be numbers."); return
        st.image.ct_to_red = sorted(rows)
        st.changed.emit("density")
        st.message.emit("CT-to-density table applied")


class ContourPanel(QWidget):
    COLS = ["", "", "Name", "Type", "cc", "ρe"]

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self._filling = False
        lay = QVBoxLayout(self)
        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        h = self.table.horizontalHeader()
        for c, m in enumerate([QHeaderView.ResizeToContents, QHeaderView.ResizeToContents, QHeaderView.Stretch,
                               QHeaderView.ResizeToContents, QHeaderView.ResizeToContents, QHeaderView.ResizeToContents]):
            h.setSectionResizeMode(c, m)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.itemChanged.connect(self._item_changed)
        self.table.cellClicked.connect(self._cell_clicked)
        self.table.itemSelectionChanged.connect(self._selected)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        for t, f in (("New", self.new), ("Delete", self.delete), ("▲", lambda: self.move(-1)), ("▼", lambda: self.move(1))):
            row.addWidget(_btn(t, f))
        lay.addLayout(row)
        tip = QLabel("Brush, eraser and polygon are in the toolbar. Polygon: click points, double-click to close "
                     "(Shift = subtract). Right-drag = window/level, wheel = slice, Ctrl+wheel = zoom.")
        tip.setWordWrap(True); tip.setStyleSheet("color:#6b7785;font-size:11px"); lay.addWidget(tip)

        g = QGroupBox("Operations (result goes into the target structure)")
        gl = QGridLayout(g)
        self.target = QComboBox(); gl.addWidget(QLabel("Target"), 0, 0); gl.addWidget(self.target, 0, 1, 1, 3)
        self.msrc = QComboBox(); self.mmm = _spin(-50, 50, 1, 5); self.mmz = _spin(-50, 50, 1, 5)
        gl.addWidget(QLabel("Margin"), 1, 0); gl.addWidget(self.msrc, 1, 1); gl.addWidget(self.mmm, 1, 2); gl.addWidget(self.mmz, 1, 3)
        gl.addWidget(_btn("Apply margin (mm, lateral / head-foot)", self.margin), 2, 0, 1, 4)
        self.ba, self.bop, self.bb = QComboBox(), QComboBox(), QComboBox()
        self.bop.addItems(["union", "intersect", "subtract", "xor"])
        gl.addWidget(QLabel("Boolean"), 3, 0); gl.addWidget(self.ba, 3, 1); gl.addWidget(self.bop, 3, 2); gl.addWidget(self.bb, 3, 3)
        gl.addWidget(_btn("Apply Boolean", self.boolean), 4, 0, 1, 4)
        self.tlo, self.thi = _spin(-1000, 3000, 0, -1000), _spin(-1000, 3000, 0, -400); self.twithin = QComboBox()
        gl.addWidget(QLabel("Threshold"), 5, 0); gl.addWidget(self.tlo, 5, 1); gl.addWidget(self.thi, 5, 2); gl.addWidget(self.twithin, 5, 3)
        gl.addWidget(_btn("Apply threshold (HU, within)", self.threshold), 6, 0, 1, 4)
        r2 = QHBoxLayout()
        for t, f, tp in (("Interpolate", self.interpolate, "Fill empty slices between contoured slices"),
                         ("Fill holes", self.fill_holes, "Fill holes slice by slice"),
                         ("Keep largest", self.largest, "Keep the largest connected part"),
                         ("Clear", self.clear, "Empty the target structure")):
            r2.addWidget(_btn(t, f, tp))
        gl.addLayout(r2, 7, 0, 1, 4)
        gl.addWidget(_btn("Body outline from CT (−350 HU)", self.auto_body), 8, 0, 1, 4)
        lay.addWidget(g)
        state.changed.connect(lambda w: self.refresh() if w in ("image", "structures") else None)

    # ------------------------------------------------------------------ table
    def refresh(self):
        st = self.state
        if st.ss is None:
            return
        self._filling = True
        ss = st.ss
        self.table.setRowCount(len(ss.structures))
        for r, s in enumerate(ss.structures):
            vis = QTableWidgetItem(); vis.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            vis.setCheckState(Qt.Checked if s.visible else Qt.Unchecked); self.table.setItem(r, 0, vis)
            col = QTableWidgetItem("  "); col.setBackground(QColor(*s.color)); col.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            col.setToolTip("Click to change the colour"); self.table.setItem(r, 1, col)
            nm = QTableWidgetItem(s.name); self.table.setItem(r, 2, nm)
            cb = QComboBox(); cb.addItems(STRUCT_TYPES); cb.setCurrentText(s.type)
            cb.currentTextChanged.connect(lambda t, s=s: (setattr(s, "type", t), st.changed.emit("structures")))
            self.table.setCellWidget(r, 3, cb)
            v = QTableWidgetItem(f"{s.volume_cc(st.image):.1f}"); v.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable); self.table.setItem(r, 4, v)
            self.table.setItem(r, 5, QTableWidgetItem("" if s.density is None else f"{s.density:g}"))
            if s.name == st.active:
                self.table.selectRow(r)
        names = ss.names()
        for cb in (self.target, self.msrc, self.ba, self.bb, self.twithin):
            keep = cb.currentText(); cb.blockSignals(True); cb.clear()
            if cb is self.twithin:
                cb.addItem("(whole image)")
            cb.addItems(names)
            if keep in names or (cb is self.twithin and keep == "(whole image)"):
                cb.setCurrentText(keep)
            elif cb is self.target and st.active:
                cb.setCurrentText(st.active)
            cb.blockSignals(False)
        self._filling = False

    def _item_changed(self, it):
        if self._filling:
            return
        st = self.state
        s = st.ss.structures[it.row()]
        if it.column() == 0:
            s.visible = it.checkState() == Qt.Checked
        elif it.column() == 2:
            new = it.text().strip()
            if new and new != s.name and st.ss.get(new) is None:
                if st.active == s.name:
                    st.active = new
                s.name = new
        elif it.column() == 5:
            t = it.text().strip()
            try:
                s.density = None if t == "" else float(t)
            except ValueError:
                s.density = None
            st.changed.emit("density")
        st.ss.version += 1
        st.changed.emit("structures")

    def _cell_clicked(self, r, c):
        if c != 1:
            return
        s = self.state.ss.structures[r]
        col = QColorDialog.getColor(QColor(*s.color), self, f"Colour of {s.name}")
        if col.isValid():
            s.color = (col.red(), col.green(), col.blue()); self.state.ss.version += 1; self.state.changed.emit("structures")

    def _selected(self):
        if self._filling:
            return
        rows = self.table.selectionModel().selectedRows()
        if rows:
            self.state.active = self.state.ss.structures[rows[0].row()].name
            self.target.setCurrentText(self.state.active)
            self.state.changed.emit("active")

    def new(self):
        st = self.state
        if st.ss is None:
            return
        name, ok = QInputDialog.getText(self, "New structure", "Name:")
        if ok and name.strip():
            try:
                st.ss.add(name.strip())
            except ValueError as e:
                QMessageBox.warning(self, "New structure", str(e)); return
            st.active = name.strip(); st.changed.emit("structures")

    def delete(self):
        st = self.state
        if not st.active:
            return
        if QMessageBox.question(self, "Delete", f"Delete {st.active}?") == QMessageBox.Yes:
            st.ss.remove(st.active); st.active = st.ss.structures[0].name if st.ss.structures else None
            st.changed.emit("structures")

    def move(self, d):
        st = self.state
        L = st.ss.structures
        i = next((k for k, s in enumerate(L) if s.name == st.active), None)
        if i is None or not (0 <= i + d < len(L)):
            return
        L[i], L[i + d] = L[i + d], L[i]
        st.ss.version += 1; st.changed.emit("structures")

    # ------------------------------------------------------------------ operations
    def _apply(self, label, fn):
        st = self.state
        name = self.target.currentText()
        s = st.begin_edit(name, label)
        if s is None:
            QMessageBox.information(self, label, "Choose a target structure."); return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            s.mask = fn(s).astype(bool)
        finally:
            QApplication.restoreOverrideCursor()
        st.end_edit()
        st.message.emit(f"{label} → {name}: {s.volume_cc(st.image):.1f} cc")

    def _mask(self, name):
        s = self.state.ss.get(name)
        return s.mask if s is not None else None

    def margin(self):
        src = self._mask(self.msrc.currentText())
        if src is None:
            return
        mz = self.mmz.value()
        self._apply("margin", lambda s: self.state.ss.margin(src.copy(), self.mmm.value(), None if mz == self.mmm.value() else mz))

    def boolean(self):
        a, b = self._mask(self.ba.currentText()), self._mask(self.bb.currentText())
        if a is None or b is None:
            return
        self._apply("Boolean", lambda s: StructureSet.boolean(a.copy(), self.bop.currentText(), b.copy()))

    def threshold(self):
        w = None if self.twithin.currentText() == "(whole image)" else self._mask(self.twithin.currentText())
        self._apply("threshold", lambda s: self.state.ss.threshold(self.tlo.value(), self.thi.value(), w))

    def interpolate(self):
        self._apply("interpolate", lambda s: self.state.ss.interpolate(s.mask))

    def fill_holes(self):
        self._apply("fill holes", lambda s: StructureSet.fill_holes(s.mask))

    def largest(self):
        self._apply("keep largest", lambda s: StructureSet.largest_component(s.mask))

    def clear(self):
        self._apply("clear", lambda s: np.zeros_like(s.mask))

    def auto_body(self):
        self._apply("body outline", lambda s: self.state.ss.external_from_threshold())


def _spin(lo, hi, dec, val=0.0):
    s = QDoubleSpinBox(); s.setRange(lo, hi); s.setDecimals(dec); s.setValue(val); s.setMaximumWidth(80)
    return s

