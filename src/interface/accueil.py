# src/interface/pages/accueil.py
import customtkinter as ctk
from PIL import Image

class PageAccueil(ctk.CTkFrame):
    def __init__(self, master, controller, **kw):
        super().__init__(master, **kw)
        self.controller = controller

        # ---------- ENTÊTE ----------
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(22, 0))

        # Logo (optionnel si fichier introuvable)
        self._logo_img = None
        try:
            img = Image.open("src/interface/assets/logo.png")
            self._logo_img = ctk.CTkImage(light_image=img, size=(72, 72))
            ctk.CTkLabel(header, image=self._logo_img, text="").pack(side="left", padx=(0, 12))
        except Exception:
            pass

        ctk.CTkLabel(
            header, text="ForeXalt — Accueil",
            font=("Arial Black", 26), text_color="#2A8C55"
        ).pack(side="left")

        # ---------- CARTE DE PRÉSENTATION ----------
        card = ctk.CTkFrame(self, fg_color="white")
        card.pack(fill="both", expand=True, padx=24, pady=18)

        intro = (
            "Bienvenue sur ForeXalt \n\n"
            "Cette application démo vous permet de :\n"
            "• Consulter le taux USD/EUR (à partir de EURUSD=X inversé)\n"
            "• Lancer une prédiction *démo* (probabilité de hausse + P&L attendu)\n\n"
            "Notes :\n"
            "- Données marché via Yahoo Finance (yfinance)\n"
            "- Prédiction actuelle = démonstration (résultat fixe), pas un conseil d’investissement"
        )

        txt = ctk.CTkTextbox(card, wrap="word", fg_color="white", text_color="#1a1a1a", height=260)
        txt.pack(fill="both", expand=True, padx=16, pady=(16, 8))
        txt.insert("end", intro)
        txt.configure(state="disabled")

