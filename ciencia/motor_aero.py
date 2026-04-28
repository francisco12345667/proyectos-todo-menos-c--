# radar_monitor_real_time.py
# Radar y monitor en tiempo real: Aviones, Clima y Criptomonedas
# Todo en un solo archivo Python 3.10+

import tkinter as tk
from tkinter import ttk, messagebox
from threading import Thread
import requests
import pandas as pd
import time
import webbrowser
import io
import sys
import os
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# ---------------------- CONFIGURACIÓN DE APIs ----------------------
FLIGHT_API = "https://opensky-network.org/api/states/all"  # OpenSky REST API pública
WEATHER_API = "https://api.openweathermap.org/data/2.5/weather"
WEATHER_KEY = "TU_API_KEY_OPENWEATHERMAP"  # Coloca tu API key
CRYPTO_API = "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd"

# ---------------------- CLASES PRINCIPALES ----------------------

class Avion:
    """Clase para manejar datos de aviones en tiempo real"""
    def __init__(self):
        self.data = pd.DataFrame()

    def actualizar(self):
        try:
            r = requests.get(FLIGHT_API, timeout=10)
            js = r.json()
            columns = ['icao24','callsign','origin_country','time_position','last_contact',
                       'longitude','latitude','baro_altitude','on_ground','velocity']
            self.data = pd.DataFrame(js['states'], columns=columns)
        except Exception as e:
            print("Error aviones:", e)


class Clima:
    """Clase para manejar datos de clima en tiempo real"""
    def __init__(self, ciudad="Managua,Nicaragua"):
        self.ciudad = ciudad
        self.info = {}

    def actualizar(self):
        try:
            params = {"q": self.ciudad, "appid": WEATHER_KEY, "units":"metric"}
            r = requests.get(WEATHER_API, params=params, timeout=10)
            js = r.json()
            self.info = {
                "temp": js['main']['temp'],
                "humedad": js['main']['humidity'],
                "viento": js['wind']['speed'],
                "descripcion": js['weather'][0]['description']
            }
        except Exception as e:
            print("Error clima:", e)


class Crypto:
    """Clase para manejar criptomonedas en tiempo real"""
    def __init__(self):
        self.data = {}

    def actualizar(self):
        try:
            r = requests.get(CRYPTO_API, timeout=10)
            self.data = r.json()
        except Exception as e:
            print("Error crypto:", e)

# ---------------------- INTERFAZ GRÁFICA ----------------------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Radar/Monitor Real-Time")
        self.geometry("1100x700")
        self.configure(bg="#1e1e1e")
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.style.configure("TLabel", foreground="white", background="#1e1e1e", font=("Arial",12))
        self.style.configure("TButton", font=("Arial",12))
        self.style.configure("Treeview", background="#2e2e2e", foreground="white", fieldbackground="#2e2e2e")
        self.style.map('Treeview', background=[('selected','#007acc')])
        
        # Instancias de datos
        self.avion = Avion()
        self.clima = Clima()
        self.crypto = Crypto()
        
        # UI
        self.crear_tabs()
        self.actualizar_datos_thread()

    def crear_tabs(self):
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(expand=1, fill="both")

        # Tab Aviones
        self.tab_avion = ttk.Frame(self.tabs)
        self.tabs.add(self.tab_avion, text="Aviones")
        self.crear_tab_avion()

        # Tab Clima
        self.tab_clima = ttk.Frame(self.tabs)
        self.tabs.add(self.tab_clima, text="Clima")
        self.crear_tab_clima()

        # Tab Criptomonedas
        self.tab_crypto = ttk.Frame(self.tabs)
        self.tabs.add(self.tab_crypto, text="Criptomonedas")
        self.crear_tab_crypto()

    # ---------------------- TAB AVIONES ----------------------
    def crear_tab_avion(self):
        # Tabla de aviones
        columns = ('callsign','pais','lat','lon','altitud','velocidad')
        self.tree_avion = ttk.Treeview(self.tab_avion, columns=columns, show='headings')
        for col in columns:
            self.tree_avion.heading(col, text=col)
        self.tree_avion.pack(expand=1, fill="both", padx=10, pady=10)

    def actualizar_tab_avion(self):
        self.tree_avion.delete(*self.tree_avion.get_children())
        for _, row in self.avion.data.iterrows():
            self.tree_avion.insert('', tk.END, values=(
                row['callsign'], row['origin_country'], round(row['latitude'],2),
                round(row['longitude'],2), round(row['baro_altitude'] or 0,2),
                round(row['velocity'] or 0,2)
            ))

    # ---------------------- TAB CLIMA ----------------------
    def crear_tab_clima(self):
        self.lbl_clima = ttk.Label(self.tab_clima, text="", font=("Arial",16))
        self.lbl_clima.pack(pady=20)

    def actualizar_tab_clima(self):
        info = self.clima.info
        texto = f"Ciudad: {self.clima.ciudad}\nTemperatura: {info.get('temp','N/A')}°C\n" \
                f"Humedad: {info.get('humedad','N/A')}%\nViento: {info.get('viento','N/A')} m/s\n" \
                f"Descripción: {info.get('descripcion','N/A')}"
        self.lbl_clima.config(text=texto)

    # ---------------------- TAB CRIPTOMONEDAS ----------------------
    def crear_tab_crypto(self):
        self.fig, self.ax = plt.subplots(figsize=(5,4), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.tab_crypto)
        self.canvas.get_tk_widget().pack(expand=1, fill="both")
        self.ax.set_title("Criptomonedas USD")
        self.ax.set_ylabel("Precio USD")

    def actualizar_tab_crypto(self):
        self.ax.clear()
        coins = list(self.crypto.data.keys())
        valores = [self.crypto.data[c]['usd'] for c in coins]
        self.ax.bar(coins, valores, color=['#f2a900','#3c3c3d'])
        self.ax.set_title("Criptomonedas USD")
        self.ax.set_ylabel("Precio USD")
        self.canvas.draw()

    # ---------------------- THREAD DE ACTUALIZACIÓN ----------------------
    def actualizar_datos_thread(self):
        def loop():
            while True:
                try:
                    self.avion.actualizar()
                    self.clima.actualizar()
                    self.crypto.actualizar()
                    # Actualizar UI
                    self.actualizar_tab_avion()
                    self.actualizar_tab_clima()
                    self.actualizar_tab_crypto()
                except Exception as e:
                    print("Error actualización:", e)
                time.sleep(10)
        Thread(target=loop, daemon=True).start()


# ---------------------- EJECUCIÓN ----------------------
if __name__ == "__main__":
    app = App()
    app.mainloop()
