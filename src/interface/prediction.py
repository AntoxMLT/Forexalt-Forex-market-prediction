import threading, queue
import customtkinter as ctk

class PagePrediction(ctk.CTkFrame):
    def __init__(self, master, controller, **kw):
        super().__init__(master, **kw)
        self.controller = controller
        self.q = queue.Queue()

        head = ctk.CTkFrame(self, fg_color="transparent"); head.pack(fill="x", padx=24, pady=(22,0))
        ctk.CTkLabel(head, text="Prédiction (USD/EUR)", font=("Arial Black", 26), text_color="#2A8C55").pack(side="left")

        controls = ctk.CTkFrame(self, fg_color="white"); controls.pack(fill="x", padx=24, pady=16)
        grid = ctk.CTkFrame(controls, fg_color="transparent"); grid.pack(padx=12, pady=12)

        ctk.CTkLabel(grid, text="Horizon (barres)").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        self.horizon = ctk.CTkComboBox(grid, values=[str(i) for i in range(1,11)], width=100); self.horizon.set("1")
        self.horizon.grid(row=1, column=0, sticky="w", padx=6, pady=4)

        ctk.CTkLabel(grid, text="Montant (€)").grid(row=0, column=1, sticky="w", padx=6, pady=4)
        self.amount = ctk.CTkEntry(grid, width=120); self.amount.insert(0,"1000"); self.amount.grid(row=1, column=1, sticky="w", padx=6, pady=4)

        ctk.CTkLabel(grid, text="Take-Profit (%)").grid(row=0, column=2, sticky="w", padx=6, pady=4)
        self.tp = ctk.CTkEntry(grid, width=100); self.tp.insert(0,"0.5"); self.tp.grid(row=1, column=2, sticky="w", padx=6, pady=4)

        ctk.CTkLabel(grid, text="Stop-Loss (%)").grid(row=0, column=3, sticky="w", padx=6, pady=4)
        self.sl = ctk.CTkEntry(grid, width=100); self.sl.insert(0,"0.3"); self.sl.grid(row=1, column=3, sticky="w", padx=6, pady=4)

        self.btn_pred = ctk.CTkButton(controls, text="Lancer la prédiction", command=self.on_predict)
        self.btn_pred.pack(side="right", padx=12, pady=12)

        res = ctk.CTkFrame(self, fg_color="#F5F6F8"); res.pack(fill="both", expand=True, padx=24, pady=(0,22))
        self.result_label = ctk.CTkLabel(res, text="—", text_color="#2A8C55", font=("Arial",16)); self.result_label.pack(padx=16, pady=16, anchor="nw")

        status_line = ctk.CTkFrame(self, fg_color="transparent"); status_line.pack(fill="x", padx=24, pady=(0,10))
        self.spinner = ctk.CTkProgressBar(status_line, mode="indeterminate", width=180)
        self.status = ctk.CTkLabel(status_line, text="", text_color="#2A8C55"); self.status.pack(side="left")

    def start_spinner(self, msg):
        self.status.configure(text=msg); self.spinner.pack(side="left", padx=(12,0)); self.spinner.start()
    def stop_spinner(self, msg=""):
        self.spinner.stop(); self.spinner.pack_forget(); self.status.configure(text=msg)

    def on_predict(self):
        # lire UI dans le thread principal
        try: H = int(self.horizon.get())
        except: H = 1
        try: amount = float(self.amount.get())
        except: amount = 1000.0
        try:
            tp = float(self.tp.get())/100.0
            sl = float(self.sl.get())/100.0
        except:
            tp, sl = 0.005, 0.003

        self.btn_pred.configure(state="disabled"); self.start_spinner("Prédiction (démo)…")
        threading.Thread(target=self._predict_worker, args=(H, amount, tp, sl), daemon=True).start()
        self.after(100, self._poll_queue_pred)

    def _predict_worker(self, H, amount, tp, sl):
        try:
            proba_up = 0.62  # démo fixe
            exp_ret = proba_up*tp - (1-proba_up)*sl
            exp_amount = amount*exp_ret
            self.q.put(("pred_ok", {"proba_up":proba_up, "exp_ret":exp_ret, "exp_amount":exp_amount, "H":H}))
        except Exception as e:
            self.q.put(("error", f"Démo prédiction: {e}"))

    def _poll_queue_pred(self):
        try: msg = self.q.get_nowait()
        except queue.Empty:
            self.after(100, self._poll_queue_pred)
            return
        kind = msg[0]
        if kind == "pred_ok":
            d = msg[1]
            self.result_label.configure(text=(f"Probabilité de hausse (H={d['H']}) : {d['proba_up']:.1%}\n"
                                              f"Espérance rendement : {d['exp_ret']:+.2%}\n"
                                              f"Montant attendu : {d['exp_amount']:+.2f} €"))
            self.stop_spinner("Prédiction terminée."); self.btn_pred.configure(state="normal")
        elif kind == "error":
            self.stop_spinner("Erreur."); self.btn_pred.configure(state="normal")
        self.after(100, self._poll_queue_pred)
