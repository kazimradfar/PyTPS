# PyTPS roadmap

## 0.1 (done)
Import (DICOM CT + RT Structure Set, phantoms), viewer, contouring, manual beams and arcs, MLC (open,
conformal, manual), wedges, divergent beam display, BEV with DRR, 3D model, pencil-beam dose, MU,
normalisation, isodoses, DVH, statistics.

## 0.2 (done)
1. IMRT Constraints tab: cost functions per structure (target penalty, target EUD, quadratic under/overdose,
   under/overdose DVH, maximum dose, serial, parallel, conformality), objective or constraint, weights,
   layering; achieved values shown after optimisation.
2. Optimisation tab: Stage 1 fluence optimisation (static IMRT beams and VMAT arcs) on the pencil-beam engine,
   Stage 2 MLC sequencing (step-and-shoot segments; one aperture per VMAT control point with leaf-speed and
   dose-rate limits), segment weight optimisation, MU and delivery time; cost history plot.
3. Plans: several plans per patient, plan comparison (DVH overlay, statistics side by side), plan sum,
   dose difference display.
4. DICOM: RT Plan export/import (beam geometry, control points, MU) and RT Dose export/import; compare an
   imported clinical dose with the PyTPS dose.
5. Beam data editor (Tools menu): PDD, output factors, wedge factors, refit and show the fit quality.
6. Point doses, clinical goals with pass/fail, PDF plan report.
7. Tests for each item; screenshots in CI; Windows build.

## 0.2.2 (done)
Colour bar / isodose legend in the slice views; BEV, 3D and room view as the single or large view; export of the
main view, DVH and dose profile as images and CSV; user manual (docs/USER_MANUAL.md, Help ▸ User manual);
author in Help ▸ About.

## 0.2.3 (done)
Mouse: resize and move every field on its own, rotate gantry, collimator and couch with handles in the three views;
all fields and their junctions (overlap or gap) shown in the coronal and sagittal views; planning tabs scroll on small
screens; add-ons (Tools ▸ Add-ons) for course- or project-specific exercises.

## 0.2.4 (done)
Tick box per field to show or hide it in the views; Constraints in the menu bar (organ-at-risk dose constraints from
QUANTEC and common practice, added as clinical goals with one click); DVH: read V at a dose (e.g. V20) for every
structure, volume axis in % or cc; plan templates for each case (Constraints ▸ Plan templates); real DICOM cases
in the practice list (Patient ▸ Add DICOM case); Patient workspace scrolls on small screens; new program icon (a linac).

## 0.3.0 (done)
**Doses and MU differ from 0.2.4 (mostly a few per cent, more for wedged fields): recalculate plans that you compare or report.**

Corrected physics
- Fields were 2.5 mm too wide (5 mm for fields over 25 cm) and jaws and leaves acted in 2.5 mm steps; MLC fields were also
  shifted by about 1 mm along Y. Jaws and leaves now act at their exact position.
- Wedges tilted the isodoses too much (a 45° wedge gave 54°). The slope is now set so that the isodose at 10 cm depth has
  the wedge angle.
- Output of small and large fields differed from the beam data by up to 3 %; it now follows the output factors.
- Arcs with conformal MLC used the leaf shape of the first angle all the way round; the leaves now follow the target.

Corrected program
- Every plan keeps its own prescription (it was overwritten when switching plans), and the optimiser uses what is typed.
- Changing the dose grid, densities or contours with several plans no longer stops the calculation or mixes old and new doses.
- Edited beam data now change the dose. Stage 2 alone runs Stage 1 again when the beams were changed.
- DICOM: missing or repeated CT slices, RT Dose with z positions as offsets or flipped rows and columns, arc angles in
  exported RT Plans, imported plans with 10 mm leaves.

New
- Save and open a whole case in one file (File ▸ Save case).
- PDF report: long sentences are no longer cut off, the DVH legend is readable.
- "Dose out of date" note in the views, DVH, Evaluation and report when a plan was changed after the calculation.
- Gamma comparison of two plans or of an imported dose, with a gamma map.
- Independent tests of field size, wedge angle, output factors, gamma and all errors above (`tests/test_regressions.py`).

## Ideas
- Better dose calculation in lung (collapsed cone), with a validation against published benchmarks.
- Virtual QA: detector array; film in a phantom.
- Guided exercises with automatic checks (for courses).
- Persian / English interface.
- Direct aperture optimisation for VMAT with leaf-speed and dose-rate limits enforced.
- Couch model and support structures; DRR export.
