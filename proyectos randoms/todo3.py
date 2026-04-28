# -*- coding: utf-8 -*-
"""
Sistema Integral de Gestión de Tienda
Todo en un solo archivo, preparado para Android (Kivy/KivyMD)
Autor: Frank
"""

import os, sys, sqlite3, hashlib, datetime, random
from kivy.lang import Builder
from kivy.uix.screenmanager import ScreenManager, Screen
from kivymd.app import MDApp
from kivymd.uix.dialog import MDDialog
from kivymd.uix.button import MDFlatButton
from kivymd.uix.datatables import MDDataTable
from kivy.metrics import dp
from kivy.clock import Clock
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
import numpy as np

# =========================
# BASE DE DATOS
# =========================
class DBManager:
    def __init__(self, db_name='tienda.db'):
        self.conn = sqlite3.connect(db_name)
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        # Usuarios
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS Usuarios(
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            username TEXT UNIQUE,
                            password TEXT,
                            role TEXT)''')
        # Productos
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS Productos(
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            nombre TEXT,
                            codigo TEXT UNIQUE,
                            precio REAL,
                            stock INTEGER,
                            stock_min INTEGER)''')
        # Clientes
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS Clientes(
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            nombre TEXT,
                            email TEXT,
                            telefono TEXT)''')
        # Ventas
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS Ventas(
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            fecha TEXT,
                            producto_id INTEGER,
                            cliente_id INTEGER,
                            cantidad INTEGER,
                            total REAL)''')
        # Configuración
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS Configuracion(
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            clave TEXT,
                            valor TEXT)''')
        self.conn.commit()

    def add_user(self, username, password, role='Vendedor'):
        pw_hash = hashlib.sha256(password.encode()).hexdigest()
        try:
            self.cursor.execute("INSERT INTO Usuarios(username,password,role) VALUES (?,?,?)",
                                (username,pw_hash,role))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def verify_user(self, username, password):
        pw_hash = hashlib.sha256(password.encode()).hexdigest()
        self.cursor.execute("SELECT role FROM Usuarios WHERE username=? AND password=?",
                            (username,pw_hash))
        result = self.cursor.fetchone()
        return result[0] if result else None

    # Métodos CRUD Productos
    def add_producto(self, nombre, codigo, precio, stock, stock_min):
        try:
            self.cursor.execute("INSERT INTO Productos(nombre,codigo,precio,stock,stock_min) VALUES (?,?,?,?,?)",
                                (nombre,codigo,precio,stock,stock_min))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def update_producto(self, id, **kwargs):
        for key, value in kwargs.items():
            self.cursor.execute(f"UPDATE Productos SET {key}=? WHERE id=?", (value, id))
        self.conn.commit()

    def delete_producto(self, id):
        self.cursor.execute("DELETE FROM Productos WHERE id=?", (id,))
        self.conn.commit()

    def get_productos(self):
        self.cursor.execute("SELECT * FROM Productos")
        return self.cursor.fetchall()

    # Métodos CRUD Clientes
    def add_cliente(self, nombre, email, telefono):
        self.cursor.execute("INSERT INTO Clientes(nombre,email,telefono) VALUES (?,?,?)",
                            (nombre,email,telefono))
        self.conn.commit()

    def get_clientes(self):
        self.cursor.execute("SELECT * FROM Clientes")
        return self.cursor.fetchall()

    # Ventas
    def add_venta(self, producto_id, cliente_id, cantidad):
        self.cursor.execute("SELECT precio, stock FROM Productos WHERE id=?", (producto_id,))
        row = self.cursor.fetchone()
        if row:
            precio, stock = row
            if stock < cantidad:
                return False
            total = precio * cantidad
            fecha = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.cursor.execute("INSERT INTO Ventas(fecha,producto_id,cliente_id,cantidad,total) VALUES (?,?,?,?,?)",
                                (fecha,producto_id,cliente_id,cantidad,total))
            self.cursor.execute("UPDATE Productos SET stock=? WHERE id=?", (stock-cantidad, producto_id))
            self.conn.commit()
            return True
        return False

    def get_ventas(self):
        self.cursor.execute("SELECT * FROM Ventas")
        return self.cursor.fetchall()

# =========================
# INTELIGENCIA ARTIFICIAL
# =========================
class IA:
    def __init__(self, db):
        self.db = db

    def predict_ventas(self):
        ventas = self.db.get_ventas()
        if len(ventas) < 5:
            return {}
        df = pd.DataFrame(ventas, columns=['id','fecha','producto_id','cliente_id','cantidad','total'])
        df['fecha'] = pd.to_datetime(df['fecha'])
        df_grouped = df.groupby('producto_id').agg({'cantidad':'sum'}).reset_index()
        # Modelo simple lineal de predicción por promedio
        df_grouped['prediccion'] = df_grouped['cantidad'] * 1.1  # incremento estimado
        return df_grouped[['producto_id','prediccion']].to_dict('records')

# =========================
# INTERFAZ GRÁFICA
# =========================
KV = '''
ScreenManager:
    LoginScreen:
    MainScreen:

<LoginScreen>:
    name: 'login'
    MDBoxLayout:
        orientation: 'vertical'
        padding: 50
        spacing: 20
        MDLabel:
            text: "Sistema de Tienda"
            halign: 'center'
            font_style: 'H3'
        MDTextField:
            id: username
            hint_text: "Usuario"
        MDTextField:
            id: password
            hint_text: "Contraseña"
            password: True
        MDRaisedButton:
            text: "Iniciar Sesión"
            on_release: app.login(username.text, password.text)

<MainScreen>:
    name: 'main'
    MDBoxLayout:
        orientation: 'vertical'
        MDLabel:
            text: "Bienvenido al Sistema"
            halign: 'center'
        MDRaisedButton:
            text: "Ver Productos"
            on_release: app.show_productos()
'''

class LoginScreen(Screen):
    pass

class MainScreen(Screen):
    pass

class TiendaApp(MDApp):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.db = DBManager()
        self.ia = IA(self.db)
        # Crear usuario admin de prueba
        if not self.db.verify_user("admin","admin"):
            self.db.add_user("admin","admin","Administrador")

    def build(self):
        self.theme_cls.theme_style = "Dark"
        self.theme_cls.primary_palette = "BlueGray"
        self.sm = Builder.load_string(KV)
        return self.sm

    def login(self, username, password):
        role = self.db.verify_user(username,password)
        if role:
            self.sm.current = 'main'
            self.show_dialog(f"Bienvenido {username} ({role})")
        else:
            self.show_dialog("Usuario o contraseña incorrectos")

    def show_dialog(self,text):
        MDDialog(title="Información",text=text,
                 size_hint=(0.7,0.3),
                 buttons=[MDFlatButton(text="OK",on_release=lambda x:self.dialog_close())]).open()

    def dialog_close(self):
        self.root.children[0].dismiss()

    def show_productos(self):
        productos = self.db.get_productos()
        headers = ["ID","Nombre","Código","Precio","Stock","Stock Min"]
        rows = [(str(p[0]),p[1],p[2],str(p[3]),str(p[4]),str(p[5])) for p in productos]
        table = MDDataTable(pos_hint={'center_x':0.5,'center_y':0.5},
                            size_hint=(0.9,0.6),
                            column_data=[(h,dp(30)) for h in headers],
                            row_data=rows)
        self.sm.get_screen('main').add_widget(table)

if __name__=="__main__":
    TiendaApp().run()
