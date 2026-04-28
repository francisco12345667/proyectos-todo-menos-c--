import tkinter as tk
from tkinter import ttk
import random
import matplotlib.pyplot as plt

# ================= MODELO ECONÓMICO ==================

class Economy:
    def __init__(self):
        self.year = 0
        self.gdp = 100.0
        self.inflation = 6.0
        self.unemployment = 8.0
        self.debt = 45.0
        self.interest = 5.0
        self.exchange = 1.0
        self.poverty = 30.0
        self.gini = 0.45

        self.history = {
            "gdp": [],
            "inflation": [],
            "unemployment": [],
            "debt": [],
            "poverty": [],
            "gini": []
        }

    def crisis_event(self):
        if random.random() < 0.08:
            shock = random.choice(["financiera", "pandemia", "guerra"])
            if shock == "financiera":
                self.gdp *= 0.9
                self.unemployment += 3
                self.inflation += 4
            elif shock == "pandemia":
                self.gdp *= 0.88
                self.unemployment += 5
            elif shock == "guerra":
                self.gdp *= 0.85
                self.inflation += 8
                self.debt += 10

    def simulate_year(self, taxes, spending, printing, interest):
        self.year += 1
        self.interest = interest

        # IS-LM (crecimiento)
        growth = (
            spending * 0.35
            - taxes * 0.30
            - interest * 0.25
            + random.uniform(-2, 2)
        )

        self.gdp *= (1 + growth / 100)

        # Inflación
        self.inflation += printing * 0.6 - interest * 0.4 + random.uniform(-1, 1)
        self.inflation = max(self.inflation, 0)

        # Desempleo
        self.unemployment += interest * 0.3 - growth * 0.5
        self.unemployment = min(max(self.unemployment, 2), 35)

        # Deuda
        deficit = spending - taxes
        self.debt += deficit * 0.6 + self.debt * (interest / 100)

        # Tipo de cambio
        self.exchange *= 1 + (self.inflation - interest) / 1000

        # Pobreza y desigualdad
        self.poverty += self.unemployment * 0.2 - growth * 0.3
        self.poverty = min(max(self.poverty, 5), 70)

        self.gini += (printing * 0.01) - (taxes * 0.005)
        self.gini = min(max(self.gini, 0.25), 0.65)

        self.crisis_event()

        for k, v in zip(
            self.history.keys(),
            [self.gdp, self.inflation, self.unemployment, self.debt, self.poverty, self.gini]
        ):
            self.history[k].append(v)

# ================= INTERFAZ ==================

class SimulatorGUI:
    def __init__(self, root):
        self.root = root
        root.title("SIMULADOR ECONÓMICO TOTAL")
        root.geometry("1100x650")
        root.configure(bg="#111")

        self.eco = Economy()
        self.build_ui()

    def build_ui(self):
        left = tk.Frame(self.root, bg="#111")
        left.pack(side=tk.LEFT, fill=tk.Y, padx=10)

        self.sliders = {}
        self.add_slider(left, "Impuestos", 0, 50, 20)
        self.add_slider(left, "Gasto Público", 0, 60, 25)
        self.add_slider(left, "Emisión Monetaria", 0, 30, 5)
        self.add_slider(left, "Tasa de Interés", 0, 20, 5)

        ttk.Button(left, text="Simular 1 Año", command=self.simulate).pack(pady=5)
        ttk.Button(left, text="Simular 10 Años", command=lambda: self.simulate(10)).pack()
        ttk.Button(left, text="Simular 50 Años", command=lambda: self.simulate(50)).pack(pady=5)

        self.info = tk.Label(
            self.root, bg="#111", fg="white",
            font=("Consolas", 11), justify=tk.LEFT
        )
        self.info.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

    def add_slider(self, parent, name, minv, maxv, init):
        tk.Label(parent, text=name, bg="#111", fg="white").pack()
        s = tk.Scale(parent, from_=minv, to=maxv, orient=tk.HORIZONTAL,
                     bg="#111", fg="white")
        s.set(init)
        s.pack()
        self.sliders[name] = s

    def simulate(self, years=1):
        for _ in range(years):
            self.eco.simulate_year(
                self.sliders["Impuestos"].get(),
                self.sliders["Gasto Público"].get(),
                self.sliders["Emisión Monetaria"].get(),
                self.sliders["Tasa de Interés"].get()
            )
        self.update_info()
        self.plot()

    def update_info(self):
        e = self.eco
        text = f"""
AÑO: {e.year}

PIB: {e.gdp:.2f}
Inflación: {e.inflation:.2f} %
Desempleo: {e.unemployment:.2f} %
Deuda Pública: {e.debt:.2f} % PIB
Tipo de Cambio: {e.exchange:.2f}
Pobreza: {e.poverty:.2f} %
Gini: {e.gini:.2f}
"""
        if e.inflation > 40: text += "\n⚠️ HIPERINFLACIÓN"
        if e.debt > 120: text += "\n⚠️ DEFAULT"
        if e.gdp < 80: text += "\n⚠️ RECESIÓN"
        if e.poverty > 50: text += "\n⚠️ CRISIS SOCIAL"

        self.info.config(text=text)

    def plot(self):
        plt.clf()
        for k in self.eco.history:
            plt.plot(self.eco.history[k], label=k)
        plt.legend()
        plt.title("Evolución Económica Completa")
        plt.pause(0.01)

# ================= MAIN ==================

if __name__ == "__main__":
    plt.ion()
    root = tk.Tk()
    SimulatorGUI(root)
    root.mainloop()
