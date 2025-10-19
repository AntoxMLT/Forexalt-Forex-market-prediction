import threading, queue
import customtkinter as ctk
import yfinance as yf
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

class PageTaux(ctk.CTkFrame):
    def __init__(self, master, controller, **kw):
        super().__init__(master, **kw)
        self.controller = controller
        self.q = queue.Queue()  

        head = ctk.CTkFrame(self, fg_color="transparent"); head.pack(fill="x", padx=24, pady=(22,0))
        ctk.CTkLabel(head, text="Taux de change (USD/EUR)", font=("Arial Black",26), text_color="#2A8C55").pack(side="left")

        controls = ctk.CTkFrame(self, fg_color="white"); controls.pack(fill="x", padx=24, pady=16)
        left = ctk.CTkFrame(controls, fg_color="transparent"); left.pack(side="left", padx=12, pady=12)
       
        ctk.CTkLabel(left, text="Intervalle").grid(row=0, column=0, sticky="w")
        self.interval = ctk.CTkComboBox(left, values=["1h","4h","1d"], width=120); self.interval.set("1d")
        self.interval.grid(row=1, column=0, sticky="w", pady=(4,0))
        
        ctk.CTkLabel(left, text="Historique (jours)").grid(row=0, column=1, sticky="w", padx=(16,0))
        self.days = ctk.CTkSlider(left, from_=1, to=720, number_of_steps=719, width=180); self.days.set(365)
        self.days.grid(row=1, column=1, sticky="w", padx=(16,0))
        self.days_lbl = ctk.CTkLabel(left, text="365 jours"); self.days_lbl.grid(row=1, column=2, sticky="w", padx=(6,0))
        self.days.bind("<ButtonRelease-1>", lambda e: self.days_lbl.configure(text=f"{int(self.days.get())} jours"))
        self.btn_fetch = ctk.CTkButton(controls, text="Charger & Tracer", command=self.on_fetch); self.btn_fetch.pack(side="right", padx=12, pady=12)

        plot_wrap = ctk.CTkFrame(self, fg_color="#F5F6F8"); plot_wrap.pack(fill="both", expand=True, padx=24, pady=(0,22))
        self.fig = Figure(figsize=(8.2,4.8), dpi=100); self.ax = self.fig.add_subplot(111)
        self.ax.grid(True, alpha=0.2); self.fig.subplots_adjust(left=.06, right=.98, top=.92, bottom=.12)
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_wrap); self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=16, pady=16)

        status_line = ctk.CTkFrame(self, fg_color="transparent"); status_line.pack(fill="x", padx=24, pady=(0,10))
        self.spinner = ctk.CTkProgressBar(status_line, mode="indeterminate", width=180)
        self.status = ctk.CTkLabel(status_line, text="", text_color="#2A8C55"); self.status.pack(side="left")

    def start_spinner(self, msg):
        self.status.configure(text=msg); self.spinner.pack(side="left", padx=(12,0)); self.spinner.start()
    def stop_spinner(self, msg=""):
        self.spinner.stop(); self.spinner.pack_forget(); self.status.configure(text=msg)

    def on_fetch(self):
        itv = self.interval.get(); days = int(self.days.get())   # LECTURE UI dans le thread principal
        self.btn_fetch.configure(state="disabled"); self.start_spinner("Chargement…")
        threading.Thread(target=self._fetch_worker, args=(itv, days), daemon=True).start()
        self.after(100, self._poll_queue)

    def _fetch_worker(self, itv, days):
        try:
            df_eurusd = yf.download("EURUSD=X", period=f"{days}d", interval=itv, auto_adjust=True, progress=False)
            if df_eurusd is None or df_eurusd.empty: raise ValueError("Aucune donnée.")
            df = df_eurusd.dropna().copy()
            df["USD_EUR"] = 1.0 / df["Close"].astype(float)
            df["ret"] = df["USD_EUR"].pct_change()
            self.q.put(("rate_loaded", df))
        except Exception as e:
            self.controller.q.put(("error", f"Echec chargement: {e}"))

    def _poll_queue(self):
        try: msg = self.q.get_nowait()
        except queue.Empty:
            self.after(100, self._poll_queue); return
        kind = msg[0]
        if kind == "rate_loaded":
            df = msg[1]; self.controller.df_usdeur = df
            self.ax.clear(); self.ax.grid(True, alpha=0.2)
            self.ax.plot(df.index, df["USD_EUR"], label="USD/EUR"); self.ax.set_title("USD/EUR"); self.ax.legend(loc="upper left")
            self.canvas.draw()
            self.stop_spinner("Données chargées."); self.btn_fetch.configure(state="normal")
        elif kind == "error":
            self.stop_spinner("Erreur."); self.btn_fetch.configure(state="normal")
        self.after(100, self._poll_queue)
