"""Guided exercise: VMAT-TBI following the planning protocol of the thesis (proposal and thesis draft, Chapter 3).

The values come from pytps/core/tbi_protocol.py, where each requirement is listed with its source. Values marked
[TBC] in the thesis are starting values that the student refines while planning."""
from __future__ import annotations

import numpy as np

from ..core import tbi_protocol as T
from .guide import GuideDock, _body_z

TUNED = T.TUNED_WEIGHTS
TUNED_MOD = T.TUNED_LUNG_MOD

STEPS = [
    ("1 · Phantom and CT (thesis 3.3)",
     "Anthropomorphic phantom supine, head first, whole-body CT (5 mm slices in the thesis). Here: the 90 cm "
     "practice phantom.<br><i>Clinical system:</i> import the CT, check HFS and the CT-to-density table."),
    ("2 · Structures (thesis 3.4, Table 3.3)",
     "<b>Lungs</b> = Lung_R ∪ Lung_L. <b>PTV_Body</b> = BODY contracted by 3 mm (build-up), excluding the lungs (its own name, so the PTV_TBI of the quick exercise is not changed). "
     "<b>Lungs_opt</b> = lungs contracted by 2 mm, used for optimisation so that the ribs and chest wall keep their dose "
     "(the pixels of this phantom are 4 mm, so the contraction is rounded up to one pixel, 4 mm; on a finer CT it is 2 mm). "
     "<b>PTV_A, PTV_B, PTV_C</b>: the PTV divided into three equal parts along the body, one per isocentre. "
     "<b>J_AB, J_BC</b>: junction control structures, 2 cm bands of PTV where neighbouring fields overlap."),
    ("3 · Beam arrangement (thesis 3.5.1)",
     "Three isocentres, each at the centre of its sub-volume, all with the same lateral and vertical position, so only "
     "longitudinal couch shifts are needed. Two full arcs per isocentre: clockwise 181→179° and counter-clockwise "
     "179→181°, 6 MV, X jaws ±20 cm. The Y jaws (along the body) cover the sub-volume plus the overlap region: "
     "neighbouring fields overlap by <b>2.0 cm</b> (proposal: junctions up to 2.0 cm). Field length ≤ 40 cm (Agility). "
     "Watch the junction labels in the coronal and sagittal views."),
    ("4 · Prescription (thesis 3.5.2)",
     "12 Gy in 6 fractions of 2 Gy to PTV_Body. The normalisation is still to be confirmed in the thesis; here the mean "
     "PTV dose is set to 12 Gy. Dose grid 8 mm: the teaching pencil-beam engine on a 90 cm body (the thesis uses "
     "Monaco Monte Carlo with a 0.3 cm grid [TBC])."),
    ("5 · Cost functions (thesis Table 3.4)",
     "Types and doses of Table 3.4: PTV_Body target penalty 12 Gy (95 %); PTV_Body quadratic overdose 13.2 Gy (RMS 0.3 Gy); "
     "PTV_A/B/C target penalty 12 Gy; Lungs_opt parallel 8 Gy; Lungs_opt quadratic overdose 10 Gy; BODY maximum 13.5 Gy; "
     "J_AB and J_BC quadratic overdose 12.6 Gy.<br>"
     "<b>Refined in PyTPS</b> (the thesis says the starting values are refined during planning): with the starting "
     "value of 25 % mean organ damage [TBC] the lungs were spared far below their limit (mean 7 Gy) and the PTV coverage "
     "was only 89 %; with <b>70 %</b> and the weights PTV 2, sub-volumes 1, PTV overdose 4, lungs 1, BODY maximum 3, "
     "junctions 4 the objectives are met. Try the starting values yourself to see the trade-off."),
    ("6 · Optimisation (thesis 3.5.3)",
     "All six arcs are optimised together, so the optimiser sees the junctions as one dose distribution. Stage 1 "
     "(fluence, 80 iterations) then Stage 2 (apertures, 20 iterations): <b>8 apertures per 8° sector</b>, fluence "
     "smoothing Medium, mean dose rate 250 MU/min (proposal). Fewer apertures (3 per 15°) lost about 4 % of PTV coverage "
     "in the conversion to apertures. About 6–8 minutes here."),
    ("7 · Evaluation (thesis Table 3.5 and acceptance checklist)",
     "Objectives: PTV V90% (≥ 10.8 Gy) ≥ 95 %; mean lung dose ≤ 10 Gy; dose within ±10 % of the prescription along the "
     "body axis (Profile tab); D2% and D98% reported (examples in the thesis: D2% < 110 %, D98% > 90 % [TBC]); no hot "
     "spot above 110–115 % in the junctions [TBC]. Result of this protocol in PyTPS: V90% 95.3 %, mean lung dose 9.9 Gy, "
     "D2% 110 %, 96 % of the midline within ±10 %; not met: D98% 87 % (example > 90 %) and a hot spot of 117 % in the "
     "head–thorax junction (J_AB). Compare with the quick exercise plan in Evaluation ▸ Compare with."),
]

INTRO = ("<b>VMAT-TBI · thesis protocol</b>: the planning steps and values of the thesis proposal and of Chapter 3 of the "
         "thesis draft (Monaco on Elekta Versa HD in the thesis; the generic teaching engine here). The plan is saved as "
         "<b>TBI thesis protocol</b>, next to any other plan. Values marked [TBC] are still to be confirmed in the thesis.")


class ProtocolGuideDock(GuideDock):
    TITLE, NAME, INTRO, STEPS = "Guided exercise: VMAT-TBI thesis protocol", "guide_protocol", INTRO, STEPS
    PLAN_NAME = "TBI thesis protocol"

    def _plan(self):
        """The protocol plan: created as a new plan (other plans are kept), selected as the current plan."""
        from ..core.plan import Plan
        st = self.st
        p = next((q for q in st.plans if q.name == self.PLAN_NAME), None)
        if p is None:
            p = Plan(self.PLAN_NAME)
            st.plans.append(p)
        st.plan = p
        return p

    def run(self, k):
        w, st = self.w, self.st
        try:
            if k == 0:
                if st.image is None or st.ss is None or st.ss.external() is None or (lambda z: z[1] - z[0])(_body_z(st)) < 800:
                    w.patient.load_phantom("Whole body 90 cm (TBI)")
            elif k == 1:
                self.layout = T.make_structures(st.ss)
                st.changed.emit("structures")
            elif k == 2:
                lay = getattr(self, "layout", None) or T.layout(st.ss)
                p = self._plan()
                p.beams = T.make_beams(st.ss, lay); p.beam_dose.clear(); p.dose = None
                st.cur_beam = p.beams[0].name; st.cp_index = 0
                st.changed.emit("plans"); st.changed.emit("plan")
                w.show_planning(0)
            elif k == 3:
                p = self._plan()
                p.rx.dose, p.rx.fractions, p.rx.target, p.rx.method, p.rx.percent = T.RX, T.FX, T.PTV, "mean", 100.0
                w.rx_panel.refresh(); w.rx_panel.grid.setValue(T.GRID_MM); w.show_planning(1)
            elif k == 4:
                lay = getattr(self, "layout", None) or T.layout(st.ss)
                self._plan().costs = T.costs(lay, lung_mod=TUNED_MOD, weights=TUNED)
                st.changed.emit("costs"); w.show_planning(2)
            elif k == 5:
                self._plan()
                o = w.opt_panel
                s = T.settings()
                o.it1.setValue(s.iterations); o.it2.setValue(s.stage2_iterations); o.arcsp.setValue(s.arc_spacing)
                o.aps.setValue(s.vmat_apertures); o.rate.setValue(T.DOSE_RATE); o.smooth.setCurrentText("Medium")
                o.levels.setValue(s.levels); o.maxseg.setValue(s.max_segments); o.minarea.setValue(s.min_area)
                o.minmu.setValue(s.min_mu); o.layer.setChecked(False)
                w.show_planning(3)
                o.both()
            elif k == 6:
                ev = w.evaluation
                lay = getattr(self, "layout", None) or T.layout(st.ss)
                ev.goal_list = [(T.PTV, "V", 0.9 * T.RX, ">=", 95.0), ("Lungs", "Dmean", 0.0, "<=", 10.0),
                                (T.PTV, "D", 2.0, "<=", 1.1 * T.RX), (T.PTV, "D", 98.0, ">=", 0.9 * T.RX)]
                for (na, *_), (nb, *_) in zip(lay[:-1], lay[1:]):
                    ev.goal_list.append((f"J_{na}{nb}", "D", 0.1, "<=", 1.15 * T.RX))
                st.set_cursor(np.array([0.0, 30.0, st.cursor[2]]))
                w.work.setCurrentWidget(w.evaluation); ev.refresh()
                w.lower.setCurrentWidget(w.profile); w.profile.axis = "z"; w.profile.update()
        except Exception as e:
            self._say(k, False, f"Could not do this step: {e}"); return
        self.check(k)

    def check(self, k):
        st = self.st
        if st.image is None:
            self._say(k, False, "Load the phantom first (step 1)."); return
        p = next((q for q in st.plans if q.name == self.PLAN_NAME), None)
        ss = st.ss
        if k == 0:
            z0, z1 = _body_z(st)
            ok = (z1 - z0) > 800 and st.image.orientation == "HFS"
            self._say(k, ok, f"Body length {(z1 - z0) / 10:.0f} cm, position {st.image.orientation}.")
        elif k == 1:
            need = ["Lungs", "Lungs_opt", T.PTV, "PTV_A", "PTV_B", "PTV_C", "J_AB", "J_BC"]
            miss = [n for n in need if ss.get(n) is None or not ss.get(n).mask.any()]
            ptv = ss.get(T.PTV)
            ok = not miss and ptv.type == "PTV" and not (ptv.mask & ss.get("Lungs").mask).any()
            self._say(k, ok, (f"{T.PTV} %.1f L (no lung voxels), 3 sub-volumes and 2 junction bands." % (ptv.volume_cc(st.image) / 1000))
                      if ok else f"Missing or wrong: {', '.join(miss) or T.PTV + ' must exclude the lungs'}")
        elif k == 2:
            if p is None or not p.beams:
                self._say(k, False, f"No beams in the plan '{self.PLAN_NAME}' yet."); return
            G = {}
            for b in p.beams:
                G.setdefault(round(float(b.iso[2]), 1), []).append(b)
            xy = {(round(float(b.iso[0]), 1), round(float(b.iso[1]), 1)) for b in p.beams}
            ov = T.overlaps(p.beams)
            lens = [max(b.y2 for b in bs) - min(b.y1 for b in bs) for bs in G.values()]
            arcs = all(sum(b.kind == "ARC" for b in bs) >= 2 and {b.arc_dir for b in bs} >= {"CW", "CCW"} for bs in G.values())
            ok = len(G) == 3 and len(xy) == 1 and arcs and all(0 < o <= 20.05 for o in ov) and max(lens) <= 400.5
            self._say(k, ok, f"{len(G)} isocentres, same x/y: {'yes' if len(xy) == 1 else 'no'}, CW+CCW arcs: {'yes' if arcs else 'no'}, "
                             f"overlaps {', '.join(f'{o / 10:.1f} cm' for o in ov)} (≤ 2.0 cm), field lengths "
                             f"{', '.join(f'{x / 10:.1f}' for x in lens)} cm (≤ 40).")
        elif k == 3:
            ok = p is not None and abs(p.rx.dose - T.RX) < 1e-6 and p.rx.fractions == T.FX and p.rx.target == T.PTV
            self._say(k, ok, f"{p.rx.dose:g} Gy in {p.rx.fractions} fractions to {p.rx.target}, normalised to the {p.rx.method}." if p else "No plan.")
        elif k == 4:
            have = {(c.structure, c.type) for c in (p.costs if p else []) if c.on}
            need = {(T.PTV, "Target Penalty"), (T.PTV, "Quadratic Overdose"), ("Lungs_opt", "Parallel"),
                    ("Lungs_opt", "Quadratic Overdose"), ("BODY", "Maximum Dose"), ("J_AB", "Quadratic Overdose"),
                    ("J_BC", "Quadratic Overdose")} | {(f"PTV_{n}", "Target Penalty") for n in "ABC"}
            miss = sorted(need - have)
            ok = not miss
            wtxt = ", ".join(f"{c.structure} {c.type} {c.dose:g} Gy w {c.weight:g}" for c in (p.costs if p else []))
            self._say(k, ok, ("Cost functions of Table 3.4: " + wtxt) if ok else "Missing: " + "; ".join(f"{a} {b}" for a, b in miss))
        elif k == 5:
            ok = p is not None and p.dose is not None and all(b.cps for b in p.beams if b.mlc_mode == "optimised")
            self._say(k, ok, f"Optimised: {sum(b.mu for b in p.beams):.0f} MU per fraction." if ok else "Run Stage 1 and Stage 2.")
        elif k == 6:
            if p is None or p.dose is None or st.engine is None:
                self._say(k, False, "No dose yet."); return
            lay = getattr(self, "layout", None) or T.layout(ss)
            r = T.evaluate(p, st.engine, lay)
            jt = "; ".join(f"{n} max {r[n + '_max']:.2f} Gy" for n in (f"J_{a[0]}{b[0]}" for a, b in zip(lay[:-1], lay[1:])) if n + "_max" in r)
            self._say(k, r["ok"], f"PTV V90% {r['V90']:.1f} % (≥ 95), mean lung dose {r['lung_mean']:.2f} Gy (≤ 10), "
                                  f"D2% {r['D2']:.2f} Gy ({100 * r['D2'] / T.RX:.0f} %), D98% {r['D98']:.2f} Gy "
                                  f"({100 * r['D98'] / T.RX:.0f} %); {jt}. " +
                      ("Objectives met." if r["ok"] else "Not all objectives met: adjust the cost functions and optimise again."))
