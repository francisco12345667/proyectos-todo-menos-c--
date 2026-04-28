
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk
from sympy import symbols, Eq, solve

class Componente:
    def __init__(self, canvas, tipo, x, y, nombre=""):
        self.canvas = canvas
        self.tipo = tipo
        self.nombre = nombre or tipo
        self.x = x
        self.y = y
        self.id = None
        self.label = None
        self.conectado = []
        self.valor = 0
        self.voltaje = 0
        self.crear()

    def crear(self):
        color = {"resistor": "orange", "fuente": "red", "gnd": "gray", "led": "yellow", "capacitor": "blue"}.get(self.tipo, "white")
        self.id = self.canvas.create_rectangle(self.x, self.y, self.x+60, self.y+30, fill=color, tags="movible")
        self.label = self.canvas.create_text(self.x+30, self.y+15, text=self.nombre, fill="black", font=("Arial", 10))

        if self.tipo == "resistor":
            self.valor = 100
        elif self.tipo == "fuente":
            self.voltaje = 5
        elif self.tipo == "capacitor":
            self.valor = 0.001  # en faradios

    def centro(self):
        coords = self.canvas.coords(self.id)
        return ((coords[0]+coords[2])/2, (coords[1]+coords[3])/2)

class SimuladorElectronico:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Simulador Electrónico Mejorado")
        self.canvas = tk.Canvas(self.root, bg="#1e1e1e", width=1000, height=700)
        self.canvas.pack(fill="both", expand=True)

        self.componentes = []
        self.lineas = []
        self.seleccionado = None
        self.modo = "mover"

        self.crear_menu()
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<B1-Motion>", self.arrastrar)

        self.root.mainloop()

    def crear_menu(self):
        barra = tk.Frame(self.root, bg="#333333")
        barra.pack(side="top", fill="x")
        botones = [
            ("Resistor", lambda: self.agregar("resistor")),
            ("Fuente", lambda: self.agregar("fuente")),
            ("Tierra", lambda: self.agregar("gnd")),
            ("LED", lambda: self.agregar("led")),
            ("Capacitor", lambda: self.agregar("capacitor")),
            ("Cable", self.conectar_modo),
            ("Simular", self.simular),
            ("Limpiar", self.limpiar)
        ]
        for texto, accion in botones:
            tk.Button(barra, text=texto, command=accion, bg="#555", fg="white").pack(side="left", padx=2)

    def agregar(self, tipo):
        nombre = f"{tipo[0].upper()}{len(self.componentes)}"
        comp = Componente(self.canvas, tipo, 100, 100, nombre)
        self.componentes.append(comp)

    def click(self, event):
        item = self.canvas.find_closest(event.x, event.y)
        for comp in self.componentes:
            if comp.id == item[0] or comp.label == item[0]:
                if self.modo == "cablear":
                    if not self.seleccionado:
                        self.seleccionado = comp
                    else:
                        self.conectar(self.seleccionado, comp)
                        self.seleccionado = None
                else:
                    self.seleccionado = comp
                return

    def arrastrar(self, event):
        if self.modo != "cablear" and self.seleccionado:
            dx = event.x - self.seleccionado.centro()[0]
            dy = event.y - self.seleccionado.centro()[1]
            self.canvas.move(self.seleccionado.id, dx, dy)
            self.canvas.move(self.seleccionado.label, dx, dy)
            self.actualizar_cables()

    def conectar(self, c1, c2):
        x1, y1 = c1.centro()
        x2, y2 = c2.centro()
        linea = self.canvas.create_line(x1, y1, x2, y2, fill="lime", width=2)
        self.lineas.append((linea, c1, c2))
        c1.conectado.append(c2)
        c2.conectado.append(c1)

    def actualizar_cables(self):
        for linea, c1, c2 in self.lineas:
            x1, y1 = c1.centro()
            x2, y2 = c2.centro()
            self.canvas.coords(linea, x1, y1, x2, y2)

    def conectar_modo(self):
        self.modo = "cablear"

    def simular(self):
        resistencias = [c for c in self.componentes if c.tipo == "resistor"]
        fuentes = [c for c in self.componentes if c.tipo == "fuente"]
        if not fuentes or not resistencias:
            messagebox.showinfo("Simulación", "Debe haber al menos una fuente y una resistencia conectadas.")
            return

        V = fuentes[0].voltaje
        R = sum(r.valor for r in resistencias)
        I = V / R if R else 0

        texto = f"Voltaje fuente: {V} V\nResistencia total: {R} Ohm\nCorriente estimada: {I:.3f} A"
        self.canvas.create_rectangle(750, 60, 990, 160, fill="#2e2e2e", outline="white")
        self.canvas.create_text(770, 80, text=texto, fill="white", anchor="nw", font=("Arial", 12))

    def limpiar(self):
        self.canvas.delete("all")
        self.componentes.clear()
        self.lineas.clear()
        self.seleccionado = None

SimuladorElectronico()
