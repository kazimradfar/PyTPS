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

## 0.3 (ideas)
- Virtual QA: detector array and gamma analysis of a plan; film in a phantom.
- Guided exercises with automatic checks (for courses).
- Persian / English interface.
- Direct aperture optimisation for VMAT with leaf-speed and dose-rate limits enforced.
- Couch model and support structures; DRR export.
