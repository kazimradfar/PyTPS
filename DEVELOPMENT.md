# PyTPS — development guide

Radiotherapy treatment planning system **for teaching** (MSc medical physics): patient import, contouring, beams,
prescription, pencil-beam dose, IMRT/VMAT optimisation and plan evaluation. Author: Kazim Radfar. MIT licence.
**Not for clinical use**: generic teaching beam data, approximate dose model (manual section 16.2). Users are students.

## Every session
1. **Start:** read this file and the last 3 entries of `DEVLOG.md`. Once per clone:
   `git config user.name "Kazim Radfar"`, `git config user.email "kazim.radfar7@gmail.com"`,
   `git config core.hooksPath .githooks` (the commit guard keeps commit messages in the author's own words).
2. **Work** on a branch, in small commits.
3. **Before every commit or pull request:** `python tools/check.py` (`--fast` while iterating). It runs the tests and
   the rule checks below; only "OK" counts as done.
4. **End:** add a `DEVLOG.md` entry (date, what changed, files, test result, open problems), push the branch and give
   the author a prefilled pull-request link
   (`https://github.com/kazimradfar/PyTPS/compare/main...BRANCH?quick_pull=1&title=...&body=...`).
   The author opens, reviews and merges pull requests himself.

## Rules for every change
- Every commit is authored and committed by **Kazim Radfar <kazim.radfar7@gmail.com>**; no tool-added trailer lines,
  no tool footers in pull requests. Releases come only from the build.
- **No patient data** in the repository, tests, screenshots or logs: synthetic or public reference data only.
- **Tests are the contract:** never delete or weaken a test to make it pass. Every change adds or updates tests.
- **Builds and releases are started only by the author** (GitHub Actions > Run workflow). Never trigger one yourself.
- Keep the existing layout, names and style; propose larger changes in the pull request instead of making them.
- Interface text in plain language; keep the user manual and README in step with the program.
- **Teaching first:** features show the planning workflow and the effect of planning choices; keep the "not for clinical
  use" statements and the dose-model limits honest in the program, README and manual.
- **Anonymisation stays:** imported DICOM names and IDs are replaced by an anonymous code.
- `pytps/core/` never imports Qt (the check enforces it); windows live in `pytps/gui/`.
- **Version** lives in `pytps/__init__.py` and `CITATION.cff`: change both together, and the "Features (version x)"
  line of the README. Zenodo archives published releases, so publish only real versions.
- New features go into `docs/USER_MANUAL.md` (shown in the program: Help > User manual) and, when planned, `ROADMAP.md`.

## Layout
```
pytps/core/       computing: images, structures, beams, dose, optimisation, DVH (no Qt)
pytps/gui/        Qt windows; pytps/addons.py add-ons; pytps/__main__.py starts the program and the self-tests
tests/            automated tests (synthetic phantoms)
docs/             USER_MANUAL.md and its images
installer/        Inno Setup script; tools/make_icon.py
```

## Running
- Python 3.10+ (CI uses 3.12). `pip install -r requirements.txt`; start: `python -m pytps` (or start_pytps.bat/.sh).
- Self-tests: `python -m pytps --self-test result.json`, window self-test `python -m pytps --self-test-gui out.json`.
- Tests: `python tools/check.py` (all) or `python tools/check.py --fast`.
- Build (author only): GitHub Actions `build.yml` (tests on every push; Windows build and publishing by hand).
