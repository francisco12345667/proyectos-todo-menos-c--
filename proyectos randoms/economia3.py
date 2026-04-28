import tkinter as tk
from tkinter import ttk
import random
from datetime import datetime
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np

# ================= MODELO ECONÓMICO CON IA ==================
class Economy:
    def __init__(self, country="Nación Ficticia"):
        self.country = country
        self.year = 0
        # Variables iniciales por país
        base_params = {
            "Nación Ficticia": [100.0, 6.0, 8.0, 45.0, 1.0, 30.0, 0.45],
            "País Alfa": [150.0, 3.0, 5.0, 60.0, 1.2, 15.0, 0.35],
            "País Beta": [80.0, 12.0, 15.0, 25.0, 0.8, 45.0, 0.50]
        }
        params = base_params.get(country, base_params["Nación Ficticia"])
        self.gdp, self.inflation, self.unemployment, self.debt, self.exchange, self.poverty, self.gini = params
        self.interest = 5.0
        self.history = {"PIB": [], "Inflación": [], "Desempleo": [], "Deuda": [], "Pobreza": [], "Gini": []}
        self.crisis_history = []

    def crisis_event(self):
        if random.random() < 0.08:
            shock = random.choice(["Financiera", "Pandemia", "Guerra"])
            self.crisis_history.append((self.year, shock))
            if shock == "Financiera":
                self.gdp *= 0.9
                self.unemployment += 3
                self.inflation += 4
            elif shock == "Pandemia":
                self.gdp *= 0.88
                self.unemployment += 5
            elif shock == "Guerra":
                self.gdp *= 0.85
                self.inflation += 8
                self.debt += 10

    def simulate_year(self, taxes, spending, printing, interest):
        self.year += 1
        self.interest = interest
        # crecimiento económico base
        growth = spending*0.35 - taxes*0.30 - interest*0.25 + random.uniform(-2,2)
        self.gdp *= (1 + growth/100)
        self.inflation += printing*0.6 - interest*0.4 + random.uniform(-1,1)
        self.inflation = max(self.inflation,0)
        self.unemployment += interest*0.3 - growth*0.5
        self.unemployment = min(max(self.unemployment,2),35)
        deficit = spending - taxes
        self.debt += deficit*0.6 + self.debt*(interest/100)
        self.exchange *= 1 + (self.inflation - interest)/1000
        self.poverty += self.unemployment*0.2 - growth*0.3
        self.poverty = min(max(self.poverty,5),70)
        self.gini += printing*0.01 - taxes*0.005
        self.gini = min(max(self.gini,0.25),0.65)
        self.crisis_event()
        # historial
        self.history["PIB"].append(self.gdp)
        self.history["Inflación"].append(self.inflation)
        self.history["Desempleo"].append(self.unemployment)
        self.history["Deuda"].append(self.debt)
        self.history["Pobreza"].append(self.poverty)
        self.history["Gini"].append(self.gini)

    def predict_next(self, years=5):
        """
        IA avanzada: predice próximos 'years' años usando regresión polinómica
        y considerando impacto de crisis recientes para hacer escenarios volátiles.
        """
        preds = {}
        x = np.arange(len(self.history["PIB"]))
        for k, v in self.history.items():
            if len(v) >= 3:
                # regresión polinómica de grado 2 para capturar curvatura
                coef = np.polyfit(x, v, 2)
                base_pred = [float(np.polyval(coef, len(v)+i)) for i in range(1, years+1)]
            else:
                base_pred = [v[-1] if v else 0 for _ in range(years)]
            # Ajuste por crisis recientes: si hubo shock, volatilidad extra
            for y in range(years):
                if self.crisis_history:
                    recent_shocks = [sh for yr, sh in self.crisis_history if yr >= self.year - 5]
                    factor = 1.0
                    for sh in recent_shocks:
                        if sh=="Financiera" and k=="PIB": factor *= random.uniform(0.92,0.98)
                        if sh=="Pandemia" and k=="Desempleo": factor *= random.uniform(1.02,1.08)
                        if sh=="Guerra" and k=="Inflación": factor *= random.uniform(1.03,1.09)
                    base_pred[y] *= factor
                # añadir ruido aleatorio
                base_pred[y] *= random.uniform(0.97,1.03)
            preds[k] = base_pred
        return preds

# ================= INTERFAZ ==================
class SimulatorGUI:
    def __init__(self, root):
        self.root = root
        root.title("SIMULADOR ECONÓMICO CON IA")
        root.geometry("1200x720")
        root.configure(bg="#111")
        self.eco = Economy()
        self.build_ui()

    def build_ui(self):
        top_frame = tk.Frame(self.root, bg="#111")
        top_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)

        tk.Label(top_frame, text="País:", bg="#111", fg="white").pack(side=tk.LEFT)
        self.country_var = tk.StringVar()
        self.country_var.set("Nación Ficticia")
        self.country_cb = ttk.Combobox(top_frame, textvariable=self.country_var, state="readonly")
        self.country_cb["values"] = ["Nación Ficticia","País Alfa","País Beta"]
        self.country_cb.pack(side=tk.LEFT)
        ttk.Button(top_frame, text="Cargar país", command=self.load_country).pack(side=tk.LEFT,padx=5)

        self.sliders = {}
        self.add_slider("Impuestos",0,50,20)
        self.add_slider("Gasto Público",0,60,25)
        self.add_slider("Emisión Monetaria",0,30,5)
        self.add_slider("Tasa de Interés",0,20,5)

        ttk.Button(top_frame, text="Simular 1 Año", command=self.simulate).pack(side=tk.LEFT,padx=5)
        ttk.Button(top_frame, text="Simular 10 Años", command=lambda:self.simulate(10)).pack(side=tk.LEFT)
        ttk.Button(top_frame, text="Simular 50 Años", command=lambda:self.simulate(50)).pack(side=tk.LEFT)

        # Panel gráfico integrado
        self.fig = Figure(figsize=(9,5), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.root)
        self.canvas.get_tk_widget().pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True)

        # Panel info
        self.info = tk.Label(self.root,bg="#111",fg="white",font=("Consolas",11),justify=tk.LEFT,anchor="nw")
        self.info.pack(side=tk.RIGHT, fill=tk.Y, padx=5, pady=5)

    def add_slider(self,name,minv,maxv,init):
        frame = tk.Frame(self.root,bg="#111")
        frame.pack(side=tk.TOP, fill=tk.X)
        tk.Label(frame,text=name,bg="#111",fg="white").pack(side=tk.LEFT)
        s = tk.Scale(frame, from_=minv,to=maxv,orient=tk.HORIZONTAL,bg="#111",fg="white",highlightthickness=0)
        s.set(init)
        s.pack(side=tk.LEFT)
        self.sliders[name] = s

    def load_country(self):
        country = self.country_var.get()
        self.eco = Economy(country)
        self.update_info()
        self.plot()

    def simulate(self,years=1):
        for _ in range(years):
            self.eco.simulate_year(
                self.sliders["Impuestos"].get(),
                self.sliders["Gasto Público"].get(),
                self.sliders["Emisión Monetaria"].get(),
                self.sliders["Tasa de Interés"].get()
            )
        self.update_info()
        self.plot()
        self.plot_prediction()

    def update_info(self):
        e = self.eco
        text = f"""
País: {e.country}   Año: {e.year}

PIB: {e.gdp:.2f}
Inflación: {e.inflation:.2f} %
Desempleo: {e.unemployment:.2f} %
Deuda Pública: {e.debt:.2f} % PIB
Tipo de Cambio: {e.exchange:.2f}
Pobreza: {e.poverty:.2f} %
Gini: {e.gini:.2f}
"""
        if e.inflation>40: text+="\n⚠️ HIPERINFLACIÓN"
        if e.debt>120: text+="\n⚠️ DEFAULT"
        if e.gdp<80: text+="\n⚠️ RECESIÓN"
        if e.poverty>50: text+="\n⚠️ CRISIS SOCIAL"
        self.info.config(text=text)

    def plot(self):
        self.ax.clear()
        for k,v in self.eco.history.items():
            self.ax.plot(v,label=k)
        self.ax.legend()
        self.ax.set_title(f"Evolución Económica - {self.eco.country}")
        self.ax.set_xlabel("Años")
        self.ax.set_ylabel("Valores")
        self.canvas.draw()

    def plot_prediction(self):
        preds = self.eco.predict_next(5)
        for k,v in preds.items():
            self.ax.plot(range(len(self.eco.history[k]), len(self.eco.history[k])+5), v, linestyle="--")
        self.canvas.draw()

# ================= MAIN ==================
if __name__=="__main__":
    root = tk.Tk()
    SimulatorGUI(root)
    root.mainloop()
