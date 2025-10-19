# src/interface/app.py
import queue, customtkinter as ctk
from PIL import Image

# ⬇️ change ici
from interface.accueil import PageAccueil
from interface.taux import PageTaux
from interface.prediction import PagePrediction
# ⬆️

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("green")
ctk.set_widget_scaling(1.05)

def load_icon(path, size=(20,20)):
    try: return ctk.CTkImage(light_image=Image.open(path), size=size)
    except Exception: return None

class ForexDesk(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("ForeXalt"); self.geometry("980x660"); self.resizable(False, False)
        self.q = queue.Queue(); self.df_usdeur = None

        sidebar = ctk.CTkFrame(self, fg_color="#2A8C55", width=190, corner_radius=0)
        sidebar.pack(side="left", fill="y"); sidebar.pack_propagate(False)

        def nav_btn(text, cmd, active=False):
            return ctk.CTkButton(
                sidebar, text=text,
                fg_color=("#fff" if active else "transparent"),
                text_color=("#2A8C55" if active else "white"),
                hover_color=("#eee" if active else "#207244"),
                font=("Arial Bold", 14), anchor="w", command=cmd
            )

        # ⬇️ "Accueil" au lieu de "Description"
        self.btn_home = nav_btn("Accueil", lambda: self.show_page("home"), active=True)
        self.btn_home.pack(anchor="center", ipady=5, pady=(40, 0), fill="x", padx=10)

        self.btn_rate = nav_btn("Taux de change", lambda: self.show_page("taux"))
        self.btn_rate.pack(anchor="center", ipady=5, pady=(12, 0), fill="x", padx=10)

        self.btn_pred = nav_btn("Prédiction", lambda: self.show_page("pred"))
        self.btn_pred.pack(anchor="center", ipady=5, pady=(12, 0), fill="x", padx=10)

        self.container = ctk.CTkFrame(self, fg_color="#F5F6F8", corner_radius=0)
        self.container.pack(side="left", fill="both", expand=True)

        # ⬇️ map des pages (home/taux/pred)
        self.pages = {
            "home": PageAccueil(self.container, self, fg_color="#F5F6F8"),
            "taux": PageTaux(self.container, self, fg_color="#F5F6F8"),
            "pred": PagePrediction(self.container, self, fg_color="#F5F6F8"),
        }
        for p in self.pages.values():
            p.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.current = None
        self.show_page("home")   # ⬅️ démarre sur Accueil

    def show_page(self, key):
        page = self.pages[key]; page.lift(); self.current = page
        def set_active(btn, active):
            btn.configure(
                fg_color=("#fff" if active else "transparent"),
                text_color=("#2A8C55" if active else "white"),
                hover_color=("#eee" if active else "#207244"),
            )
        # ⬇️ ajuste les états
        set_active(self.btn_home, key=="home")
        set_active(self.btn_rate, key=="taux")
        set_active(self.btn_pred, key=="pred")

if __name__ == "__main__":
    ForexDesk().mainloop()
