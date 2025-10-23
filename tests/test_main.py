import sys, importlib
from pathlib import Path
import types

def test_start_app_calls_mainloop(monkeypatch):

    ROOT = Path(__file__).resolve().parents[1]
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    main = importlib.import_module("src.main")

    created = {}
    class DummyApp:
        def __init__(self): created["app"] = self; self.ran = False
        def mainloop(self): self.ran = True

    monkeypatch.setattr(main, "ForexDesk", DummyApp)
    main.start_app()

    assert "app" in created
    assert created["app"].ran is True


def test_start_app_no_real_tk(monkeypatch):
    ROOT = Path(__file__).resolve().parents[1]
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    fake_tk = types.SimpleNamespace(Tk=lambda: object())
    monkeypatch.setitem(sys.modules, "tkinter", fake_tk)          
    monkeypatch.setitem(sys.modules, "Tkinter", fake_tk)         

    main = importlib.import_module("src.main")

    class DummyApp:
        def __init__(self): self.ran = False
        def mainloop(self): self.ran = True

    monkeypatch.setattr(main, "ForexDesk", DummyApp)
    main.start_app()
