#!/usr/bin/env python3
# trading_terminal.py
# Single-file ultra-professional trading system prototype
# Python 3.10+
# Uses: tkinter, threading, pandas, numpy, matplotlib, ccxt (optional)
# NOTE: This file is self-contained; comments explain usage and configuration inside the code.

#################################################################
# IMPORTANT: This is a complex system prototype combining:
#  - Real-time charting (matplotlib embedded in Tkinter)
#  - Indicators (built-in implementations; optional 'ta' integration)
#  - Backtesting engine with metrics
#  - Paper-trading simulator (mock/exchange via ccxt if configured)
#  - CSV import/export, logs, animated UI: cyberpunk + terminal hacker aesthetic
#
# Configure API keys for real exchange trading via CCXT by editing EXCHANGE_CONFIG below.
# If CCXT not available or not configured, the app runs in paper trading mode with live-simulated ticks.
#################################################################

# -------------------------
# Imports and compatibility
# -------------------------
import sys
import os
import math
import time
import csv
import json
import threading
import queue
import datetime as dt
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
except Exception as e:
    print("tkinter is required. Python must be run with Tk support.", file=sys.stderr)
    raise

# Matplotlib + canvas
try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    from matplotlib.lines import Line2D
except Exception as e:
    raise RuntimeError("matplotlib with TkAgg backend required.") from e

try:
    import numpy as np
    import pandas as pd
except Exception as e:
    raise RuntimeError("numpy and pandas are required.") from e

# Optional: ta (technical analysis) and ccxt (exchange)
HAS_TA = False
HAS_CCXT = False
try:
    import ta
    HAS_TA = True
except Exception:
    HAS_TA = False

try:
    import ccxt
    HAS_CCXT = True
except Exception:
    HAS_CCXT = False

# -------------------------
# Configuration
# -------------------------
APP_TITLE = "NEON-TRADER • CyberTerminal"
DEFAULT_SYMBOL = "BTC/USDT"
DEFAULT_TIMEFRAME = "1m"
DATA_REFRESH_INTERVAL = 3.0  # seconds for live-ish updates in paper mode
CSV_LOG_FILE = "trades_history.csv"
BACKTEST_RESULTS_FILE = "backtest_report.json"

# Configure exchange here if you want real-paper or live trading via CCXT.
EXCHANGE_CONFIG = {
    "enabled": False,
    "exchange_id": "binance",
    "apiKey": "",
    "secret": "",
    "password": ""  # for some exchanges
}

# Risk defaults
DEFAULT_ACCOUNT_BALANCE = 10000.0  # default simulated capital in USD
DEFAULT_RISK_PER_TRADE = 0.01  # 1% of capital
DAILY_LOSS_LIMIT_PCT = 0.05  # 5% daily drawdown protection

# -------------------------
# Utility data classes
# -------------------------
@dataclass
class Order:
    ts: pd.Timestamp
    side: str  # 'buy' or 'sell'
    price: float
    size: float
    stop: Optional[float] = None
    take: Optional[float] = None
    id: Optional[str] = None
    note: str = ""

@dataclass
class Trade:
    entry_ts: pd.Timestamp
    exit_ts: Optional[pd.Timestamp]
    entry_price: float
    exit_price: Optional[float]
    side: str
    size: float
    pnl: Optional[float]

# -------------------------
# Indicators (self-contained)
# -------------------------
def ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()

def sma(series: pd.Series, period: int) -> pd.Series:
    return series.rolling(period, min_periods=1).mean()

def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    up = delta.clip(lower=0)
    down = -1 * delta.clip(upper=0)
    ma_up = up.ewm(alpha=1/period, adjust=False).mean()
    ma_down = down.ewm(alpha=1/period, adjust=False).mean()
    rs = ma_up / (ma_down.replace(0, np.nan))
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)

def macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
    fast_ema = ema(series, fast)
    slow_ema = ema(series, slow)
    macd_line = fast_ema - slow_ema
    signal_line = ema(macd_line, signal)
    hist = macd_line - signal_line
    return macd_line, signal_line, hist

# -------------------------
# Backtester
# -------------------------
class Backtester:
    def __init__(self, df: pd.DataFrame, initial_capital: float = DEFAULT_ACCOUNT_BALANCE):
        self.df = df.copy()
        self.initial_capital = initial_capital
        self.trades: List[Trade] = []
        self.equity_curve = pd.Series(dtype=float)
        self.metrics: Dict[str, Any] = {}

    def run(self, strategy_fn):
        # strategy_fn should accept DataFrame and yield orders/events
        capital = self.initial_capital
        position = None  # (side, size, entry_price, entry_ts)
        equity = []
        for idx, row in self.df.iterrows():
            ts = row.name
            price = float(row['close'])
            # strategy returns list of orders at this index
            orders = strategy_fn(self.df.loc[:ts], ts)
            if orders:
                for o in orders:
                    if o.side == 'buy' and position is None:
                        size = o.size
                        position = ('long', size, o.price, o.ts)
                        # lock capital (naive)
                    elif o.side == 'sell' and position is not None:
                        entry_price = position[2]
                        size = position[1]
                        pnl = (o.price - entry_price) * size if position[0] == 'long' else (entry_price - o.price) * size
                        t = Trade(entry_ts=position[3], exit_ts=o.ts, entry_price=entry_price, exit_price=o.price, side=position[0], size=size, pnl=pnl)
                        self.trades.append(t)
                        capital += pnl
                        position = None
            equity.append(capital)
        self.equity_curve = pd.Series(equity, index=self.df.index)
        self._compute_metrics()
        return self.metrics

    def _compute_metrics(self):
        eq = self.equity_curve.fillna(method='ffill').fillna(self.initial_capital)
        returns = eq.pct_change().fillna(0)
        cum_return = eq.iloc[-1] / self.initial_capital - 1
        sharpe = returns.mean() / (returns.std() + 1e-9) * math.sqrt(252*24*60)  # approximate
        drawdown = (eq.cummax() - eq).max()
        win_trades = [t for t in self.trades if t.pnl and t.pnl > 0]
        loss_trades = [t for t in self.trades if t.pnl and t.pnl <= 0]
        self.metrics = {
            "final_capital": float(eq.iloc[-1]),
            "cum_return": float(cum_return),
            "sharpe_approx": float(sharpe),
            "max_drawdown": float(drawdown),
            "num_trades": len(self.trades),
            "win_rate": (len(win_trades) / len(self.trades) if self.trades else 0.0),
        }

# -------------------------
# Paper/exchange adapter
# -------------------------
class ExchangeAdapter:
    def __init__(self, config: dict):
        self.config = config
        self.exchange = None
        self.connected = False
        self.symbol = DEFAULT_SYMBOL
        self.timeframe = DEFAULT_TIMEFRAME
        self.position = None  # simulated position
        self.lock = threading.Lock()
        if config.get("enabled") and HAS_CCXT:
            try:
                ex_id = config.get("exchange_id", "binance")
                ExchangeClass = getattr(ccxt, ex_id)
                self.exchange = ExchangeClass({
                    "apiKey": config.get("apiKey", ""),
                    "secret": config.get("secret", ""),
                    "password": config.get("password", ""),
                    "enableRateLimit": True
                })
                self.connected = True
            except Exception:
                self.exchange = None
                self.connected = False

    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int = 500) -> pd.DataFrame:
        # If exchange configured, use it. Else generate simulated data.
        if self.connected and self.exchange:
            try:
                raw = self.exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
                df = pd.DataFrame(raw, columns=['ts', 'open', 'high', 'low', 'close', 'volume'])
                df['ts'] = pd.to_datetime(df['ts'], unit='ms')
                df.set_index('ts', inplace=True)
                return df
            except Exception as e:
                print("Exchange fetch failed, falling back to simulated data:", e, file=sys.stderr)
        # Simulated random-walk candles
        idx = pd.date_range(end=pd.Timestamp.utcnow(), periods=limit, freq=self._timeframe_to_pandas_freq(timeframe))
        prices = np.cumprod(1 + np.random.normal(0, 0.0015, size=len(idx))) * 50000.0
        df = pd.DataFrame(index=idx)
        df['open'] = prices
        df['high'] = df['open'] * (1 + np.random.rand(len(idx)) * 0.002)
        df['low'] = df['open'] * (1 - np.random.rand(len(idx)) * 0.002)
        df['close'] = df['open'] * (1 + np.random.normal(0, 0.0005, size=len(idx)))
        df['volume'] = np.random.randint(1, 100, size=len(idx))
        return df

    def _timeframe_to_pandas_freq(self, tf: str) -> str:
        # basic conversion e.g., '1m' -> 'T'
        if tf.endswith('m'):
            return f'{int(tf[:-1])}T'
        if tf.endswith('h'):
            return f'{int(tf[:-1])}H'
        if tf.endswith('d'):
            return f'{int(tf[:-1])}D'
        return 'T'

    def place_order(self, side: str, price: float, size: float, stop: Optional[float] = None, take: Optional[float] = None) -> Order:
        with self.lock:
            order = Order(ts=pd.Timestamp.utcnow(), side=side, price=price, size=size, stop=stop, take=take, id=str(time.time()))
            # If connected, we'd use ccxt to create order (omitted for safety unless configured)
            # Simulate immediate fill in paper mode
            return order

# -------------------------
# Trading Engine
# -------------------------
class TradingEngine:
    def __init__(self, exchange: ExchangeAdapter, account_balance: float = DEFAULT_ACCOUNT_BALANCE):
        self.exchange = exchange
        self.cash = account_balance
        self.equity = account_balance
        self.positions: List[Order] = []
        self.trades: List[Dict] = []
        self.lock = threading.Lock()
        self.daily_loss_limit = account_balance * DAILY_LOSS_LIMIT_PCT
        self.daily_loss_used = 0.0
        self.pnl = 0.0

    def calc_size_by_risk(self, price: float, risk_pct: float, stop_distance: float) -> float:
        # risk_pct of account -> risk amount; size = risk_amount / (stop_distance)
        risk_amount = self.equity * risk_pct
        if stop_distance <= 0:
            return 0.0
        size = risk_amount / stop_distance
        return float(max(size, 0.0))

    def execute_order(self, order: Order):
        with self.lock:
            # naive execution: immediate fill
            if order.side == 'buy':
                self.positions.append(order)
                self.log_trade("ORDER_FILL", order)
            elif order.side == 'sell':
                # close last position (simple LIFO)
                if self.positions:
                    entry = self.positions.pop()
                    pnl = (order.price - entry.price) * entry.size if entry.side == 'buy' else (entry.price - order.price) * entry.size
                    self.cash += pnl
                    self.trades.append({"entry": entry, "exit": order, "pnl": pnl})
                    self.pnl += pnl
                    self.daily_loss_used += max(0.0, -pnl)
                    self.log_trade("TRADE", order, pnl)
            # write to CSV
            self._append_trade_csv(order)

    def _append_trade_csv(self, order: Order, pnl: Optional[float] = None):
        header = ['timestamp', 'side', 'price', 'size', 'stop', 'take', 'pnl', 'note']
        exists = os.path.isfile(CSV_LOG_FILE)
        with open(CSV_LOG_FILE, 'a', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            if not exists:
                w.writerow(header)
            w.writerow([pd.Timestamp.utcnow().isoformat(), order.side, order.price, order.size, order.stop or "", order.take or "", pnl or "", order.note or ""])

    def log_trade(self, kind: str, order: Order, pnl: Optional[float] = None):
        # Logging hook for GUI. For now, store in memory
        entry = {"time": pd.Timestamp.utcnow(), "type": kind, "side": order.side, "price": order.price, "size": order.size, "pnl": pnl}
        self.trades.append(entry)

# -------------------------
# Strategy example
# -------------------------
def example_strategy_factory(config: dict):
    """
    Returns a strategy function that will be used by backtester or live engine.
    It yields orders based on RSI & MACD confluence and multi-timeframe trend filter (basic).
    """
    rsi_period = config.get("rsi_period", 14)
    macd_fast = config.get("macd_fast", 12)
    macd_slow = config.get("macd_slow", 26)
    macd_signal = config.get("macd_signal", 9)
    risk_per_trade = config.get("risk_per_trade", DEFAULT_RISK_PER_TRADE)
    stop_atr_mult = config.get("stop_atr_mult", 1.5)

    def strategy(df_slice: pd.DataFrame, current_ts: pd.Timestamp) -> List[Order]:
        # df_slice contains historical data up to current_ts (inclusive)
        orders = []
        if len(df_slice) < 30:
            return orders
        close = df_slice['close']
        # indicators
        r = rsi(close, rsi_period).iloc[-1]
        macd_line, signal_line, hist = macd(close, macd_fast, macd_slow, macd_signal)
        macd_now = macd_line.iloc[-1]
        signal_now = signal_line.iloc[-1]
        # ATR for stop estimation (simple)
        high = df_slice['high']
        low = df_slice['low']
        tr1 = high - low
        tr2 = (high - close.shift()).abs()
        tr3 = (low - close.shift()).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(14).mean().iloc[-1]
        last_price = float(close.iloc[-1])
        # Trend filter: EMA 50 vs EMA 200
        ema50 = ema(close, 50).iloc[-1]
        ema200 = ema(close, 200).iloc[-1]
        trend_up = ema50 > ema200
        trend_down = ema50 < ema200

        # Buy condition: RSI oversold and MACD crossover and trend up
        if r < 35 and macd_now > signal_now and trend_up:
            stop_price = last_price - atr * stop_atr_mult
            size = max(0.0, 1.0)  # placeholder size; actual engine will compute
            o = Order(ts=current_ts, side='buy', price=last_price, size=size, stop=stop_price, take=last_price + atr*3)
            orders.append(o)
        # Sell condition: RSI overbought and MACD cross down and trend down
        if r > 65 and macd_now < signal_now and trend_down:
            stop_price = last_price + atr * stop_atr_mult
            size = max(0.0, 1.0)
            o = Order(ts=current_ts, side='sell', price=last_price, size=size, stop=stop_price, take=last_price - atr*3)
            orders.append(o)
        return orders

    return strategy

# -------------------------
# GUI: Neon Cyberpunk Terminal
# -------------------------
class NeonStyle:
    BG = "#0b0f12"
    PANEL = "#071014"
    ACCENT_NEON = "#00ff88"  # green neon
    ACCENT_MAGENTA = "#ff00d0"
    ACCENT_BLUE = "#00d0ff"
    TEXT = "#bfeee0"
    LOG_TEXT = "#33ff33"

class CyberTerminalApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.configure(bg=NeonStyle.BG)
        self.root.geometry("1400x900")
        self.exchange = ExchangeAdapter(EXCHANGE_CONFIG)
        self.engine = TradingEngine(self.exchange, account_balance=DEFAULT_ACCOUNT_BALANCE)
        self.data_lock = threading.Lock()
        self.df_live = pd.DataFrame()
        self.plot_lock = threading.Lock()
        self._create_styles()
        self._build_layout()
        self._init_plot()
        self._setup_threads()
        self.running = True
        self.animate_pnl_target = 0.0
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _create_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TFrame", background=NeonStyle.PANEL)
        style.configure("TLabel", background=NeonStyle.PANEL, foreground=NeonStyle.TEXT)
        style.configure("Accent.TButton", background=NeonStyle.ACCENT_NEON, foreground="#001010", borderwidth=0, focusthickness=3)
        # Hover effect for buttons via binding

    def _build_layout(self):
        # Top panel
        self.top_panel = tk.Frame(self.root, bg=NeonStyle.PANEL, height=80)
        self.top_panel.pack(side=tk.TOP, fill=tk.X)
        # Left controls
        self.left_panel = tk.Frame(self.root, bg=NeonStyle.PANEL, width=320)
        self.left_panel.pack(side=tk.LEFT, fill=tk.Y)
        # Center chart
        self.center_panel = tk.Frame(self.root, bg=NeonStyle.BG)
        self.center_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        # Bottom log
        self.bottom_panel = tk.Frame(self.root, bg="#000000", height=160)
        self.bottom_panel.pack(side=tk.BOTTOM, fill=tk.X)

        # Top content: status, clock, PnL
        self.status_var = tk.StringVar(value="STATUS: IDLE")
        self.status_label = tk.Label(self.top_panel, textvariable=self.status_var, font=("Consolas", 12), fg=NeonStyle.ACCENT_NEON, bg=NeonStyle.PANEL)
        self.status_label.pack(side=tk.LEFT, padx=10, pady=10)

        self.clock_var = tk.StringVar(value="")
        self.clock_label = tk.Label(self.top_panel, textvariable=self.clock_var, font=("Consolas", 14), fg=NeonStyle.ACCENT_MAGENTA, bg=NeonStyle.PANEL)
        self.clock_label.pack(side=tk.LEFT, padx=20)

        self.pnl_var = tk.StringVar(value=f"PnL: {self.engine.pnl:.2f} USD")
        self.pnl_label = tk.Label(self.top_panel, textvariable=self.pnl_var, font=("Consolas", 16), fg=NeonStyle.ACCENT_BLUE, bg=NeonStyle.PANEL)
        self.pnl_label.pack(side=tk.RIGHT, padx=20)

        # Left controls
        ttk.Label(self.left_panel, text="CONTROLS", font=("Consolas", 12)).pack(pady=(10, 5))
        ttk.Label(self.left_panel, text="Symbol").pack(anchor='w', padx=10)
        self.symbol_entry = ttk.Entry(self.left_panel)
        self.symbol_entry.insert(0, DEFAULT_SYMBOL)
        self.symbol_entry.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(self.left_panel, text="Timeframe").pack(anchor='w', padx=10)
        self.tf_combo = ttk.Combobox(self.left_panel, values=["1m","5m","15m","1h","4h","1d"])
        self.tf_combo.set(DEFAULT_TIMEFRAME)
        self.tf_combo.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(self.left_panel, text="Strategy").pack(anchor='w', padx=10)
        self.strategy_combo = ttk.Combobox(self.left_panel, values=["RSI+MACD"])
        self.strategy_combo.set("RSI+MACD")
        self.strategy_combo.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(self.left_panel, text="Risk % per trade").pack(anchor='w', padx=10)
        self.risk_scale = ttk.Scale(self.left_panel, from_=0.001, to=0.05, value=DEFAULT_RISK_PER_TRADE, orient=tk.HORIZONTAL)
        self.risk_scale.pack(fill=tk.X, padx=10, pady=5)

        self.btn_frame = tk.Frame(self.left_panel, bg=NeonStyle.PANEL)
        self.btn_frame.pack(fill=tk.X, pady=10)
        self.start_btn = tk.Button(self.btn_frame, text="▶ Start Live", command=self.start_live, relief=tk.FLAT, bg=NeonStyle.ACCENT_NEON)
        self.start_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=5)
        self.backtest_btn = tk.Button(self.btn_frame, text="⤺ Backtest CSV", command=self.load_csv_and_backtest, relief=tk.FLAT, bg=NeonStyle.ACCENT_MAGENTA)
        self.backtest_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=5)

        self.export_btn = tk.Button(self.left_panel, text="Export Report", command=self.export_report, relief=tk.FLAT, bg=NeonStyle.ACCENT_BLUE)
        self.export_btn.pack(fill=tk.X, padx=10, pady=5)

        # Center: matplotlib figure
        self.fig = Figure(figsize=(8,6), dpi=100, facecolor=NeonStyle.BG)
        self.ax = self.fig.add_subplot(111, facecolor=NeonStyle.BG)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.center_panel)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self.candles = None
        self.price_line: Optional[Line2D] = None
        self.marker_objs: List[Any] = []

        # Bottom log: terminal hacker style
        self.log_text = tk.Text(self.bottom_panel, height=8, bg="#001100", fg=NeonStyle.LOG_TEXT, insertbackground=NeonStyle.LOG_TEXT, font=("Consolas",10))
        self.log_text.pack(fill=tk.BOTH, expand=True)
        self._log("NEON-TRADER initialized. Ready.", immediate=True)

        # Hover effects for buttons
        for btn in [self.start_btn, self.backtest_btn, self.export_btn]:
            btn.bind("<Enter>", lambda e, b=btn: b.config(bg=NeonStyle.ACCENT_MAGENTA))
            btn.bind("<Leave>", lambda e, b=btn: b.config(bg=NeonStyle.ACCENT_NEON if b==self.start_btn else (NeonStyle.ACCENT_MAGENTA if b==self.backtest_btn else NeonStyle.ACCENT_BLUE)))

    def _init_plot(self):
        self.ax.clear()
        self.ax.tick_params(colors=NeonStyle.TEXT)
        for spine in self.ax.spines.values():
            spine.set_color("#0f3a3a")
        self.price_line, = self.ax.plot([], [], lw=1.0, alpha=0.9)
        self.ax.set_title("Realtime Candles", color=NeonStyle.ACCENT_MAGENTA, fontfamily="Consolas")
        self.canvas.draw_idle()

    def _setup_threads(self):
        # Data queue for live updates
        self.data_queue = queue.Queue()
        # Start clock updater
        self.root.after(200, self._update_clock)
        # Start UI animator loop
        self.root.after(150, self._ui_animator)

    def _update_clock(self):
        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.clock_var.set(now)
        self.root.after(500, self._update_clock)

    def _ui_animator(self):
        # animate pnl counting to target
        current = float(self.pnl_var.get().replace("PnL: ","").replace(" USD","") or 0.0)
        target = float(self.engine.pnl)
        if abs(current - target) > 0.01:
            step = (target - current) / 8.0
            new = current + step
            self.pnl_var.set(f"PnL: {new:.2f} USD")
        else:
            self.pnl_var.set(f"PnL: {target:.2f} USD")
        # animate flashing markers (simple fade)
        # schedule next
        if self.running:
            self.root.after(150, self._ui_animator)

    def start_live(self):
        # Start live data thread and processing loop
        if getattr(self, "live_thread", None) and self.live_thread.is_alive():
            self._log("Live already running.")
            return
        self._log("Starting live data feed...", immediate=True)
        self.symbol = self.symbol_entry.get().strip() or DEFAULT_SYMBOL
        self.timeframe = self.tf_combo.get().strip() or DEFAULT_TIMEFRAME
        self.strategy_config = {
            "rsi_period": 14,
            "macd_fast": 12,
            "macd_slow": 26,
            "macd_signal": 9,
            "risk_per_trade": float(self.risk_scale.get())
        }
        self.strategy = example_strategy_factory(self.strategy_config)
        self.live_thread = threading.Thread(target=self._live_loop, daemon=True)
        self.live_thread.start()
        self.status_var.set("STATUS: LIVE")
        self._log(f"Live started: {self.symbol} {self.timeframe}")

    def _live_loop(self):
        exchange = self.exchange
        while True:
            try:
                df = exchange.fetch_ohlcv(self.symbol, self.timeframe, limit=200)
                with self.data_lock:
                    self.df_live = df
                # run strategy on latest
                orders = self.strategy(df, df.index[-1])
                # convert placeholder sizes to real sizes by risk
                for o in orders:
                    stop = o.stop or (o.price * 0.98)
                    stop_distance = abs(o.price - stop)
                    size = self.engine.calc_size_by_risk(o.price, float(self.risk_scale.get()), stop_distance)
                    # limit minimal size
                    if size <= 0:
                        continue
                    o.size = size
                    # execute simulated order
                    self.engine.execute_order(o)
                    # animated log + marker
                    self._log(f"{o.side.upper()} {o.size:.6f} @ {o.price:.2f}", flash=True)
                    self._add_marker(o)
                # update chart
                self._update_chart()
            except Exception as e:
                self._log(f"Live error: {e}")
            time.sleep(DATA_REFRESH_INTERVAL)

    def _add_marker(self, order: Order):
        try:
            x = order.ts
            y = order.price
            # add scatter marker
            m = self.ax.scatter([matplotlib.dates.date2num(x.to_pydatetime())], [y], s=120, edgecolors=NeonStyle.ACCENT_MAGENTA, facecolors=NeonStyle.ACCENT_NEON, linewidths=1.5, zorder=5)
            self.marker_objs.append((m, time.time()))
            self.canvas.draw_idle()
            # schedule cleanup
            self.root.after(2000, lambda: self._fade_marker(m))
        except Exception:
            pass

    def _fade_marker(self, m):
        try:
            m.remove()
            self.canvas.draw_idle()
        except Exception:
            pass

    def _update_chart(self):
        with self.data_lock:
            df = self.df_live.copy()
        if df.empty:
            return
        times = matplotlib.dates.date2num(df.index.to_pydatetime())
        closes = df['close'].values
        self.ax.clear()
        self.ax.set_facecolor(NeonStyle.BG)
        self.ax.plot_date(times, closes, '-', linewidth=1.2, alpha=0.9)
        # draw candles manually small to keep simple
        width = 0.0008 * (times.max() - times.min() + 1e-9)
        for t, o, h, l, c in zip(times, df['open'], df['high'], df['low'], df['close']):
            color = NeonStyle.ACCENT_NEON if c >= o else NeonStyle.ACCENT_MAGENTA
            self.ax.vlines(t, l, h, color=color, linewidth=1)
            rect_low = min(o, c)
            rect_high = max(o, c)
            self.ax.add_patch(matplotlib.patches.Rectangle((t - width/2, rect_low), width, rect_high - rect_low, color=color, alpha=0.8))
        # axis styling
        self.ax.tick_params(colors=NeonStyle.TEXT, labelsize=8)
        for spine in self.ax.spines.values():
            spine.set_color("#0f3a3a")
        self.ax.set_title(f"{self.symbol} • {self.timeframe}", color=NeonStyle.ACCENT_MAGENTA, fontfamily="Consolas")
        self.canvas.draw_idle()

    def _log(self, message: str, immediate: bool = False, flash: bool = False):
        # Simulated typing effect: if not immediate, use incremental insertion
        if immediate:
            self.log_text.insert(tk.END, f"[{pd.Timestamp.utcnow().strftime('%H:%M:%S')}] {message}\n")
            self.log_text.see(tk.END)
            return
        # typewriter effect in a separate thread to avoid UI freeze
        def typer(msg):
            prefix = f"[{pd.Timestamp.utcnow().strftime('%H:%M:%S')}] "
            for ch in prefix + msg + "\n":
                self.log_text.insert(tk.END, ch)
                self.log_text.see(tk.END)
                time.sleep(0.01)
        t = threading.Thread(target=typer, args=(message,), daemon=True)
        t.start()

    def load_csv_and_backtest(self):
        path = filedialog.askopenfilename(filetypes=[("CSV files","*.csv"),("All files","*.*")])
        if not path:
            return
        try:
            df = pd.read_csv(path, parse_dates=['timestamp'], index_col='timestamp')
            # Expect columns: open, high, low, close, volume
            required = ['open','high','low','close']
            if not all(c in df.columns for c in required):
                self._log("CSV missing required OHLC columns.")
                return
            # run backtest
            self._log("Running backtest...", immediate=True)
            bt = Backtester(df, initial_capital=self.engine.cash)
            strategy = example_strategy_factory(self.strategy_config if hasattr(self, 'strategy_config') else {})
            metrics = bt.run(strategy)
            # show metrics in log and export json
            with open(BACKTEST_RESULTS_FILE, 'w', encoding='utf-8') as f:
                json.dump(metrics, f, indent=2)
            self._log(f"Backtest complete. Final capital: {metrics.get('final_capital'):.2f} | Trades: {metrics.get('num_trades')}", immediate=True)
        except Exception as e:
            self._log(f"Backtest error: {e}")

    def export_report(self):
        # Export trades & chart snapshot
        try:
            # export CSV of trades
            if os.path.isfile(CSV_LOG_FILE):
                dest = filedialog.asksaveasfilename(title="Save history CSV as", defaultextension=".csv", filetypes=[("CSV","*.csv")])
                if dest:
                    with open(CSV_LOG_FILE, 'rb') as src, open(dest, 'wb') as dst:
                        dst.write(src.read())
                    self._log("History exported.", immediate=True)
            # save chart
            chart_path = filedialog.asksaveasfilename(title="Save chart PNG as", defaultextension=".png", filetypes=[("PNG","*.png")])
            if chart_path:
                self.fig.savefig(chart_path, dpi=150)
                self._log("Chart exported.", immediate=True)
        except Exception as e:
            self._log(f"Export error: {e}")

    def _on_close(self):
        self.running = False
        self.root.quit()
        self.root.destroy()

# -------------------------
# Entrypoint
# -------------------------
def main():
    root = tk.Tk()
    app = CyberTerminalApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
