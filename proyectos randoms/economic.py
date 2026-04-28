#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simulador de Economía y Bolsa - Un solo archivo .py
Compatible con Python 3.10.10

Características:
- Mercados: acciones ficticias, criptomonedas y materias primas
- Precios con dinámica estocástica + eventos económicos aleatorios
- Agentes virtuales: conservador, equilibrado, agresivo (reglas simples)
- Visualización en tiempo real con matplotlib (series / "velas" simplificadas)
- Interfaz Tkinter: comprar/vender, pausa, guardar historial
- Guardado de historial a CSV
- Todos los comentarios en español

Hecho para uso educativo y expansión.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import time
import random
import math
from datetime import datetime
from collections import deque
import csv
import os

# bibliotecas externas
try:
    import numpy as np
except Exception as e:
    raise SystemExit("Este script requiere numpy. Instálalo con: pip install numpy")

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except Exception:
    PANDAS_AVAILABLE = False

try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
except Exception as e:
    raise SystemExit("Este script requiere matplotlib. Instálalo con: pip install matplotlib")

# -----------------------------
# CONFIGURACIÓN Y PARÁMETROS
# -----------------------------
SIMULATION_INTERVAL = 1.0   # segundos entre ticks de simulación (puedes pausar/ajustar desde GUI)
MAX_HISTORY = 1000          # puntos de historial a mantener por activo
EVENT_PROBABILITY = 0.06    # probabilidad por tick de que ocurra un evento económico aleatorio
INITIAL_CAPITAL = 100_000.0 # capital inicial del jugador

# -----------------------------
# DEFINICIÓN DE ACTIVOS
# -----------------------------
# Cada activo tendrá: nombre, tipo, precio inicial, volatilidad base
ASSETS_TEMPLATE = [
    # Acciones (ficticias)
    {"id": "ACME", "name": "Acme Industries", "type": "Accion", "price": 120.0, "vol": 0.02},
    {"id": "NOVA", "name": "NovaTech", "type": "Accion", "price": 85.0,  "vol": 0.03},
    {"id": "SOLV", "name": "Solvencia SA", "type": "Accion", "price": 230.0, "vol": 0.015},
    # Criptomonedas simuladas
    {"id": "ZCOIN", "name": "ZetaCoin", "type": "Crypto", "price": 3.2,   "vol": 0.08},
    {"id": "PYRA",  "name": "PyraToken", "type": "Crypto", "price": 0.45,  "vol": 0.10},
    # Materias primas
    {"id": "ORO",   "name": "Oro", "type": "Commodities", "price": 1800.0, "vol": 0.01},
    {"id": "PET",   "name": "Petroleo", "type": "Commodities", "price": 65.0,   "vol": 0.02},
]

# -----------------------------
# UTILIDADES
# -----------------------------
def now_ts():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

def clamp(x, a, b):
    return max(a, min(b, x))

# -----------------------------
# CLASES PRINCIPALES
# -----------------------------
class Asset:
    """Representa un activo en el mercado."""
    def __init__(self, spec):
        self.id = spec["id"]
        self.name = spec["name"]
        self.type = spec["type"]
        self.price = float(spec["price"])
        self.base_vol = float(spec["vol"])
        # historial (time, price)
        self.history = deque(maxlen=MAX_HISTORY)
        self.history.append((datetime.utcnow(), self.price))
        # impacto acumulado por eventos (factor multiplicativo temporal)
        self.event_impact = 1.0

    def tick_price(self, market_trend=0.0, external_vol=0.0):
        """
        Actualiza el precio usando un paso estilo geometric random walk,
        afectado por market_trend (pequeño ajuste global) y external_vol.
        """
        # volatilidad efectiva
        vol = self.base_vol + external_vol
        # aleatoriedad normal aproximada
        rnd = random.gauss(0, 1)
        # multiplicador log-normal
        drift = market_trend
        change_factor = math.exp(drift + vol * rnd)
        old = self.price
        self.price *= change_factor * self.event_impact
        # evitar precios absurdos
        if self.price < 0.0001:
            self.price = 0.0001
        # registro
        self.history.append((datetime.utcnow(), self.price))
        # decaimiento del impacto de evento (si hay)
        self.event_impact = 1.0  # efectos puntuales aplicados en tick externo
        # retorno cambio porcentual
        return (self.price - old) / old

    def apply_event(self, multiplier):
        """Aplica un evento que afecte al precio multiplicativamente."""
        self.event_impact *= multiplier

class Market:
    """Administra todos los activos, genera eventos y regula la dinámica global."""
    def __init__(self):
        self.assets = {spec["id"]: Asset(spec) for spec in ASSETS_TEMPLATE}
        self.time = 0
        self.inflation = 0.02  # inflación anual simplificada
        self.market_sentiment = 0.0  # -1 a 1, afecta tendencia
        self.volatility_index = 0.02 # VIX-like scalar
        self.event_log = []

    def step(self):
        """Un tick de simulación: actualizar precios, generar eventos ocasionalmente."""
        self.time += 1
        # pequeño cambio de sentimiento aleatorio
        self.market_sentiment += random.gauss(0, 0.002)
        self.market_sentiment = clamp(self.market_sentiment, -0.5, 0.5)
        # volatility index cambia algo
        self.volatility_index += random.gauss(0, 0.001)
        self.volatility_index = clamp(self.volatility_index, 0.005, 0.18)
        # inflación se ajusta lentamente
        self.inflation += random.gauss(0, 0.0001)
        self.inflation = max(0.0, self.inflation)

        # posibilidad de evento económico
        if random.random() < EVENT_PROBABILITY:
            self.generate_event()

        # actualizar cada activo
        changes = {}
        for aid, asset in self.assets.items():
            # market trend: función de sentimiento y del tipo de activo
            trend = self.market_sentiment * (0.5 if asset.type == "Commodities" else 1.0)
            # external vol depende de volatility_index y tipo
            ext_vol = self.volatility_index * (1.5 if asset.type == "Crypto" else 1.0)
            pct = asset.tick_price(market_trend=trend * 0.001, external_vol=ext_vol)
            changes[aid] = pct
        return changes

    def generate_event(self):
        """Genera un evento aleatorio que afecta activos y la economía."""
        ev_types = [
            ("Crisis financiera", -0.25),
            ("Inflación alta", None),
            ("Guerra regional", -0.12),
            ("Descubrimiento tecnológico", 0.20),
            ("Regulación favorable", 0.10),
            ("Caída de petróleo", -0.15),
            ("Auge del oro", 0.12),
            ("Hack masivo cripto", -0.35)
        ]
        ev, base_impact = random.choice(ev_types)
        timestamp = now_ts()
        description = f"{timestamp} - {ev}"
        # aplicar impacto según tipo
        if ev == "Inflación alta":
            # subir inflación y afectar negativamente acciones, positivo a materias primas
            self.inflation += 0.02
            self.market_sentiment -= 0.06
            for asset in self.assets.values():
                if asset.type == "Commodities":
                    asset.apply_event(1.06)
                else:
                    asset.apply_event(0.94)
        elif ev == "Descubrimiento tecnológico":
            # beneficia tecnológicas (NOVA, ACME), perjudica otras
            self.market_sentiment += 0.06
            for asset in self.assets.values():
                if "Tech" in asset.name or asset.id in ("NOVA",):
                    asset.apply_event(1.35)
                else:
                    asset.apply_event(0.96)
        elif ev == "Hack masivo cripto":
            for asset in self.assets.values():
                if asset.type == "Crypto":
                    asset.apply_event(0.6)
            self.market_sentiment -= 0.08
        elif ev == "Crisis financiera":
            # afecta a la mayoría duramente
            self.market_sentiment -= 0.2
            self.volatility_index *= 1.6
            for asset in self.assets.values():
                asset.apply_event(0.7)
        elif ev == "Guerra regional":
            self.market_sentiment -= 0.1
            for asset in self.assets.values():
                if asset.type == "Commodities":
                    asset.apply_event(1.15)
                else:
                    asset.apply_event(0.88)
        elif ev == "Regulación favorable":
            self.market_sentiment += 0.08
            for asset in self.assets.values():
                asset.apply_event(1.08)
        elif ev == "Caída de petróleo":
            # petróleo baja, otras se ajustan
            for asset in self.assets.values():
                if asset.id == "PET":
                    asset.apply_event(0.7)
                elif asset.type == "Accion":
                    asset.apply_event(0.95)
        elif ev == "Auge del oro":
            for asset in self.assets.values():
                if asset.id == "ORO":
                    asset.apply_event(1.2)
                else:
                    asset.apply_event(0.97)
        # guardar log
        self.event_log.append((datetime.utcnow(), ev))
        print(f"[EVENTO] {description}")

# -----------------------------
# AGENTES / INVERSORES SIMULADOS
# -----------------------------
class Agent:
    """Inversionista virtual que opera automáticamente según su perfil."""
    def __init__(self, name, profile="equilibrado", capital=50_000.0):
        self.name = name
        self.profile = profile  # conservador, equilibrado, agresivo
        self.cash = float(capital)
        self.portfolio = {}  # {asset_id: cantidad}
        self.history_trades = []  # registro de operaciones

    def net_worth(self, market: Market):
        total = self.cash
        for aid, qty in self.portfolio.items():
            asset = market.assets.get(aid)
            if asset:
                total += qty * asset.price
        return total

    def decide_and_trade(self, market: Market):
        """
        Decide comprar/vender según perfil básico:
        - conservador: comprar activos con baja volatilidad cuando caen un poco, mantener
        - equilibrado: mezcla, reequilibrio moderado
        - agresivo: busca criptos con momentum positivo (compra) y vende en ganancias rápidas
        """
        actions = []
        # número de intentos de trade por tick según perfil
        attempts = {"conservador": 1, "equilibrado": 2, "agresivo": 4}[self.profile]
        for _ in range(attempts):
            aid = random.choice(list(market.assets.keys()))
            asset = market.assets[aid]
            # obtener último cambio porcentual aproximado
            last_pct = 0.0
            if len(asset.history) >= 2:
                p1 = asset.history[-2][1]
                p2 = asset.history[-1][1]
                last_pct = (p2 - p1) / p1
            # reglas
            if self.profile == "conservador":
                # compra un poco cuando el precio cae y es commodity o acción de baja vol
                if last_pct < -0.005 and asset.type in ("Accion", "Commodities") and asset.base_vol < 0.03:
                    qty = (self.cash * 0.05) // asset.price
                    if qty >= 1:
                        actions.append(("buy", aid, int(qty)))
                # vende pequeñas posiciones en ganancias
                elif last_pct > 0.02 and aid in self.portfolio:
                    qty = max(1, int(self.portfolio[aid] * 0.3))
                    actions.append(("sell", aid, qty))
            elif self.profile == "equilibrado":
                # compra en dips moderados, vende si hay buena subida
                if last_pct < -0.01:
                    qty = (self.cash * 0.08) // asset.price
                    if qty >= 1:
                        actions.append(("buy", aid, int(qty)))
                elif last_pct > 0.03 and aid in self.portfolio:
                    qty = max(1, int(self.portfolio[aid] * 0.4))
                    actions.append(("sell", aid, qty))
            else:  # agresivo
                # momentum chasing para cryptos
                if asset.type == "Crypto" and last_pct > 0.02 and self.cash > asset.price:
                    qty = (self.cash * 0.2) // asset.price
                    if qty >= 1:
                        actions.append(("buy", aid, int(qty)))
                # cortar pérdidas rápido
                if aid in self.portfolio and last_pct < -0.03:
                    qty = max(1, int(self.portfolio[aid] * 0.8))
                    actions.append(("sell", aid, qty))
            # ejecutar acciones
            for act, a, q in actions:
                if act == "buy":
                    self._buy(market, a, q)
                else:
                    self._sell(market, a, q)
            # limpiar acciones para siguiente iter
            actions.clear()

    def _buy(self, market: Market, aid, qty):
        asset = market.assets.get(aid)
        if asset is None or qty <= 0:
            return False
        cost = asset.price * qty
        if cost <= self.cash:
            self.cash -= cost
            self.portfolio[aid] = self.portfolio.get(aid, 0) + qty
            self.history_trades.append((datetime.utcnow(), "BUY", aid, qty, asset.price))
            return True
        return False

    def _sell(self, market: Market, aid, qty):
        if qty <= 0 or aid not in self.portfolio or self.portfolio[aid] <= 0:
            return False
        qty = min(qty, self.portfolio[aid])
        asset = market.assets.get(aid)
        proceeds = asset.price * qty
        self.cash += proceeds
        self.portfolio[aid] -= qty
        if self.portfolio[aid] <= 0:
            del self.portfolio[aid]
        self.history_trades.append((datetime.utcnow(), "SELL", aid, qty, asset.price))
        return True

# -----------------------------
# JUGADOR HUMANO
# -----------------------------
class Player:
    """Representa al jugador humano que opera desde la GUI."""
    def __init__(self, capital=INITIAL_CAPITAL):
        self.cash = float(capital)
        self.portfolio = {}
        self.history_trades = []

    def buy(self, market: Market, aid, qty):
        asset = market.assets.get(aid)
        if asset is None:
            return False, "Activo no encontrado"
        if qty <= 0:
            return False, "Cantidad inválida"
        cost = asset.price * qty
        if cost > self.cash:
            return False, f"Fondos insuficientes. Necesitas {cost:.2f}, tienes {self.cash:.2f}"
        self.cash -= cost
        self.portfolio[aid] = self.portfolio.get(aid, 0) + qty
        self.history_trades.append((datetime.utcnow(), "BUY", aid, qty, asset.price))
        return True, f"Comprado {qty} de {aid} a {asset.price:.2f} (costó {cost:.2f})"

    def sell(self, market: Market, aid, qty):
        if aid not in self.portfolio or self.portfolio[aid] <= 0:
            return False, "No posees ese activo"
        if qty <= 0:
            return False, "Cantidad inválida"
        qty = min(qty, self.portfolio[aid])
        asset = market.assets.get(aid)
        proceeds = asset.price * qty
        self.cash += proceeds
        self.portfolio[aid] -= qty
        if self.portfolio[aid] <= 0:
            del self.portfolio[aid]
        self.history_trades.append((datetime.utcnow(), "SELL", aid, qty, asset.price))
        return True, f"Vendido {qty} de {aid} a {asset.price:.2f} (recibiste {proceeds:.2f})"

    def net_worth(self, market: Market):
        total = self.cash
        for aid, qty in self.portfolio.items():
            asset = market.assets.get(aid)
            if asset:
                total += qty * asset.price
        return total

# -----------------------------
# SIMULADOR Y HILOS
# -----------------------------
class Simulator:
    def __init__(self, gui=None):
        self.market = Market()
        # agentes (ejemplo: 3 agentes)
        self.agents = [
            Agent("Alice", "conservador", capital=60_000.0),
            Agent("Bob",   "equilibrado", capital=80_000.0),
            Agent("Cami",  "agresivo", capital=40_000.0),
        ]
        self.player = Player(capital=INITIAL_CAPITAL)
        self.running = False
        self.paused = False
        self.gui = gui
        self.tick_count = 0
        # registro global de operaciones (para CSV)
        self.global_trades = []
        # Lock para sincronizar acceso entre GUI y hilo
        self.lock = threading.RLock()

    def start(self):
        with self.lock:
            if self.running:
                return
            self.running = True
            self.paused = False
        t = threading.Thread(target=self._run_loop, daemon=True)
        t.start()

    def pause_toggle(self):
        with self.lock:
            self.paused = not self.paused
        return self.paused

    def stop(self):
        with self.lock:
            self.running = False

    def _run_loop(self):
        while True:
            with self.lock:
                if not self.running:
                    break
                if self.paused:
                    time.sleep(0.2)
                    continue
            # un tick del mercado
            changes = self.market.step()
            self.tick_count += 1
            # agentes deciden y operan
            for agent in self.agents:
                agent.decide_and_trade(self.market)
                # mover trades al global_trades (simples)
                for h in agent.history_trades:
                    # cada history_trades puede crecer; vaciarlo al global
                    self.global_trades.append((agent.name, *h))
                agent.history_trades.clear()
            # actualizar GUI si existe
            if self.gui:
                try:
                    self.gui.on_market_update()
                except Exception as e:
                    print("Error actualizando GUI:", e)
            # sueño entre ticks
            time.sleep(SIMULATION_INTERVAL)

    # Helpers para guardar CSV
    def save_price_history_csv(self, path):
        rows = []
        for aid, asset in self.market.assets.items():
            for ts, price in asset.history:
                rows.append({"asset": aid, "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"), "price": price})
        df = pd.DataFrame(rows) if PANDAS_AVAILABLE else None
        if PANDAS_AVAILABLE:
            df.to_csv(path, index=False)
        else:
            # escribir CSV manualmente
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["asset", "timestamp", "price"])
                writer.writeheader()
                for r in rows:
                    writer.writerow(r)

    def save_trades_csv(self, path):
        rows = []
        # trades del jugador
        for h in self.player.history_trades:
            rows.append({"actor": "PLAYER", "timestamp": h[0].strftime("%Y-%m-%d %H:%M:%S"),
                         "type": h[1], "asset": h[2], "qty": h[3], "price": h[4]})
        # trades global (agentes)
        for g in self.global_trades:
            # g = (agent_name, datetime, type, aid, qty, price)
            rows.append({"actor": g[0], "timestamp": g[1].strftime("%Y-%m-%d %H:%M:%S"),
                         "type": g[2], "asset": g[3], "qty": g[4], "price": g[5]})
        if PANDAS_AVAILABLE:
            pd.DataFrame(rows).to_csv(path, index=False)
        else:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["actor", "timestamp", "type", "asset", "qty", "price"])
                writer.writeheader()
                for r in rows:
                    writer.writerow(r)

# -----------------------------
# INTERFAZ GRÁFICA (Tkinter)
# -----------------------------
class GUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador de Economía y Bolsa - Python 3.10.10")
        self.sim = Simulator(gui=self)
        self.selected_asset = tk.StringVar()
        self.selected_asset.set(next(iter(self.sim.market.assets.keys())))
        self._build_ui()
        # dibujar inicial
        self._init_plot()
        self.update_stats_labels()
        # medir actualización periódica de GUI gráfica
        self._schedule_plot_update()

    def _build_ui(self):
        # panel superior: controles
        frm_top = ttk.Frame(self.root)
        frm_top.pack(side=tk.TOP, fill=tk.X, padx=6, pady=6)

        self.btn_start = ttk.Button(frm_top, text="Iniciar simulación", command=self.start_sim)
        self.btn_start.pack(side=tk.LEFT, padx=4)

        self.btn_pause = ttk.Button(frm_top, text="Pausar", command=self.pause_sim, state=tk.DISABLED)
        self.btn_pause.pack(side=tk.LEFT, padx=4)

        self.btn_save_prices = ttk.Button(frm_top, text="Guardar historial (precios)", command=self.save_prices)
        self.btn_save_prices.pack(side=tk.LEFT, padx=4)

        self.btn_save_trades = ttk.Button(frm_top, text="Guardar operaciones", command=self.save_trades)
        self.btn_save_trades.pack(side=tk.LEFT, padx=4)

        ttk.Label(frm_top, text="Activo:").pack(side=tk.LEFT, padx=(10,2))
        assets = list(self.sim.market.assets.keys())
        self.sel_asset = ttk.Combobox(frm_top, values=assets, state="readonly", textvariable=self.selected_asset, width=8)
        self.sel_asset.pack(side=tk.LEFT)

        ttk.Label(frm_top, text="Cant:").pack(side=tk.LEFT, padx=(8,2))
        self.entry_qty = ttk.Entry(frm_top, width=8)
        self.entry_qty.insert(0, "1")
        self.entry_qty.pack(side=tk.LEFT)

        self.btn_buy = ttk.Button(frm_top, text="Comprar", command=self.buy_asset, state=tk.NORMAL)
        self.btn_buy.pack(side=tk.LEFT, padx=4)
        self.btn_sell = ttk.Button(frm_top, text="Vender", command=self.sell_asset, state=tk.NORMAL)
        self.btn_sell.pack(side=tk.LEFT, padx=4)

        # panel medio: gráfico y tabla resumen
        frm_mid = ttk.Frame(self.root)
        frm_mid.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=6, pady=6)

        # figura matplotlib
        self.fig = Figure(figsize=(8,4), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=frm_mid)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # panel derecho: estado y portafolio
        frm_right = ttk.Frame(frm_mid, width=300)
        frm_right.pack(side=tk.LEFT, fill=tk.Y, padx=(6,0))

        ttk.Label(frm_right, text="Jugador (tú)").pack(anchor=tk.W)
        self.lbl_cash = ttk.Label(frm_right, text="Efectivo: 0.00")
        self.lbl_cash.pack(anchor=tk.W)
        self.lbl_net = ttk.Label(frm_right, text="Patrimonio neto: 0.00")
        self.lbl_net.pack(anchor=tk.W)
        self.lbl_infl = ttk.Label(frm_right, text="Inflación: 0.00")
        self.lbl_infl.pack(anchor=tk.W)
        self.lbl_sent = ttk.Label(frm_right, text="Sentimiento mercado: 0.00")
        self.lbl_sent.pack(anchor=tk.W)

        ttk.Separator(frm_right, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=4)
        ttk.Label(frm_right, text="Tu portafolio:").pack(anchor=tk.W)
        self.lst_port = tk.Text(frm_right, width=36, height=10)
        self.lst_port.pack()

        ttk.Separator(frm_right, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=4)
        ttk.Label(frm_right, text="Agentes (resumen):").pack(anchor=tk.W)
        self.lst_agents = tk.Text(frm_right, width=36, height=8)
        self.lst_agents.pack()

        # panel inferior: log y controles de velocidad
        frm_bottom = ttk.Frame(self.root)
        frm_bottom.pack(side=tk.TOP, fill=tk.X, padx=6, pady=6)

        ttk.Label(frm_bottom, text="Intervalo (s):").pack(side=tk.LEFT)
        self.spin_interval = ttk.Spinbox(frm_bottom, from_=0.1, to=5.0, increment=0.1, width=6, command=self._change_interval)
        self.spin_interval.set(str(SIMULATION_INTERVAL))
        self.spin_interval.pack(side=tk.LEFT, padx=4)

        self.btn_snapshot = ttk.Button(frm_bottom, text="Resumen final (snapshot)", command=self.show_snapshot)
        self.btn_snapshot.pack(side=tk.LEFT, padx=6)

        self.log_text = tk.Text(self.root, height=6)
        self.log_text.pack(fill=tk.X, padx=6, pady=(0,6))
        self.log("Interfaz lista. Presiona 'Iniciar simulación' para comenzar.")

    def _init_plot(self):
        self.ax.clear()
        self.ax.set_title("Precio del activo seleccionado")
        self.ax.set_xlabel("Ticks")
        self.ax.set_ylabel("Precio")
        self.canvas.draw()

    def _schedule_plot_update(self):
        # actualización periódica del gráfico cada 1 segundo GUI-side
        self._update_plot()
        self.root.after(1000, self._schedule_plot_update)

    def _update_plot(self):
        # actualiza gráfico con datos del activo seleccionado
        aid = self.selected_asset.get()
        asset = self.sim.market.assets.get(aid)
        if asset is None:
            return
        times = [t for t, p in asset.history]
        prices = [p for t, p in asset.history]
        self.ax.clear()
        self.ax.plot(prices, linewidth=1)
        self.ax.set_title(f"{asset.name} ({asset.id}) - Tipo: {asset.type}")
        self.ax.set_ylabel("Precio")
        # dibujar pequeñas barras que simulen velas (open-close) simplificadas
        if len(prices) >= 4:
            opens = prices[:-1]
            closes = prices[1:]
            x = list(range(len(closes)))
            # rectángulos sencillos
            for i, (o, c) in enumerate(zip(opens, closes)):
                color = "g" if c >= o else "r"
                self.ax.vlines(i, o, c, linewidth=2, alpha=0.6)
        self.ax.grid(True, linestyle=':', linewidth=0.4)
        self.canvas.draw()

    def start_sim(self):
        self.sim.start()
        self.btn_start.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.NORMAL, text="Pausar")
        self.log("Simulación iniciada.")
        # activar botones
        self.btn_buy.config(state=tk.NORMAL)
        self.btn_sell.config(state=tk.NORMAL)

    def pause_sim(self):
        paused = self.sim.pause_toggle()
        if paused:
            self.btn_pause.config(text="Continuar")
            self.log("Simulación en pausa.")
        else:
            self.btn_pause.config(text="Pausar")
            self.log("Simulación reanudada.")

    def buy_asset(self):
        aid = self.selected_asset.get()
        try:
            qty = int(self.entry_qty.get())
        except Exception:
            messagebox.showerror("Error", "Cantidad inválida")
            return
        ok, msg = self.sim.player.buy(self.sim.market, aid, qty)
        if ok:
            self.log(msg)
        else:
            self.log("ERROR: " + msg)
        self.update_stats_labels()

    def sell_asset(self):
        aid = self.selected_asset.get()
        try:
            qty = int(self.entry_qty.get())
        except Exception:
            messagebox.showerror("Error", "Cantidad inválida")
            return
        ok, msg = self.sim.player.sell(self.sim.market, aid, qty)
        if ok:
            self.log(msg)
        else:
            self.log("ERROR: " + msg)
        self.update_stats_labels()

    def save_prices(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            self.sim.save_price_history_csv(path)
            self.log(f"Historial de precios guardado en {path}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar: {e}")

    def save_trades(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            self.sim.save_trades_csv(path)
            self.log(f"Operaciones guardadas en {path}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar: {e}")

    def on_market_update(self):
        # llamado por el simulador en cada tick (hilo de simulación)
        # actualizamos texto y, si queremos, volcamos log
        self.update_stats_labels()
        # opcional: mostrar eventos recientes en log
        if self.sim.market.event_log:
            # mostrar último evento si no mostrado
            last_ev = self.sim.market.event_log[-1]
            ev_str = f"[EVENT] {last_ev[0].strftime('%Y-%m-%d %H:%M:%S')} - {last_ev[1]}"
            self.log(ev_str)

    def update_stats_labels(self):
        # actualizar etiquetas de efectivo y portafolio en GUI thread-safe
        def upd():
            cash = self.sim.player.cash
            net = self.sim.player.net_worth(self.sim.market)
            self.lbl_cash.config(text=f"Efectivo: {cash:,.2f}")
            self.lbl_net.config(text=f"Patrimonio neto: {net:,.2f}")
            self.lbl_infl.config(text=f"Inflación (model): {self.sim.market.inflation:.4f}")
            self.lbl_sent.config(text=f"Sentimiento mercado: {self.sim.market.market_sentiment:.3f}")
            # portafolio
            self.lst_port.delete("1.0", tk.END)
            for aid, qty in self.sim.player.portfolio.items():
                asset = self.sim.market.assets.get(aid)
                if asset:
                    self.lst_port.insert(tk.END, f"{aid}: {qty} @ {asset.price:.2f} = {qty*asset.price:,.2f}\n")
            # agentes
            self.lst_agents.delete("1.0", tk.END)
            for ag in self.sim.agents:
                nw = ag.net_worth(self.sim.market)
                self.lst_agents.insert(tk.END, f"{ag.name} ({ag.profile}): {nw:,.2f}\n")
        # ejecutar en hilo principal
        self.root.after(1, upd)

    def _change_interval(self):
        try:
            v = float(self.spin_interval.get())
            if v <= 0:
                return
            global SIMULATION_INTERVAL
            SIMULATION_INTERVAL = v
            self.log(f"Intervalo actualizado a {v} s/tick")
        except Exception:
            pass

    def log(self, text):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {text}\n")
        self.log_text.see(tk.END)

    def show_snapshot(self):
        # muestra un resumen final: ganancias/perdidas del jugador comparadas con capital inicial
        nw = self.sim.player.net_worth(self.sim.market)
        pnl = nw - INITIAL_CAPITAL
        pct = (pnl / INITIAL_CAPITAL) * 100
        msg = f"Snapshot:\nPatrimonio neto: {nw:,.2f}\nGanancia/Pérdida: {pnl:,.2f} ({pct:.2f}%)\n\n¿Deseas guardar historial y operaciones?"
        if messagebox.askyesno("Snapshot", msg):
            self.save_prices()
            self.save_trades()

# -----------------------------
# EJECUCIÓN
# -----------------------------
def main():
    root = tk.Tk()
    gui = GUI(root)
    root.protocol("WM_DELETE_WINDOW", lambda: on_closing(root, gui))
    root.mainloop()

def on_closing(root, gui):
    if messagebox.askokcancel("Salir", "¿Deseas salir de la simulación?"):
        try:
            gui.sim.stop()
        except Exception:
            pass
        root.destroy()

if __name__ == "__main__":
    main()
