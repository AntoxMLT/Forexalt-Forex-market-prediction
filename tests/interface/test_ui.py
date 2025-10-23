import sys
import importlib
from pathlib import Path
import queue as qmod

import pytest
import customtkinter as ctk


import matplotlib
matplotlib.use("Agg")

@pytest.fixture(autouse=True)
def mock_image_open(monkeypatch):
    from PIL import Image
    monkeypatch.setattr("PIL.Image.open", lambda *a, **k: Image.new("RGB", (1, 1)))

def test_page_accueil_builds_and_shows_core_text():
    ROOT = Path(__file__).resolve().parents[2]
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    mod = importlib.import_module("src.interface.accueil")
    PageAccueil = mod.PageAccueil

    root = ctk.CTk()
    root.withdraw()
    try:
        page = PageAccueil(master=root, controller=object())
        page.pack()

        header = page.winfo_children()[0]         
        labels = [w for w in header.winfo_children() if isinstance(w, ctk.CTkLabel)]
        assert any(l.cget("text") == "ForeXalt — Accueil" for l in labels)

        card = [w for w in page.winfo_children() if isinstance(w, ctk.CTkFrame)][1]
        textbox = next(w for w in card.winfo_children() if isinstance(w, ctk.CTkTextbox))
        textbox.configure(state="normal")
        content = textbox.get("1.0", "end-1c")
        textbox.configure(state="disabled")

        assert "Bienvenue sur ForeXalt" in content
        assert "• Consulter le taux USD/EUR" in content
    finally:
        root.destroy()



def _add_repo_root_to_syspath():
    ROOT = Path(__file__).resolve().parents[1]
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

@pytest.fixture
def tk_root():
    root = ctk.CTk()
    root.withdraw() 
    try:
        yield root
    finally:
        root.destroy()

def _get_btn_colors(btn):
    return (
        btn.cget("fg_color"),
        btn.cget("text_color"),
        btn.cget("hover_color"),
    )

def test_show_page_switch_and_button_states(tk_root):
    _add_repo_root_to_syspath()

    app_mod = importlib.import_module("src.interface.app")
    taux_mod = importlib.import_module("src.interface.taux")

    ForexDesk = app_mod.ForexDesk
    PageTaux = taux_mod.PageTaux

    app = ForexDesk()
    app.withdraw()
    try:
        fg, txt, hov = _get_btn_colors(app.btn_home)
        assert fg == "#fff" and txt == "#2A8C55" and hov == "#eee"
        fg, txt, hov = _get_btn_colors(app.btn_rate)
        assert fg == "transparent" and txt == "white" and hov == "#207244"
        fg, txt, hov = _get_btn_colors(app.btn_pred)
        assert fg == "transparent" and txt == "white" and hov == "#207244"
        assert app.current is app.pages["home"]

        app.show_page("taux")
        assert isinstance(app.current, PageTaux)
        fg, txt, hov = _get_btn_colors(app.btn_rate)
        assert fg == "#fff" and txt == "#2A8C55" and hov == "#eee"
        fg, txt, hov = _get_btn_colors(app.btn_home)
        assert fg == "transparent" and txt == "white" and hov == "#207244"
        fg, txt, hov = _get_btn_colors(app.btn_pred)
        assert fg == "transparent" and txt == "white" and hov == "#207244"

        app.show_page("pred")
        assert app.current is app.pages["pred"]
        fg, txt, hov = _get_btn_colors(app.btn_pred)
        assert fg == "#fff" and txt == "#2A8C55" and hov == "#eee"

        app.show_page("home")
        assert app.current is app.pages["home"]
        fg, txt, hov = _get_btn_colors(app.btn_home)
        assert fg == "#fff" and txt == "#2A8C55" and hov == "#eee"

    finally:
        app.destroy()
