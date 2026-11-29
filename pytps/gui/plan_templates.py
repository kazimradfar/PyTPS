"""Plan templates (menu bar ▸ Constraints ▸ Plan templates): how to make a teaching plan for each case, in plain text.

Typical 3D conformal teaching plans after published trials and protocols. The step names are those of PyTPS.
Departments use their own protocols; these texts are for learning the planning workflow only.
"""

COMMON_STEPS = """How to do it in PyTPS
1. Patient: load the phantom or your DICOM case.
2. Contouring: check the target (GTV/CTV) and organs; make the PTV with Operations ▸ Margin; make combined organs
   (e.g. Lungs = Lung_L + Lung_R) with Operations ▸ Boolean.
3. Plans ▸ New plan, then Plans ▸ Rename plan (one plan per idea, so you can compare them).
4. Planning ▸ Prescription: total dose, fractions, target (the PTV), normalise to "mean" (PTV mean = prescription).
5. Planning ▸ Beams: Add beam for each field, Planning ▸ Isocentre to target centre, gantry / collimator angles,
   MLC "conformal" to the PTV with a 5-8 mm margin, jaws open enough not to cut the PTV.
6. Calculate dose (F5). Look at the dose colour wash in all three views and at the DVH.
7. Constraints: select the rows for this site and press "Add selected as clinical goals"; check them in Evaluation.
8. Improve: beam angles, weights, wedges; recalculate and compare plans (Evaluation ▸ Compare with).
9. Evaluation: PTV V95 % >= 95 %, maximum <= 107 % (ICRU 50/62); all organ goals met; PDF report.
"""

TEMPLATES = {
    "Getting started: single field in water": """Case: Water phantom 30 cm (Patient ▸ Practice phantoms).
Aim: understand depth dose, field size, MU and normalisation before a patient plan.

Prescription: 2 Gy at the isocentre, 1 fraction (normalise to "isocentre").
Target: none needed; place the isocentre 10 cm deep on the central axis.
Beam: one field, gantry 0, 6X, jaws 10 x 10 cm, MLC open, SSD 90 cm (isocentre 10 cm deep).

Things to try
- Change 6X to 10X: the depth of the maximum dose moves deeper and the exit dose rises.
- Change the field size to 5 x 5 and 20 x 20 cm: MU per Gy changes (output factor, scatter).
- Add the opposed field (Planning ▸ Add opposed beam): the dose along the axis becomes flat (Profile tab).
- Add a 30 degree wedge: the isodoses tilt.
""",
    "Prostate (pelvis), 3D conformal": """Case: Pelvis (prostate) phantom, or a pelvis CT with prostate, rectum, bladder and femoral heads.
Reference: RTOG 0415 (Lee WR et al., J Clin Oncol 2016;34:2325-2332), conventional arm.

Prescription: 73.8 Gy in 41 fractions (1.8 Gy) to the PTV. (Moderate hypofractionation in the same trial:
70 Gy in 28 fractions.)
Volumes: CTV = prostate (with the proximal seminal vesicles for higher risk). PTV = CTV + 5-10 mm, often
smaller posteriorly (5 mm) to spare the rectum.
Beams (choose one):
- Four-field box: gantry 0, 90, 180, 270; 10X or 15X; MLC conformal to the PTV, 7 mm.
- Six fields: 0, 45, 90, 270, 315 plus 180, or a 5-field fan avoiding the direct posterior field.
Weights: start equal; lower the posterior field if the rectum is high; laterals carry most of the dose in a
large patient.
Organ goals (Constraints ▸ Pelvis): rectum V50 <= 50 %, V60 <= 35 %, V65 <= 25 %, V70 <= 20 %, V75 <= 15 %;
bladder V65 <= 50 %, V70 <= 35 %, V75 <= 25 %, V80 <= 15 %; femoral heads V50 <= 5 %; penile bulb mean <= 52.5 Gy.
Check: PTV V95 % >= 95 %; the hot spot inside the PTV, not in the rectum.
""",
    "Lung (thorax), 3D conformal": """Case: Thorax (lung tumour) phantom, or a thorax CT (e.g. a public lung case).
Reference: RTOG 0617 standard arm (Bradley JD et al., Lancet Oncol 2015;16:187-199): 60 Gy in 30 fractions with
chemotherapy.

Prescription: 60 Gy in 30 fractions (2 Gy) to the PTV.
Volumes: GTV = tumour and involved nodes; CTV = GTV + 5-8 mm inside the lung (not into bone or heart unless
invaded); with a 4D CT an ITV first. PTV = CTV (or ITV) + 5-10 mm.
Make "Lungs" = Lung_L + Lung_R (Operations ▸ Boolean), ideally minus the PTV, for the lung goals.
Beams: 3-5 coplanar fields, 6X (less penumbra widening in lung than 10X). For example an anterior and a posterior
oblique pair angled away from the cord, plus a field from the tumour side. Avoid fields through the other lung.
A two-phase plan (AP/PA to about 40 Gy, then off-cord obliques) keeps the cord low.
Organ goals: lungs V20 <= 37 % (RTOG 0617; QUANTEC: V20 <= 30-35 %), mean lung dose <= 20 Gy; cord maximum
<= 50.5 Gy (RTOG 0617; 45 Gy in many departments); oesophagus mean <= 34 Gy; heart V30 <= 46 %, mean <= 26 Gy
and as low as possible.
Check: PTV V95 % >= 95 %; lungs V5 and the heart dose when you add fields.
""",
    "Oesophagus, 3D conformal": """Case: a thorax CT with the oesophagus contoured (or the thorax phantom).
References: CROSS (van Hagen P et al., N Engl J Med 2012;366:2074-2084): 41.4 Gy in 23 fractions before surgery;
definitive chemoradiotherapy 50.4 Gy in 28 fractions (INT 0123 / RTOG 94-05, Minsky BD et al., J Clin Oncol
2002;20:1167-1174).

Prescription: 50.4 Gy in 28 fractions (1.8 Gy) definitive, or 41.4 Gy in 23 fractions before surgery.
Volumes: GTV = tumour and nodes; CTV = GTV + 3-4 cm up and down along the oesophagus and 1 cm radially, kept
inside anatomy; PTV = CTV + 5-10 mm (more head-foot for distal tumours).
Beams: anterior (0) plus two posterior obliques (about 130 and 230), 10X; or AP/PA to about 40 Gy, then off-cord
obliques. MLC conformal to the PTV, 8 mm; jaws open enough for the whole PTV length.
Organ goals: lungs V20 <= 20-25 % (stricter than for lung cancer, surgery may follow), mean <= 15-20 Gy;
heart mean <= 26-30 Gy, V30 <= 46 %; cord maximum <= 45 Gy; liver mean <= 25-30 Gy (distal); kidneys V20 <= 30 %.
Check: PTV V95 % >= 95 %, maximum <= 107 %. Moving the obliques away from the cord lowers the cord dose but
raises the lung dose: compare both plans.
""",
    "Breast (left), tangential fields": """Case: Breast (left) phantom.
References: START B (START Trialists' Group, Lancet 2008;371:1098-1107): 40 Gy in 15 fractions;
FAST-Forward (Murray Brunt A et al., Lancet 2020;395:1613-1626): 26 Gy in 5 fractions; 50 Gy in 25 fractions is
the older standard.

Prescription: 40 Gy in 15 fractions (2.67 Gy) to the whole breast (PTV = breast tissue, cropped 5 mm under the
skin for evaluation).
Beams: two tangential fields, medial and lateral, 6X (10X or a mix for a large breast).
- Find the angle in the beam's-eye view so the posterior edges of both fields line up (no lung "step"); for a
  left breast roughly gantry 300-310 (medial) and 120-130 (lateral), opposed by about 180 degrees.
- Half-beam block: set the jaw at the isocentre on the posterior side (X or Y = 0) so the posterior edge does not
  diverge into the lung.
- Flash: open the anterior edge 2 cm beyond the skin to cover breathing and swelling.
- Wedges 15-30 degrees with the thick end anterior (toward the nipple), or a field-in-field (a copy of the field
  with a few % of the weight and the hot area shielded by the MLC).
Organ goals: heart mean as low as possible (often below 2-4 Gy for a left breast; shield the heart with the MLC
if it enters the field); ipsilateral lung V20 <= 15-20 % (for 50 Gy in 25 fractions), central lung distance
2-3 cm.
Check: breast V95 % >= 90-95 %, maximum <= 107-110 %; the dose colour wash in several transverse slices.
""",
    "Head and neck, 3D conformal": """Case: Head and neck phantom, or a public head and neck CT.
Note: the standard today is IMRT or VMAT, which spares the parotids (PARSPORT, Nutting CM et al., Lancet Oncol
2011;12:127-136). Use Planning ▸ IMRT constraints and Optimisation for that. The 3D plan below is the classic
technique, good for learning field matching and cord limits.

Prescription: 70 Gy in 35 fractions (2 Gy) to the primary and involved nodes; 50-54 Gy to elective neck.
Phase 1 (to 44-46 Gy): parallel-opposed lateral fields (90 and 270), 6X, covering primary and upper neck, the
cord inside the field; a matched anterior lower-neck field (gantry 0) with the upper jaw at the isocentre
(half-beam block) so the two fields meet without overlap.
Phase 2 (to 70 Gy): off-cord laterals: move the posterior border in front of the cord (about 1 cm in front of
the vertebral body edge). The posterior neck behind it was classically treated with electrons, which PyTPS does
not model.
Organ goals: cord maximum <= 45 Gy; brainstem maximum <= 54 Gy; parotid mean <= 25 Gy (one gland < 20 Gy);
mandible maximum <= 70 Gy; larynx mean <= 44 Gy; pharyngeal constrictors mean <= 50 Gy.
Check: make Phase 1 and Phase 2 as two plans and add them with Plans ▸ Plan sum; check the cord in the sum.
""",
    "Rectum (pre-operative), 3D conformal": """Case: a pelvis CT (or the pelvis phantom, using the PTV as the target).
Reference: German rectal cancer trial (Sauer R et al., N Engl J Med 2004;351:1731-1740): 50.4 Gy in 28 fractions
before surgery with chemotherapy; short course 25 Gy in 5 fractions is the other common schedule.

Prescription: 45 Gy in 25 fractions to the pelvis PTV, then a 5.4 Gy boost in 3 fractions to the tumour (50.4 Gy).
Volumes: CTV = rectum with the tumour, mesorectum, presacral and internal iliac nodes; PTV = CTV + 7-10 mm.
Beams: three fields, posterior (180) and two laterals (90, 270), 10X or 15X, patient prone if possible
(belly board moves small bowel out). Wedges 30-45 degrees on the laterals, thick end posterior.
Organ goals: small bowel (peritoneal cavity) V45 < 195 cc - read with DVH ▸ Volume cc; bladder; femoral heads
V50 <= 5 %.
Check: PTV V95 % >= 95 %; hot spot posterior; the bowel dose in cc.
""",
    "Whole brain, opposed laterals": """Case: Head and neck phantom (brain part) or a head CT.
Common palliative schedules: 30 Gy in 10 fractions or 20 Gy in 5 fractions.

Prescription: 30 Gy in 10 fractions, normalised to the isocentre (midline) or to the PTV mean.
Volume: whole brain (CTV = brain), PTV = brain + 3-5 mm; the field covers the skull base and down to C1/C2.
Beams: two parallel-opposed laterals (90 and 270), 6X. Shape the MLC around the skull with 1 cm flash, block the
face. Turn the collimator (or move the anterior edge) to keep the lenses out of the beam; a small couch or
collimator angle makes the anterior edges of both fields line up behind the eyes.
Organ goals: lenses maximum as low as possible (below 7 Gy is a common aim); eyes.
Check: dose homogeneity in the midline; the lenses outside the 50 % isodose.
""",
    "Total body irradiation (TBI), VMAT": """Case: Whole body 90 cm (TBI) phantom.
Common schedule: 12 Gy in 6 fractions (2 Gy twice a day), lung mean dose limited (often 8-10 Gy).

Use Help ▸ Guided exercise: VMAT-TBI: it builds three isocentres along the body, arcs at each, the junctions
between fields, lung sparing, optimisation and the check of the dose along the body (Profile tab, head-foot).
Organ goals: lungs mean <= 10 Gy (common practice); body coverage V90 % >= 95 %; even dose at the junctions.
""",
}

SOURCES = """Where to read more (free or widely available)
- ICRU Reports 50, 62 and 83: definitions of GTV, CTV, ITV, PTV and how to prescribe and report dose.
- QUANTEC: Marks LB et al., Int J Radiat Oncol Biol Phys 2010;76(3 Suppl):S10-S19, and the organ papers in the
  same supplement (open access): the source of most organ limits in the Constraints tab.
- NRG Oncology / RTOG protocols (nrgoncology.org): each protocol lists volumes, margins and dose limits.
- The trial papers named in each template.

These templates teach the planning workflow with typical published values. Real plans follow each department's
own protocol. Not for clinical use.
"""


def template_text(name: str) -> str:
    """Full text of one template: the case, then the common PyTPS steps, then the sources."""
    return f"{name}\n{'=' * len(name)}\n\n{TEMPLATES[name]}\n{COMMON_STEPS}\n{SOURCES}"
