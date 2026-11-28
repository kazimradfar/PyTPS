"""Add-ons: a folder with pytps_addon.py is loaded into the program; a broken add-on never stops PyTPS."""
import pytest

pytest.importorskip("PySide6")


def test_addon_adds_help_item(tmp_path):
    from PySide6.QtWidgets import QApplication
    from pytps import addons
    from pytps.gui.main_window import MainWindow
    app = QApplication.instance() or QApplication([])
    good = tmp_path / "good"; good.mkdir()
    (good / "helper_mod_x.py").write_text("LABEL = 'Exercise from an add-on'\n")
    (good / "pytps_addon.py").write_text(
        "TITLE = 'Test add-on'\n"
        "def register(window):\n"
        "    from helper_mod_x import LABEL\n"                    # an own module of the add-on
        "    window.menu('Help').addAction(window._act(LABEL, lambda: None))\n")
    bad = tmp_path / "bad"; bad.mkdir()
    (bad / "pytps_addon.py").write_text("def register(window):\n    raise RuntimeError('broken on purpose')\n")
    empty = tmp_path / "empty"; empty.mkdir()
    w = MainWindow()
    ok, msg = addons.load(w, str(good))
    assert ok and "Test add-on" in msg
    texts = [a.text() for a in w.menu("Help").actions()]
    assert "Exercise from an add-on" in texts
    ok2, msg2 = addons.load(w, str(bad))
    assert not ok2 and "broken on purpose" in msg2
    ok3, _ = addons.load(w, str(empty))
    assert not ok3
    assert addons.load(w, str(good))[0]                          # loading twice is harmless
    assert [a.text() for a in w.menu("Help").actions()].count("Exercise from an add-on") == 1
    w.close()
