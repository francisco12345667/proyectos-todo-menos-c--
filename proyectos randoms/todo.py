#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tienda Integral - Un solo archivo .py
Autor: Generado por ChatGPT (adaptar y auditar antes de uso en producción)
Fecha: 2025
Requisitos opcionales: matplotlib, openpyxl
"""

import os
import sys
import sqlite3
import hashlib
import binascii
import secrets
from datetime import datetime, date, timedelta
import csv
import json
import threading
import tempfile

# GUI
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

# Optional imports (gráficas y excel)
try:
    import matplotlib
    matplotlib.use("Agg")  # para salvar PDFs incluso si no hay display; para GUI usaremos backend-tkagg
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    import matplotlib.pyplot as plt
    MATPLOTLIB_AVAILABLE = True
except Exception:
    MATPLOTLIB_AVAILABLE = False

try:
    import openpyxl
    from openpyxl import Workbook
    OPENPYXL_AVAILABLE = True
except Exception:
    OPENPYXL_AVAILABLE = False

# ---------------------------
# Utilidades de seguridad
# ---------------------------

def hash_password(password: str, salt: bytes = None) -> (str, str):
    """Devuelve (salt_hex, hash_hex) usando PBKDF2-HMAC-SHA256"""
    if salt is None:
        salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 200_000)
    return binascii.hexlify(salt).decode(), binascii.hexlify(dk).decode()

def verify_password(stored_salt_hex: str, stored_hash_hex: str, provided_password: str) -> bool:
    salt = binascii.unhexlify(stored_salt_hex)
    dk = hashlib.pbkdf2_hmac('sha256', provided_password.encode('utf-8'), salt, 200_000)
    return binascii.hexlify(dk).decode() == stored_hash_hex

# ---------------------------
# Clase BaseDatos (SQLite)
# ---------------------------

class Database:
    def __init__(self, filename="tienda_integral.db"):
        self.filename = filename
        self.conn = sqlite3.connect(self.filename, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        c = self.conn.cursor()
        # Usuarios/Admins
        c.execute('''
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                salt TEXT NOT NULL,
                passhash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin','vendedor')),
                created_at TEXT NOT NULL
            );
        ''')
        # Productos
        c.execute('''
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT UNIQUE,
                nombre TEXT NOT NULL,
                descripcion TEXT,
                precio REAL NOT NULL,
                costo REAL DEFAULT 0,
                stock INTEGER DEFAULT 0,
                stock_minimo INTEGER DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT
            );
        ''')
        # Clientes
        c.execute('''
            CREATE TABLE IF NOT EXISTS clientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                telefono TEXT,
                email TEXT,
                direccion TEXT,
                created_at TEXT NOT NULL
            );
        ''')
        # Ventas
        c.execute('''
            CREATE TABLE IF NOT EXISTS ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                factura TEXT UNIQUE,
                cliente_id INTEGER,
                vendedor_id INTEGER,
                total REAL,
                impuestos REAL,
                descuento REAL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(cliente_id) REFERENCES clientes(id),
                FOREIGN KEY(vendedor_id) REFERENCES usuarios(id)
            );
        ''')
        # Detalle ventas
        c.execute('''
            CREATE TABLE IF NOT EXISTS venta_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venta_id INTEGER,
                producto_id INTEGER,
                cantidad INTEGER,
                precio_unitario REAL,
                subtotal REAL,
                FOREIGN KEY(venta_id) REFERENCES ventas(id),
                FOREIGN KEY(producto_id) REFERENCES productos(id)
            );
        ''')
        # Historial precios (para IA / inflación)
        c.execute('''
            CREATE TABLE IF NOT EXISTS precios_hist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                producto_id INTEGER,
                precio REAL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(producto_id) REFERENCES productos(id)
            );
        ''')
        # Inflación histórica y configuración (simple)
        c.execute('''
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT
            );
        ''')
        # Inicializar config si no existe
        self.conn.commit()
        # crear usuario admin por defecto si no existe
        self._ensure_default_admin()

    def _ensure_default_admin(self):
        c = self.conn.cursor()
        c.execute("SELECT COUNT(*) as cnt FROM usuarios;")
        cnt = c.fetchone()["cnt"]
        if cnt == 0:
            uname = "admin"
            pwd = "admin123"  # se recomienda cambiar en la primera ejecución
            salt, hsh = hash_password(pwd)
            now = datetime.now().isoformat()
            c.execute("INSERT INTO usuarios (username, salt, passhash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                      (uname, salt, hsh, "admin", now))
            self.conn.commit()
            print(f"[INFO] Usuario por defecto creado: usuario='admin' contraseña='admin123' (cámbiala)")

    # CRUD: Usuarios
    def add_user(self, username, password, role="vendedor"):
        c = self.conn.cursor()
        salt, hsh = hash_password(password)
        now = datetime.now().isoformat()
        try:
            c.execute("INSERT INTO usuarios (username, salt, passhash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                      (username, salt, hsh, role, now))
            self.conn.commit()
            return c.lastrowid
        except sqlite3.IntegrityError as e:
            raise e

    def get_user_by_username(self, username):
        c = self.conn.cursor()
        c.execute("SELECT * FROM usuarios WHERE username = ?", (username,))
        row = c.fetchone()
        return dict(row) if row else None

    def list_users(self):
        c = self.conn.cursor()
        c.execute("SELECT id, username, role, created_at FROM usuarios")
        return [dict(r) for r in c.fetchall()]

    # CRUD: Productos
    def add_product(self, codigo, nombre, descripcion, precio, costo, stock, stock_minimo=1):
        now = datetime.now().isoformat()
        c = self.conn.cursor()
        try:
            c.execute('''
                INSERT INTO productos (codigo, nombre, descripcion, precio, costo, stock, stock_minimo, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (codigo, nombre, descripcion, precio, costo, stock, stock_minimo, now, now))
            pid = c.lastrowid
            # guardar en historial de precios
            c.execute("INSERT INTO precios_hist (producto_id, precio, created_at) VALUES (?, ?, ?)", (pid, precio, now))
            self.conn.commit()
            return pid
        except sqlite3.IntegrityError as e:
            raise e

    def update_product(self, product_id, **kwargs):
        allowed = ['codigo','nombre','descripcion','precio','costo','stock','stock_minimo']
        sets = []
        vals = []
        for k,v in kwargs.items():
            if k in allowed:
                sets.append(f"{k}=?")
                vals.append(v)
        if not sets:
            return
        vals.append(datetime.now().isoformat())
        vals.append(product_id)
        q = f"UPDATE productos SET {', '.join(sets)}, updated_at = ? WHERE id = ?"
        c = self.conn.cursor()
        c.execute(q, vals)
        # si precio fue actualizado, registrar en historial
        if 'precio' in kwargs:
            c.execute("INSERT INTO precios_hist (producto_id, precio, created_at) VALUES (?, ?, ?)",
                      (product_id, kwargs['precio'], datetime.now().isoformat()))
        self.conn.commit()

    def delete_product(self, product_id):
        c = self.conn.cursor()
        c.execute("DELETE FROM productos WHERE id = ?", (product_id,))
        self.conn.commit()

    def get_product(self, product_id):
        c = self.conn.cursor()
        c.execute("SELECT * FROM productos WHERE id = ?", (product_id,))
        row = c.fetchone()
        return dict(row) if row else None

    def find_products(self, term):
        c = self.conn.cursor()
        like = f"%{term}%"
        c.execute("SELECT * FROM productos WHERE nombre LIKE ? OR codigo LIKE ? ORDER BY nombre", (like, like))
        return [dict(r) for r in c.fetchall()]

    def list_products(self):
        c = self.conn.cursor()
        c.execute("SELECT * FROM productos ORDER BY nombre")
        return [dict(r) for r in c.fetchall()]

    # CRUD: Clientes
    def add_client(self, nombre, telefono="", email="", direccion=""):
        now = datetime.now().isoformat()
        c = self.conn.cursor()
        c.execute("INSERT INTO clientes (nombre, telefono, email, direccion, created_at) VALUES (?, ?, ?, ?, ?)",
                  (nombre, telefono, email, direccion, now))
        self.conn.commit()
        return c.lastrowid

    def update_client(self, client_id, **kwargs):
        allowed = ['nombre','telefono','email','direccion']
        sets = []
        vals = []
        for k,v in kwargs.items():
            if k in allowed:
                sets.append(f"{k}=?")
                vals.append(v)
        if not sets:
            return
        vals.append(client_id)
        q = f"UPDATE clientes SET {', '.join(sets)} WHERE id = ?"
        c = self.conn.cursor()
        c.execute(q, vals)
        self.conn.commit()

    def delete_client(self, client_id):
        c = self.conn.cursor()
        c.execute("DELETE FROM clientes WHERE id = ?", (client_id,))
        self.conn.commit()

    def list_clients(self):
        c = self.conn.cursor()
        c.execute("SELECT * FROM clientes ORDER BY nombre")
        return [dict(r) for r in c.fetchall()]

    # Ventas
    def _next_factura(self):
        c = self.conn.cursor()
        c.execute("SELECT factura FROM ventas ORDER BY id DESC LIMIT 1")
        row = c.fetchone()
        if not row:
            return f"F-{datetime.now().year}-0001"
        last = row["factura"]
        # form: F-YYYY-XXXX
        try:
            parts = last.split("-")
            num = int(parts[-1]) + 1
            return f"F-{datetime.now().year}-{num:04d}"
        except Exception:
            return f"F-{datetime.now().year}-0001"

    def register_sale(self, items, cliente_id, vendedor_id, impuestos_pct=0.0, descuento=0.0):
        """
        items: list of dicts: {'producto_id':int, 'cantidad':int, 'precio_unitario':float}
        retorna id de venta
        """
        now = datetime.now().isoformat()
        factura = self._next_factura()
        subtotal = sum(i['cantidad'] * i['precio_unitario'] for i in items)
        impuestos = subtotal * impuestos_pct / 100.0
        total = subtotal + impuestos - descuento
        c = self.conn.cursor()
        c.execute('''
            INSERT INTO ventas (factura, cliente_id, vendedor_id, total, impuestos, descuento, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (factura, cliente_id, vendedor_id, total, impuestos, descuento, now))
        venta_id = c.lastrowid
        for it in items:
            sub = it['cantidad'] * it['precio_unitario']
            c.execute('''
                INSERT INTO venta_items (venta_id, producto_id, cantidad, precio_unitario, subtotal)
                VALUES (?, ?, ?, ?, ?)
            ''', (venta_id, it['producto_id'], it['cantidad'], it['precio_unitario'], sub))
            # actualizar stock
            c.execute("UPDATE productos SET stock = stock - ? WHERE id = ?", (it['cantidad'], it['producto_id']))
        self.conn.commit()
        return venta_id

    def get_sales(self, since=None, until=None):
        c = self.conn.cursor()
        q = "SELECT v.*, u.username as vendedor_nombre, c.nombre as cliente_nombre FROM ventas v LEFT JOIN usuarios u ON v.vendedor_id = u.id LEFT JOIN clientes c ON v.cliente_id = c.id"
        params = []
        if since and until:
            q += " WHERE created_at BETWEEN ? AND ?"
            params = [since.isoformat(), until.isoformat()]
        q += " ORDER BY created_at DESC"
        c.execute(q, params)
        return [dict(r) for r in c.fetchall()]

    def get_sale_items(self, venta_id):
        c = self.conn.cursor()
        c.execute("SELECT vi.*, p.nombre as producto_nombre, p.codigo as producto_codigo FROM venta_items vi LEFT JOIN productos p ON vi.producto_id = p.id WHERE vi.venta_id = ?", (venta_id,))
        return [dict(r) for r in c.fetchall()]

    # Precios historicos
    def price_history(self, producto_id):
        c = self.conn.cursor()
        c.execute("SELECT precio, created_at FROM precios_hist WHERE producto_id = ? ORDER BY created_at", (producto_id,))
        return [dict(r) for r in c.fetchall()]

    # Config
    def set_config(self, key, value):
        c = self.conn.cursor()
        c.execute("REPLACE INTO config (key, value) VALUES (?, ?)", (key, json.dumps(value)))
        self.conn.commit()

    def get_config(self, key, default=None):
        c = self.conn.cursor()
        c.execute("SELECT value FROM config WHERE key = ?", (key,))
        row = c.fetchone()
        if not row:
            return default
        return json.loads(row["value"])

# ---------------------------
# IA Analítica simple
# ---------------------------

class IAAnalytics:
    """
    IA simple que usa heurísticas y series temporales básicas para:
      - estimar inflación futura (porcentaje) basado en historial de precios
      - sugerir reabastecer productos
      - sugerir precios según demanda
    """

    def __init__(self, db: Database):
        self.db = db

    def estimate_inflation(self):
        """
        estrategia simple:
         - tomar cambios porcentuales medios en precios_hist para todos los productos en los últimos N días
         - devolver un % anual estimado (aprox)
        """
        rows = []
        c = self.db.conn.cursor()
        c.execute("SELECT producto_id, AVG(precio) as avg_precio FROM precios_hist GROUP BY producto_id")
        base = c.fetchall()
        # Para simplificar, calculamos promedio de cambios mensuales con puntos de cada producto
        deltas = []
        cutoff = datetime.now() - timedelta(days=90)
        c.execute("SELECT producto_id, precio, created_at FROM precios_hist WHERE created_at >= ? ORDER BY producto_id, created_at", (cutoff.isoformat(),))
        allp = c.fetchall()
        # agrupar por producto
        from collections import defaultdict
        grp = defaultdict(list)
        for r in allp:
            grp[r['producto_id']].append((datetime.fromisoformat(r['created_at']), r['precio']))
        for pid, arr in grp.items():
            if len(arr) >= 2:
                arr_sorted = sorted(arr, key=lambda x: x[0])
                first = arr_sorted[0][1]
                last = arr_sorted[-1][1]
                if first > 0:
                    pct = (last - first) / first
                    # año aproximado (si span < 365 días, lo anualizamos)
                    days = (arr_sorted[-1][0] - arr_sorted[0][0]).days or 1
                    annual = pct * (365.0 / days)
                    deltas.append(annual)
        if not deltas:
            # fallback: usar inflación manual en config o 0.05 por defecto
            cfg = self.db.get_config("inflacion_manual", 5.0)
            return float(cfg)
        # tomar mediana
        deltas_sorted = sorted(deltas)
        mid = deltas_sorted[len(deltas_sorted)//2]
        # regresar en porcentaje
        return round(mid*100, 2)

    def suggest_restock(self, top_n=10):
        """Sugiere productos a reabastecer: stock < stock_minimo o baja rotación con proyeccion."""
        prods = self.db.list_products()
        # ventas recientes: contar unidades vendidas en últimos 30 días por producto
        cutoff = datetime.now() - timedelta(days=30)
        c = self.db.conn.cursor()
        c.execute("SELECT producto_id, SUM(cantidad) as vendidos FROM venta_items vi JOIN ventas v ON vi.venta_id = v.id WHERE v.created_at >= ? GROUP BY producto_id", (cutoff.isoformat(),))
        sold = {r['producto_id']: r['vendidos'] for r in c.fetchall()}
        suggestions = []
        for p in prods:
            pid = p['id']
            vendidos = sold.get(pid, 0)
            score = 0
            if p['stock'] <= p['stock_minimo']:
                score += 100
            # si vendido alto y stock bajo -> prioridad
            if vendidos > 0:
                # prioridad proporcional
                score += min(50, vendidos * 2)
            suggestions.append((score, p, vendidos))
        suggestions.sort(reverse=True, key=lambda x: x[0])
        return [{"producto": s[1], "vendidos_ult30d": s[2], "score": s[0]} for s in suggestions[:top_n]]

    def suggest_prices(self):
        """Sugiere ajustes de precios simples: aumentar precio si alta demanda, reducir si baja rotación."""
        prods = self.db.list_products()
        cutoff = datetime.now() - timedelta(days=30)
        c = self.db.conn.cursor()
        c.execute("SELECT producto_id, SUM(cantidad) as vendidos FROM venta_items vi JOIN ventas v ON vi.venta_id = v.id WHERE v.created_at >= ? GROUP BY producto_id", (cutoff.isoformat(),))
        sold = {r['producto_id']: r['vendidos'] for r in c.fetchall()}
        suggestions = []
        for p in prods:
            pid = p['id']
            vendidos = sold.get(pid, 0)
            precio = p['precio']
            if vendidos >= 10:
                # sugerir +5% a +15% según demanda
                factor = 1 + min(0.15, 0.05 + vendidos/100.0)
            elif vendidos == 0:
                # reducir un poco para incentivar
                factor = 0.95
            else:
                factor = 1.0
            suggested = round(precio * factor, 2)
            suggestions.append({"producto": p, "vendidos_ult30d": vendidos, "precio_actual": precio, "precio_sugerido": suggested})
        # ordenar por mayor ganancia potencial
        suggestions.sort(key=lambda x: (x['precio_sugerido'] - x['precio_actual']), reverse=True)
        return suggestions

# ---------------------------
# Reportes y exportes
# ---------------------------

class Reports:
    def __init__(self, db: Database):
        self.db = db

    def sales_summary(self, since=None, until=None):
        sales = self.db.get_sales(since, until)
        total = sum(s['total'] for s in sales)
        count = len(sales)
        return {"total": total, "count": count, "sales": sales}

    def top_products(self, top_n=10, since=None):
        c = self.db.conn.cursor()
        q = "SELECT vi.producto_id, p.nombre, p.codigo, SUM(vi.cantidad) as vendidos FROM venta_items vi JOIN ventas v ON vi.venta_id = v.id JOIN productos p ON vi.producto_id = p.id"
        params = []
        if since:
            q += " WHERE v.created_at >= ?"
            params.append(since.isoformat())
        q += " GROUP BY vi.producto_id ORDER BY vendidos DESC LIMIT ?"
        params.append(top_n)
        c.execute(q, params)
        return [dict(r) for r in c.fetchall()]

    def export_sales_csv(self, path, since=None, until=None):
        data = self.db.get_sales(since, until)
        fieldnames = ["id","factura","cliente_nombre","vendedor_nombre","total","impuestos","descuento","created_at"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            for r in data:
                w.writerow({k: r.get(k,"") for k in fieldnames})
        return path

    def export_sales_xlsx(self, path, since=None, until=None):
        if not OPENPYXL_AVAILABLE:
            raise RuntimeError("openpyxl no disponible")
        data = self.db.get_sales(since, until)
        wb = Workbook()
        ws = wb.active
        ws.append(["id","factura","cliente_nombre","vendedor_nombre","total","impuestos","descuento","created_at"])
        for r in data:
            ws.append([r.get("id"), r.get("factura"), r.get("cliente_nombre"), r.get("vendedor_nombre"), r.get("total"), r.get("impuestos"), r.get("descuento"), r.get("created_at")])
        wb.save(path)
        return path

    def plot_sales(self, since=None, until=None, kind='daily', savepath=None):
        """
        kind: 'daily', 'weekly', 'monthly'
        retorna path al archivo (PNG o PDF) si savepath dado, o figura matplotlib
        """
        if not MATPLOTLIB_AVAILABLE:
            raise RuntimeError("matplotlib no disponible")
        c = self.db.conn.cursor()
        q = "SELECT created_at, total FROM ventas"
        params = []
        if since and until:
            q += " WHERE created_at BETWEEN ? AND ?"
            params = [since.isoformat(), until.isoformat()]
        q += " ORDER BY created_at"
        c.execute(q, params)
        rows = c.fetchall()
        times = [datetime.fromisoformat(r['created_at']) for r in rows]
        totals = [r['total'] for r in rows]
        # agrupar por día/semana/mes
        from collections import defaultdict
        agg = defaultdict(float)
        for t, val in zip(times, totals):
            if kind == 'daily':
                key = t.date()
            elif kind == 'weekly':
                key = (t.year, t.isocalendar()[1])
            else:
                key = (t.year, t.month)
            agg[key] += val
        keys = sorted(agg.keys())
        vals = [agg[k] for k in keys]
        # convertir keys a labels
        labels = []
        for k in keys:
            if isinstance(k, date):
                labels.append(k.isoformat())
            else:
                labels.append("-".join(map(str, k)))
        fig = plt.Figure(figsize=(8,4))
        ax = fig.add_subplot(111)
        ax.plot(labels, vals, marker='o')
        ax.set_title(f"Ventas ({kind})")
        ax.set_xticklabels(labels, rotation=45, ha='right')
        ax.set_ylabel("Total")
        fig.tight_layout()
        if savepath:
            fig.savefig(savepath)
            return savepath
        return fig

# ---------------------------
# Interfaz gráfica (Tkinter)
# ---------------------------

class AppGUI:
    def __init__(self, root, db: Database):
        self.root = root
        self.db = db
        self.reports = Reports(db)
        self.ia = IAAnalytics(db)
        self.user = None  # usuario logueado (dict)
        self._build_ui()

    def _build_ui(self):
        self.root.title("Tienda Integral")
        self.root.geometry("1100x700")
        self.root.protocol("WM_DELETE_WINDOW", self.safe_exit)

        # estilo oscuro
        style = ttk.Style(self.root)
        try:
            # temas modernos suelen ser 'clam' o 'alt'
            style.theme_use('clam')
        except Exception:
            pass
        # custom dark colors
        style.configure('.', background='#2b2b2b', foreground='#f0f0f0', fieldbackground='#3c3f41')
        style.configure('TNotebook', background='#2b2b2b')
        style.configure('TNotebook.Tab', background='#3c3f41', foreground='#f0f0f0', padding=[10,5])
        style.map('TButton', background=[('active','#5a5a5a')])

        # Login frame
        self.login_frame = ttk.Frame(self.root, padding=20)
        self.login_frame.pack(expand=True)
        ttk.Label(self.login_frame, text="Login - Tienda Integral", font=("Segoe UI", 16)).grid(row=0, column=0, columnspan=2, pady=10)
        ttk.Label(self.login_frame, text="Usuario:").grid(row=1, column=0, sticky="e", pady=5)
        self.entry_user = ttk.Entry(self.login_frame)
        self.entry_user.grid(row=1, column=1, sticky="w", pady=5)
        ttk.Label(self.login_frame, text="Contraseña:").grid(row=2, column=0, sticky="e", pady=5)
        self.entry_pass = ttk.Entry(self.login_frame, show="*")
        self.entry_pass.grid(row=2, column=1, sticky="w", pady=5)
        ttk.Button(self.login_frame, text="Entrar", command=self.login).grid(row=3, column=0, columnspan=2, pady=10)
        ttk.Button(self.login_frame, text="Salir", command=self.safe_exit).grid(row=4, column=0, columnspan=2)

        # Main app components (ocultos hasta login)
        self.main_frame = ttk.Frame(self.root)
        # Top menu / header
        self.header_frame = ttk.Frame(self.main_frame)
        self.header_frame.pack(fill="x")
        self.lbl_welcome = ttk.Label(self.header_frame, text="Bienvenido", font=("Segoe UI", 12))
        self.lbl_welcome.pack(side="left", padx=10, pady=6)
        btn_logout = ttk.Button(self.header_frame, text="Cerrar sesión", command=self.logout)
        btn_logout.pack(side="right", padx=6)
        btn_exit = ttk.Button(self.header_frame, text="Salir", command=self.safe_exit)
        btn_exit.pack(side="right", padx=6)

        # Notebook
        self.notebook = ttk.Notebook(self.main_frame)
        self.notebook.pack(expand=True, fill="both", padx=8, pady=8)

        # Tab: Inventario
        self.tab_invent = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_invent, text="Inventario")
        self._build_tab_inventario()

        # Tab: Ventas
        self.tab_ventas = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_ventas, text="Ventas")
        self._build_tab_ventas()

        # Tab: Reportes
        self.tab_reports = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_reports, text="Reportes")
        self._build_tab_reports()

        # Tab: Configuración
        self.tab_conf = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_conf, text="Configuración")
        self._build_tab_config()

        # Panel lateral IA / recomendaciones
        self.side_panel = ttk.Frame(self.main_frame, width=300, padding=6)
        # lo colocaremos a la derecha con pack
        self.side_panel.pack(side="right", fill="y")
        ttk.Label(self.side_panel, text="Recomendaciones (IA)", font=("Segoe UI", 12)).pack(pady=6)
        self.ia_text = tk.Text(self.side_panel, wrap="word", width=40, height=20, bg="#232323", fg="#eaeaea")
        self.ia_text.pack(padx=4, pady=4)
        ttk.Button(self.side_panel, text="Actualizar IA", command=self.update_ia_panel).pack(pady=6)

    # ---------------------------
    # Login / Usuarios
    # ---------------------------
    def login(self):
        user = self.entry_user.get().strip()
        pwd = self.entry_pass.get().strip()
        if not user or not pwd:
            messagebox.showwarning("Login", "Ingrese usuario y contraseña")
            return
        u = self.db.get_user_by_username(user)
        if not u:
            messagebox.showerror("Login", "Usuario no existe")
            return
        if verify_password(u['salt'], u['passhash'], pwd):
            self.user = u
            self.entry_user.delete(0, 'end')
            self.entry_pass.delete(0, 'end')
            self.login_frame.pack_forget()
            self.main_frame.pack(expand=True, fill="both")
            self.lbl_welcome.config(text=f"Usuario: {u['username']} ({u['role']})")
            # refresh data
            self.refresh_products_list()
            self.refresh_clients_list()
            self.update_ia_panel()
        else:
            messagebox.showerror("Login", "Contraseña incorrecta")

    def logout(self):
        self.user = None
        self.main_frame.pack_forget()
        self.login_frame.pack(expand=True)

    # ---------------------------
    # Tab Inventario
    # ---------------------------
    def _build_tab_inventario(self):
        frame = self.tab_invent
        # Left: lista productos
        left = ttk.Frame(frame, padding=6)
        left.pack(side="left", fill="both", expand=True)
        search_frame = ttk.Frame(left)
        search_frame.pack(fill="x", pady=4)
        ttk.Label(search_frame, text="Buscar:").pack(side="left")
        self.prod_search = ttk.Entry(search_frame)
        self.prod_search.pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(search_frame, text="Ir", command=self.on_search_products).pack(side="left", padx=4)
        # Treeview
        cols = ("id","codigo","nombre","precio","stock","stock_minimo")
        self.tree_products = ttk.Treeview(left, columns=cols, show='headings', height=20)
        for c in cols:
            self.tree_products.heading(c, text=c)
        self.tree_products.pack(fill="both", expand=True)
        self.tree_products.bind("<Double-1>", lambda e: self.on_product_double())

        # Right: formulario
        right = ttk.Frame(frame, padding=10, width=350)
        right.pack(side="right", fill="y")
        ttk.Label(right, text="Formulario Producto", font=("Segoe UI", 12)).pack(pady=6)
        self.p_codigo = ttk.Entry(right)
        self._l(right, "Código:", self.p_codigo)
        self.p_nombre = ttk.Entry(right)
        self._l(right, "Nombre:", self.p_nombre)
        self.p_desc = ttk.Entry(right)
        self._l(right, "Descripción:", self.p_desc)
        self.p_precio = ttk.Entry(right)
        self._l(right, "Precio:", self.p_precio)
        self.p_costo = ttk.Entry(right)
        self._l(right, "Costo:", self.p_costo)
        self.p_stock = ttk.Entry(right)
        self._l(right, "Stock:", self.p_stock)
        self.p_stockmin = ttk.Entry(right)
        self._l(right, "Stock mínimo:", self.p_stockmin)
        ttk.Button(right, text="Agregar/Actualizar", command=self.add_or_update_product).pack(pady=6, fill="x")
        ttk.Button(right, text="Eliminar producto", command=self.delete_selected_product).pack(pady=3, fill="x")
        ttk.Button(right, text="Actualizar precios masivo (x%)", command=self.bulk_price_update).pack(pady=3, fill="x")
        ttk.Button(right, text="Ver stock bajo", command=self.show_low_stock).pack(pady=3, fill="x")

    def _l(self, parent, label, widget):
        f = ttk.Frame(parent)
        f.pack(fill="x", pady=3)
        ttk.Label(f, text=label).pack(side="left")
        widget.pack(side="right", fill="x", expand=True)

    def refresh_products_list(self):
        for i in self.tree_products.get_children():
            self.tree_products.delete(i)
        prods = self.db.list_products()
        for p in prods:
            self.tree_products.insert("", "end", values=(p['id'], p.get('codigo') or "", p['nombre'], p['precio'], p['stock'], p['stock_minimo']))

    def on_search_products(self):
        term = self.prod_search.get().strip()
        for i in self.tree_products.get_children():
            self.tree_products.delete(i)
        if not term:
            prods = self.db.list_products()
        else:
            prods = self.db.find_products(term)
        for p in prods:
            self.tree_products.insert("", "end", values=(p['id'], p.get('codigo') or "", p['nombre'], p['precio'], p['stock'], p['stock_minimo']))

    def on_product_double(self):
        sel = self.tree_products.selection()
        if not sel:
            return
        vals = self.tree_products.item(sel[0])['values']
        pid = vals[0]
        p = self.db.get_product(pid)
        if not p:
            return
        # llenar formulario
        self.p_codigo.delete(0,'end'); self.p_codigo.insert(0, p.get('codigo') or "")
        self.p_nombre.delete(0,'end'); self.p_nombre.insert(0, p.get('nombre') or "")
        self.p_desc.delete(0,'end'); self.p_desc.insert(0, p.get('descripcion') or "")
        self.p_precio.delete(0,'end'); self.p_precio.insert(0, str(p.get('precio') or "0"))
        self.p_costo.delete(0,'end'); self.p_costo.insert(0, str(p.get('costo') or "0"))
        self.p_stock.delete(0,'end'); self.p_stock.insert(0, str(p.get('stock') or 0))
        self.p_stockmin.delete(0,'end'); self.p_stockmin.insert(0, str(p.get('stock_minimo') or 1))
        # guardar id temporal en widget
        self.p_nombre._editing_id = pid

    def add_or_update_product(self):
        codigo = self.p_codigo.get().strip() or None
        nombre = self.p_nombre.get().strip()
        descripcion = self.p_desc.get().strip()
        try:
            precio = float(self.p_precio.get().strip() or 0)
        except:
            messagebox.showerror("Error", "Precio inválido")
            return
        try:
            costo = float(self.p_costo.get().strip() or 0)
        except:
            messagebox.showerror("Error", "Costo inválido")
            return
        try:
            stock = int(self.p_stock.get().strip() or 0)
            stockmin = int(self.p_stockmin.get().strip() or 1)
        except:
            messagebox.showerror("Error", "Stock inválido")
            return
        editing_id = getattr(self.p_nombre, "_editing_id", None)
        try:
            if editing_id:
                self.db.update_product(editing_id, codigo=codigo, nombre=nombre, descripcion=descripcion,
                                       precio=precio, costo=costo, stock=stock, stock_minimo=stockmin)
                messagebox.showinfo("Producto", "Producto actualizado")
            else:
                self.db.add_product(codigo, nombre, descripcion, precio, costo, stock, stockmin)
                messagebox.showinfo("Producto", "Producto agregado")
            self.p_nombre._editing_id = None
            self.clear_product_form()
            self.refresh_products_list()
        except sqlite3.IntegrityError as e:
            messagebox.showerror("Error", f"Error al guardar producto: {e}")

    def clear_product_form(self):
        for w in [self.p_codigo, self.p_nombre, self.p_desc, self.p_precio, self.p_costo, self.p_stock, self.p_stockmin]:
            w.delete(0,'end')

    def delete_selected_product(self):
        sel = self.tree_products.selection()
        if not sel:
            messagebox.showwarning("Eliminar", "Seleccione un producto")
            return
        vals = self.tree_products.item(sel[0])['values']
        pid = vals[0]
        if messagebox.askyesno("Eliminar", "¿Eliminar producto?"):
            self.db.delete_product(pid)
            self.refresh_products_list()

    def bulk_price_update(self):
        val = simpledialog.askfloat("Actualización masiva", "Ingrese porcentaje de ajuste (ej: 5 para +5%, -3 para -3%)", parent=self.root)
        if val is None:
            return
        prods = self.db.list_products()
        for p in prods:
            newp = round(p['precio'] * (1 + val/100.0), 2)
            self.db.update_product(p['id'], precio=newp)
        messagebox.showinfo("Actualización", "Precios actualizados")
        self.refresh_products_list()

    def show_low_stock(self):
        prods = self.db.list_products()
        low = [p for p in prods if p['stock'] <= p['stock_minimo']]
        if not low:
            messagebox.showinfo("Stock bajo", "No hay productos por debajo del stock mínimo")
            return
        txt = "\n".join([f"{p['nombre']} (stock {p['stock']} - mínimo {p['stock_minimo']})" for p in low])
        messagebox.showwarning("Stock bajo", txt)

    # ---------------------------
    # Tab Ventas
    # ---------------------------
    def _build_tab_ventas(self):
        frame = self.tab_ventas
        top = ttk.Frame(frame, padding=6)
        top.pack(fill="x")
        ttk.Label(top, text="Registrar Venta", font=("Segoe UI", 12)).pack(side="left")

        mid = ttk.Frame(frame)
        mid.pack(fill="both", expand=True)
        # Left: items venta
        left = ttk.Frame(mid)
        left.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        # productos disponibles + busqueda
        sframe = ttk.Frame(left)
        sframe.pack(fill="x")
        ttk.Label(sframe, text="Buscar producto:").pack(side="left")
        self.v_search = ttk.Entry(sframe)
        self.v_search.pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(sframe, text="Agregar", command=self.v_add_product_to_cart).pack(side="left", padx=4)
        # carrito (tree)
        cols = ("producto_id","nombre","cantidad","precio_unitario","subtotal")
        self.tree_cart = ttk.Treeview(left, columns=cols, show='headings', height=12)
        for c in cols:
            self.tree_cart.heading(c, text=c)
        self.tree_cart.pack(fill="both", expand=True)
        ttk.Button(left, text="Eliminar seleccionado", command=self.v_remove_selected_item).pack(pady=4)
        # Right: cliente, totales
        right = ttk.Frame(mid, width=320, padding=6)
        right.pack(side="right", fill="y")
        ttk.Label(right, text="Cliente:").pack(anchor="w")
        self.v_cliente = ttk.Combobox(right, values=[c['nombre'] for c in self.db.list_clients()])
        self.v_cliente.pack(fill="x")
        ttk.Button(right, text="Agregar cliente", command=self.v_add_client).pack(pady=4)
        ttk.Label(right, text="Impuestos (%)").pack(anchor="w")
        self.v_impuestos = ttk.Entry(right)
        self.v_impuestos.insert(0, str(self.db.get_config("impuestos", 0.0)))
        self.v_impuestos.pack(fill="x")
        ttk.Label(right, text="Descuento (monto fijo)").pack(anchor="w")
        self.v_descuento = ttk.Entry(right)
        self.v_descuento.insert(0, "0")
        self.v_descuento.pack(fill="x")
        ttk.Button(right, text="Registrar Venta", command=self.v_register_sale).pack(pady=8, fill="x")
        ttk.Button(right, text="Contador en tiempo real: Ver ventas hoy", command=self.v_show_sales_today).pack(pady=4, fill="x")

    def refresh_clients_list(self):
        clients = self.db.list_clients()
        self.clients_cache = {c['nombre']: c['id'] for c in clients}
        # actualizar comboboxes
        try:
            self.v_cliente['values'] = list(self.clients_cache.keys())
        except Exception:
            pass

    def v_add_client(self):
        nombre = simpledialog.askstring("Cliente", "Nombre del cliente:", parent=self.root)
        if not nombre:
            return
        tel = simpledialog.askstring("Cliente", "Teléfono (opcional):", parent=self.root)
        email = simpledialog.askstring("Cliente", "Email (opcional):", parent=self.root)
        cid = self.db.add_client(nombre, tel or "", email or "", "")
        messagebox.showinfo("Cliente", f"Cliente creado id={cid}")
        self.refresh_clients_list()

    def v_add_product_to_cart(self):
        term = self.v_search.get().strip()
        if not term:
            messagebox.showwarning("Agregar", "Ingrese nombre o código del producto")
            return
        prods = self.db.find_products(term)
        if not prods:
            messagebox.showinfo("Buscar", "No se encontró producto")
            return
        # si hay varios, tomar el primero (mejorable)
        p = prods[0]
        # pedir cantidad
        q = simpledialog.askinteger("Cantidad", f"Ingrese cantidad para {p['nombre']} (stock {p['stock']}):", initialvalue=1, parent=self.root, minvalue=1)
        if not q:
            return
        if q > p['stock']:
            if not messagebox.askyesno("Stock", "Cantidad mayor al stock. ¿Continuar?"):
                return
        price = p['precio']
        subtotal = round(price * q, 2)
        self.tree_cart.insert("", "end", values=(p['id'], p['nombre'], q, price, subtotal))
        self.v_search.delete(0,'end')

    def v_remove_selected_item(self):
        sel = self.tree_cart.selection()
        for s in sel:
            self.tree_cart.delete(s)

    def v_register_sale(self):
        if not self.user:
            messagebox.showerror("Venta", "Usuario no autenticado")
            return
        items = []
        for iid in self.tree_cart.get_children():
            vals = self.tree_cart.item(iid)['values']
            items.append({'producto_id': int(vals[0]), 'cantidad': int(vals[2]), 'precio_unitario': float(vals[3])})
        if not items:
            messagebox.showwarning("Venta", "Carrito vacío")
            return
        cliente_name = self.v_cliente.get().strip()
        cliente_id = None
        if cliente_name:
            cliente_id = self.clients_cache.get(cliente_name)
            if not cliente_id:
                # opción: preguntar si crear
                if messagebox.askyesno("Cliente", "Cliente no existe. ¿Crear con este nombre?"):
                    cliente_id = self.db.add_client(cliente_name)
                    self.refresh_clients_list()
        impuestos = 0.0
        try:
            impuestos = float(self.v_impuestos.get().strip() or 0.0)
        except:
            impuestos = 0.0
        try:
            descuento = float(self.v_descuento.get().strip() or 0.0)
        except:
            descuento = 0.0
        venta_id = self.db.register_sale(items, cliente_id, self.user['id'], impuestos_pct=impuestos, descuento=descuento)
        messagebox.showinfo("Venta", f"Venta registrada id={venta_id}")
        # limpiar carrito
        for iid in self.tree_cart.get_children():
            self.tree_cart.delete(iid)
        # actualizar inventario view
        self.refresh_products_list()
        # refrescar IA panel
        self.update_ia_panel()

    def v_show_sales_today(self):
        since = datetime.combine(date.today(), datetime.min.time())
        res = self.reports.sales_summary(since=since, until=datetime.now())
        messagebox.showinfo("Ventas hoy", f"Ventas: {res['count']}  Total: {res['total']:.2f}")

    # ---------------------------
    # Tab Reportes
    # ---------------------------
    def _build_tab_reports(self):
        frame = self.tab_reports
        top = ttk.Frame(frame)
        top.pack(fill="x", pady=6)
        ttk.Button(top, text="Ventas diarias (gráfica)", command=lambda: self.show_plot(kind='daily')).pack(side="left", padx=6)
        ttk.Button(top, text="Ventas semanales", command=lambda: self.show_plot(kind='weekly')).pack(side="left", padx=6)
        ttk.Button(top, text="Exportar ventas CSV", command=self.export_sales_csv).pack(side="left", padx=6)
        ttk.Button(top, text="Exportar ventas XLSX (si openpyxl)", command=self.export_sales_xlsx).pack(side="left", padx=6)
        ttk.Button(top, text="Top productos (30 días)", command=self.show_top_products).pack(side="left", padx=6)
        # area para gráfico
        self.plot_area = ttk.Frame(frame)
        self.plot_area.pack(fill="both", expand=True, padx=6, pady=6)

    def show_plot(self, kind='daily'):
        for w in self.plot_area.winfo_children():
            w.destroy()
        try:
            fig = self.reports.plot_sales(kind=kind)
        except Exception as e:
            messagebox.showerror("Gráfica", str(e))
            return
        if MATPLOTLIB_AVAILABLE:
            canvas = FigureCanvasTkAgg(fig, master=self.plot_area)
            canvas.draw()
            canvas.get_tk_widget().pack(fill="both", expand=True)
            # botón to save pdf
            def save_pdf():
                path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF","*.pdf")])
                if not path:
                    return
                fig.savefig(path)
                messagebox.showinfo("Export", f"Guardado en {path}")
            ttk.Button(self.plot_area, text="Guardar PDF", command=save_pdf).pack(pady=4)
        else:
            ttk.Label(self.plot_area, text="matplotlib no disponible").pack()

    def show_top_products(self):
        top = self.reports.top_products(top_n=10, since=datetime.now()-timedelta(days=30))
        txt = "\n".join([f"{r['nombre']} (vendidos: {r['vendidos']})" for r in top])
        messagebox.showinfo("Top productos 30d", txt or "Sin datos")

    def export_sales_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV","*.csv")])
        if not path:
            return
        try:
            self.reports.export_sales_csv(path)
            messagebox.showinfo("Export", f"CSV guardado: {path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def export_sales_xlsx(self):
        if not OPENPYXL_AVAILABLE:
            messagebox.showwarning("Export XLSX", "openpyxl no está instalado. Se exportará CSV en su lugar.")
            return self.export_sales_csv()
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel","*.xlsx")])
        if not path:
            return
        try:
            self.reports.export_sales_xlsx(path)
            messagebox.showinfo("Export", f"XLSX guardado: {path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # ---------------------------
    # Tab Configuración
    # ---------------------------
    def _build_tab_config(self):
        frame = self.tab_conf
        f = ttk.Frame(frame, padding=10)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="Configuración global", font=("Segoe UI", 12)).pack(pady=6)
        # inflacion manual
        fin = ttk.Frame(f)
        fin.pack(fill="x", pady=4)
        ttk.Label(fin, text="Inflación manual (% anual):").pack(side="left")
        self.cfg_inflacion = ttk.Entry(fin)
        self.cfg_inflacion.pack(side="left", padx=6)
        self.cfg_inflacion.insert(0, str(self.db.get_config("inflacion_manual", 5.0)))
        ttk.Button(fin, text="Guardar", command=self.save_config_inflacion).pack(side="left", padx=6)
        # impuestos
        fim = ttk.Frame(f)
        fim.pack(fill="x", pady=4)
        ttk.Label(fim, text="Impuestos por defecto (%) :").pack(side="left")
        self.cfg_impuestos = ttk.Entry(fim)
        self.cfg_impuestos.pack(side="left", padx=6)
        self.cfg_impuestos.insert(0, str(self.db.get_config("impuestos", 0.0)))
        ttk.Button(fim, text="Guardar", command=self.save_config_impuestos).pack(side="left", padx=6)
        # Usuarios
        ttk.Label(f, text="Usuarios", font=("Segoe UI", 11)).pack(pady=6)
        bframe = ttk.Frame(f)
        bframe.pack(fill="x")
        ttk.Button(bframe, text="Agregar usuario", command=self.conf_add_user).pack(side="left", padx=4)
        ttk.Button(bframe, text="Listar usuarios (console)", command=self.conf_list_users).pack(side="left", padx=4)

    def save_config_inflacion(self):
        try:
            v = float(self.cfg_inflacion.get().strip())
        except:
            messagebox.showerror("Config", "Valor de inflación inválido")
            return
        self.db.set_config("inflacion_manual", v)
        messagebox.showinfo("Config", "Inflación guardada")

    def save_config_impuestos(self):
        try:
            v = float(self.cfg_impuestos.get().strip())
        except:
            messagebox.showerror("Config", "Valor de impuestos inválido")
            return
        self.db.set_config("impuestos", v)
        messagebox.showinfo("Config", "Impuestos guardados")

    def conf_add_user(self):
        if not self.user or self.user['role'] != 'admin':
            messagebox.showerror("Usuarios", "Solo administradores pueden agregar usuarios")
            return
        uname = simpledialog.askstring("Usuario", "Nombre de usuario:", parent=self.root)
        if not uname:
            return
        pwd = simpledialog.askstring("Usuario", "Contraseña inicial:", parent=self.root)
        if not pwd:
            return
        role = simpledialog.askstring("Usuario", "Rol ('admin' o 'vendedor'):", parent=self.root, initialvalue="vendedor")
        if role not in ('admin','vendedor'):
            role = 'vendedor'
        try:
            self.db.add_user(uname, pwd, role=role)
            messagebox.showinfo("Usuarios", "Usuario agregado")
        except Exception as e:
            messagebox.showerror("Usuarios", str(e))

    def conf_list_users(self):
        users = self.db.list_users()
        txt = "\n".join([f"{u['id']} - {u['username']} ({u['role']})" for u in users])
        messagebox.showinfo("Usuarios", txt or "Sin usuarios")

    # ---------------------------
    # Panel IA
    # ---------------------------
    def update_ia_panel(self):
        self.ia_text.delete("1.0", "end")
        try:
            infl = self.ia.estimate_inflation()
            self.ia_text.insert("end", f"Estimación inflación anual: {infl:.2f}%\n\n")
        except Exception as e:
            self.ia_text.insert("end", f"Error estimando inflación: {e}\n\n")
        try:
            restock = self.ia.suggest_restock()
            self.ia_text.insert("end", "Sugerencias reabastecer:\n")
            for s in restock[:8]:
                p = s['producto']
                self.ia_text.insert("end", f" - {p['nombre']} (stock {p['stock']})  score={s['score']}\n")
            self.ia_text.insert("end", "\n")
        except Exception as e:
            self.ia_text.insert("end", f"Error sugerir reabastecer: {e}\n")
        try:
            prices = self.ia.suggest_prices()
            self.ia_text.insert("end", "Sugerencias precios (top 6):\n")
            for s in prices[:6]:
                p = s['producto']
                self.ia_text.insert("end", f" - {p['nombre']}: {s['precio_actual']} -> {s['precio_sugerido']} (vend:{s['vendidos_ult30d']})\n")
            self.ia_text.insert("end", "\n")
        except Exception as e:
            self.ia_text.insert("end", f"Error sugerir precios: {e}\n")

    # ---------------------------
    # Misc
    # ---------------------------
    def safe_exit(self):
        if messagebox.askyesno("Salir", "¿Desea salir de la aplicación?"):
            try:
                self.db.conn.close()
            except:
                pass
            self.root.quit()
            self.root.destroy()
            sys.exit(0)

# ---------------------------
# Main
# ---------------------------

def main():
    # crear carpeta local si no existe
    dbfile = "tienda_integral.db"
    db = Database(dbfile)
    root = tk.Tk()
    app = AppGUI(root, db)
    root.mainloop()

if __name__ == "__main__":
    main()
