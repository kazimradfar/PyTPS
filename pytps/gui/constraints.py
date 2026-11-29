"""Dose constraints for organs at risk (menu bar ▸ Constraints): a reference table that can be added as clinical goals.

Typical values for conventional fractionation (1.8-2 Gy per fraction) from QUANTEC (Int J Radiat Oncol Biol Phys
2010;76(3 Suppl)) and common practice. They are teaching values: every department follows its own protocol.
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from .plan_templates import TEMPLATES, template_text

QUANTEC = "QUANTEC 2010"
COMMON = "common practice"

# (site, organ, aliases, metric, x, op, limit, endpoint, source)
#   metric: Dmax / Dmean (limit in Gy), V (volume % receiving >= x Gy), D (dose to x % of the volume, Gy),
#           info (shown only; e.g. absolute volumes in cc)
CONSTRAINTS = [
    ("CNS", "Brain", ["brain"], "Dmax", 0, "<=", 60, "symptomatic necrosis < 3 %", QUANTEC),
    ("CNS", "Brainstem", ["brainstem"], "Dmax", 0, "<=", 54, "neuropathy or necrosis < 5 %", QUANTEC),
    ("CNS", "Spinal cord", ["spinalcord", "cord"], "Dmax", 0, "<=", 45,
     "myelopathy; QUANTEC: 50 Gy gives about 0.2 %", COMMON),
    ("CNS", "Optic nerves / chiasm", ["opticnerve", "opticchiasm", "chiasm"], "Dmax", 0, "<=", 55,
     "optic neuropathy < 3 %", QUANTEC),
    ("CNS", "Cochlea", ["cochlea"], "Dmean", 0, "<=", 45, "sensorineural hearing loss < 30 %", QUANTEC),
    ("CNS", "Lens", ["lens"], "Dmax", 0, "<=", 7, "cataract (limits vary, 5-10 Gy)", COMMON),
    ("Head and neck", "Parotid (each)", ["parotid"], "Dmean", 0, "<=", 25,
     "xerostomia < 20 % (both glands < 25 Gy, or one gland < 20 Gy)", QUANTEC),
    ("Head and neck", "Pharyngeal constrictors", ["pharyngealconstrictors", "constrictors", "pcm"], "Dmean", 0, "<=",
     50, "dysphagia and aspiration < 20 %", QUANTEC),
    ("Head and neck", "Larynx", ["larynx"], "Dmean", 0, "<=", 44, "laryngeal oedema < 20 %", QUANTEC),
    ("Head and neck", "Larynx", ["larynx"], "Dmax", 0, "<=", 66, "vocal dysfunction < 20 %", QUANTEC),
    ("Head and neck", "Mandible", ["mandible"], "Dmax", 0, "<=", 70, "osteoradionecrosis", COMMON),
    ("Head and neck", "Brachial plexus", ["brachialplexus"], "Dmax", 0, "<=", 66, "brachial plexopathy", COMMON),
    ("Thorax", "Lungs (both, minus target)", ["lungs", "lungtotal", "lungstotal", "lungsgtv", "lungsptv"], "V", 20,
     "<=", 30, "symptomatic pneumonitis <= 20 %", QUANTEC),
    ("Thorax", "Lungs (both, minus target)", ["lungs", "lungtotal", "lungstotal", "lungsgtv", "lungsptv"], "Dmean", 0,
     "<=", 20, "symptomatic pneumonitis <= 20 %", QUANTEC),
    ("Thorax", "Lungs (both, minus target)", ["lungs", "lungtotal", "lungstotal", "lungsgtv", "lungsptv"], "V", 5,
     "<=", 65, "low-dose bath (pneumonitis)", COMMON),
    ("Thorax", "Heart", ["heart"], "Dmean", 0, "<=", 26, "pericarditis < 15 %", QUANTEC),
    ("Thorax", "Heart", ["heart"], "V", 30, "<=", 46, "pericarditis < 15 %", QUANTEC),
    ("Thorax", "Heart", ["heart"], "V", 25, "<=", 10, "long-term cardiac mortality < 1 %", QUANTEC),
    ("Thorax", "Oesophagus", ["esophagus", "oesophagus"], "Dmean", 0, "<=", 34,
     "acute oesophagitis grade >= 3 in 5-20 %", QUANTEC),
    ("Thorax", "Oesophagus", ["esophagus", "oesophagus"], "V", 50, "<=", 40, "oesophagitis grade >= 2", QUANTEC),
    ("Abdomen", "Liver (minus GTV)", ["liver", "livergtv", "liverptv"], "Dmean", 0, "<=", 30,
     "radiation-induced liver disease < 5 % (28 Gy with liver disease)", QUANTEC),
    ("Abdomen", "Kidneys (both)", ["kidneys", "kidneytotal", "kidneystotal"], "Dmean", 0, "<=", 18,
     "clinical renal dysfunction < 5 %", QUANTEC),
    ("Abdomen", "Kidneys (both)", ["kidneys", "kidneytotal", "kidneystotal"], "V", 20, "<=", 32,
     "clinical renal dysfunction < 5 %", QUANTEC),
    ("Abdomen", "Stomach", ["stomach"], "D", 100, "<=", 45, "ulceration < 7 %", QUANTEC),
    ("Abdomen", "Small bowel (loops)", ["smallbowel", "bowel"], "info", 15, "<=", 120,
     "V15 < 120 cc (grade >= 3 toxicity < 10 %)", QUANTEC),
    ("Abdomen", "Small bowel (peritoneal cavity)", ["peritonealcavity", "bowelbag"], "info", 45, "<=", 195,
     "V45 < 195 cc (grade >= 3 toxicity < 10 %)", QUANTEC),
    ("Pelvis", "Rectum", ["rectum"], "V", 50, "<=", 50, "late rectal toxicity grade >= 2 < 15 %", QUANTEC),
    ("Pelvis", "Rectum", ["rectum"], "V", 60, "<=", 35, "late rectal toxicity grade >= 2 < 15 %", QUANTEC),
    ("Pelvis", "Rectum", ["rectum"], "V", 65, "<=", 25, "late rectal toxicity grade >= 2 < 15 %", QUANTEC),
    ("Pelvis", "Rectum", ["rectum"], "V", 70, "<=", 20, "late rectal toxicity grade >= 2 < 15 %", QUANTEC),
    ("Pelvis", "Rectum", ["rectum"], "V", 75, "<=", 15, "late rectal toxicity grade >= 2 < 15 %", QUANTEC),
    ("Pelvis", "Bladder", ["bladder"], "V", 65, "<=", 50, "late bladder toxicity (prostate RT)", QUANTEC),
    ("Pelvis", "Bladder", ["bladder"], "V", 70, "<=", 35, "late bladder toxicity (prostate RT)", QUANTEC),
    ("Pelvis", "Bladder", ["bladder"], "V", 75, "<=", 25, "late bladder toxicity (prostate RT)", QUANTEC),
    ("Pelvis", "Bladder", ["bladder"], "V", 80, "<=", 15, "late bladder toxicity (prostate RT)", QUANTEC),
    ("Pelvis", "Penile bulb", ["penilebulb", "bulb"], "Dmean", 0, "<=", 52.5, "severe erectile dysfunction",
     QUANTEC),
    ("Pelvis", "Femoral heads", ["femoralhead", "femoralheads", "femurhead", "femur"], "V", 50, "<=", 5,
     "femoral head necrosis", COMMON),
    ("TBI", "Lungs (TBI, 12 Gy in 6 fractions)", ["lungs", "lungtotal", "lungstotal"], "Dmean", 0, "<=", 10,
     "interstitial pneumonitis (limits vary, 8-10 Gy)", COMMON),
]

SITES = ["All sites", "CNS", "Head and neck", "Thorax", "Abdomen", "Pelvis", "TBI"]
NOTE = ("Typical limits for conventional fractionation (1.8-2 Gy per fraction), from QUANTEC (Int J Radiat Oncol "
        "Biol Phys 2010;76(3 Suppl)) and common practice. Departments use their own protocols; for teaching only, "
        "not for clinical use.")


def constraint_text(c) -> str:
    _, _, _, metric, x, op, lim, endpoint, _ = c
    o = "≤" if op == "<=" else "≥"
    if metric == "Dmax":
        return f"Dmax {o} {lim:g} Gy"
    if metric == "Dmean":
        return f"Dmean {o} {lim:g} Gy"
    if metric == "V":
        return f"V{x:g}Gy {o} {lim:g} %"
    if metric == "D":
        return f"D{x:g}% {o} {lim:g} Gy"
    return f"V{x:g}Gy {o} {lim:g} cc"


def _norm(name: str) -> str:
    return re.sub(r"[\s_\-.]+", "", name.lower())


SIDES = ("", "l", "r", "left", "right", "lt", "rt", "1", "2", "s", "sx", "dx")


def matching_structures(aliases, names) -> list[str]:
    """Structures whose name is one of the aliases, optionally with a side suffix (Parotid_L, Lens R ...)."""
    out = []
    for n in names:
        k = _norm(n)
        if any(k.startswith(a) and k[len(a):] in SIDES for a in aliases):
            out.append(n)
    return out


def goals_for(c, names) -> list[tuple]:
    """Clinical goals (structure, metric, x, op, limit) of one constraint for the structures present."""
    _, _, aliases, metric, x, op, lim, _, _ = c
    if metric == "info":
        return []
    return [(n, metric, float(x), op, float(lim)) for n in matching_structures(aliases, names)]


class ConstraintsDialog(QDialog):
    COLS = ["Site", "Organ", "Constraint", "Endpoint", "Source", "In this patient"]

    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.setWindowTitle("Constraints and plan templates")
        self.resize(1000, 600)
        outer = QVBoxLayout(self)
        self.tabs = QTabWidget(); outer.addWidget(self.tabs, 1)
        page = QWidget(); lay = QVBoxLayout(page)
        self.tabs.addTab(page, "Constraints")
        top = QHBoxLayout()
        top.addWidget(QLabel("Site"))
        self.site = QComboBox(); self.site.addItems(SITES); self.site.currentIndexChanged.connect(self.fill)
        top.addWidget(self.site)
        top.addWidget(QLabel("Search"))
        self.search = QLineEdit(); self.search.setPlaceholderText("organ name, e.g. lung")
        self.search.textChanged.connect(self.fill); top.addWidget(self.search, 1)
        lay.addLayout(top)
        self.table = QTableWidget(0, len(self.COLS)); self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        h = self.table.horizontalHeader()
        for i in range(len(self.COLS)):
            h.setSectionResizeMode(i, QHeaderView.Stretch if self.COLS[i] == "Endpoint" else QHeaderView.ResizeToContents)
        lay.addWidget(self.table, 1)
        note = QLabel(NOTE); note.setWordWrap(True); note.setStyleSheet("color:#6b7785;font-size:11px")
        lay.addWidget(note)
        row = QHBoxLayout()
        add = QPushButton("Add selected as clinical goals")
        add.setToolTip("Adds the selected constraints to Evaluation ▸ Clinical goals for the matching structures")
        add.clicked.connect(self.add_goals)
        row.addWidget(add); row.addStretch(1)
        lay.addLayout(row)
        self.tabs.addTab(self._templates_page(), "Plan templates")
        close = QPushButton("Close"); close.clicked.connect(self.close)
        bottom = QHBoxLayout(); bottom.addStretch(1); bottom.addWidget(close); outer.addLayout(bottom)
        self.rows = []
        self.fill()

    def _templates_page(self):
        """How to make a teaching plan for each case, as plain text (list of cases on the left)."""
        page = QWidget(); lay = QHBoxLayout(page)
        self.cases = QListWidget(); self.cases.addItems(list(TEMPLATES)); self.cases.setMaximumWidth(290)
        self.template = QPlainTextEdit(); self.template.setReadOnly(True)
        f = QFont("Consolas"); f.setStyleHint(QFont.Monospace); f.setPointSizeF(9.5); self.template.setFont(f)
        self.template.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.cases.currentTextChanged.connect(lambda n: self.template.setPlainText(template_text(n)) if n else None)
        right = QVBoxLayout(); right.addWidget(self.template, 1)
        copy = QPushButton("Copy text"); copy.setToolTip("Copy this template to the clipboard")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(self.template.toPlainText()))
        r = QHBoxLayout(); r.addStretch(1); r.addWidget(copy); right.addLayout(r)
        lay.addWidget(self.cases); lay.addLayout(right, 1)
        self.cases.setCurrentRow(0)
        return page

    def show_template(self, name):
        self.tabs.setCurrentIndex(1)
        items = self.cases.findItems(name, Qt.MatchExactly)
        if items:
            self.cases.setCurrentItem(items[0])

    def _names(self):
        ss = getattr(self.window_.state, "ss", None)
        return ss.names() if ss is not None else []

    def fill(self):
        site, q = self.site.currentText(), _norm(self.search.text())
        names = self._names()
        self.rows = [c for c in CONSTRAINTS if (site == SITES[0] or c[0] == site) and (not q or q in _norm(c[1]))]
        self.table.setRowCount(len(self.rows))
        for r, c in enumerate(self.rows):
            found = matching_structures(c[2], names)
            vals = [c[0], c[1], constraint_text(c), c[7], c[8],
                    ", ".join(found) if found else ("(volume in cc: read from the DVH)" if c[3] == "info" else "–")]
            for k, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if k == 2:
                    f = it.font(); f.setBold(True); it.setFont(f)
                self.table.setItem(r, k, it)

    def selected(self):
        return [self.rows[i.row()] for i in self.table.selectionModel().selectedRows()]

    def add_goals(self):
        ev = getattr(self.window_, "evaluation", None)
        chosen = self.selected()
        if ev is None or not chosen:
            QMessageBox.information(self, "Constraints", "Select one or more rows first."); return
        names = self._names()
        added, missing = 0, []
        for c in chosen:
            gs = goals_for(c, names)
            if not gs and c[3] != "info":
                missing.append(c[1])
            for g in gs:
                if g not in ev.goal_list:
                    ev.goal_list.append(g); added += 1
        ev.refresh()
        msg = f"{added} clinical goal(s) added (Evaluation tab)."
        if missing:
            msg += ("\n\nNo matching structure for: " + ", ".join(sorted(set(missing)))
                    + ".\nFor 'both lungs' or 'both kidneys' make one structure first (Contouring ▸ Boolean union), "
                      "e.g. Lungs = Lung_L + Lung_R.")
        self.window_.state.message.emit(msg.splitlines()[0])
        QMessageBox.information(self, "Constraints", msg)
