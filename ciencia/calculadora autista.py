import tkinter as tk
from tkinter import ttk
import math

class CalculadoraCientificaAesthetic:
    def __init__(self, ventana):
        self.ventana = ventana
        ventana.title("Calculadora Científica Aesthetic")

        # Estilo
        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.style.configure("TButton", padding=5, relief="flat", font=("Segoe UI", 10))
        self.style.configure("TEntry", padding=5, font=("Segoe UI", 12))

        self.entrada = ttk.Entry(ventana, width=30, style="TEntry", justify="right")
        self.entrada.grid(row=0, column=0, columnspan=5, padx=10, pady=10)

        botones = [
            ("7", 1, 0), ("8", 1, 1), ("9", 1, 2), ("/", 1, 3), ("AC", 1, 4),
            ("4", 2, 0), ("5", 2, 1), ("6", 2, 2), ("*", 2, 3), ("√", 2, 4),
            ("1", 3, 0), ("2", 3, 1), ("3", 3, 2), ("-", 3, 3), ("x²", 3, 4),
            ("0", 4, 0), (".", 4, 1), ("=", 4, 2), ("+", 4, 3), ("sin", 4, 4),
            ("cos", 5, 0), ("tan", 5, 1), ("log", 5, 2), ("ln", 5, 3), ("eˣ", 5, 4),
            ("(", 6, 0), (")", 6, 1), ("xʸ", 6, 2), ("10ˣ", 6, 3), ("π", 6, 4)
        ]

        for (texto, fila, columna) in botones:
            boton = ttk.Button(ventana, text=texto, style="TButton",
                               command=lambda t=texto: self.click_boton(t))
            boton.grid(row=fila, column=columna, padx=5, pady=5, sticky="nsew")

        # Hacer las columnas y filas expandibles
        for i in range(7):
            ventana.grid_rowconfigure(i, weight=1)
        for i in range(5):
            ventana.grid_columnconfigure(i, weight=1)

    def click_boton(self, texto):
        funciones = {
            "AC": self.borrar,
            "=": self.calcular,
            "√": lambda: self.funcion_unaria(math.sqrt),
            "x²": lambda: self.funcion_unaria(lambda x: x**2),
            "xʸ": lambda: self.agregar_a_entrada("**"),
            "10ˣ": lambda: self.funcion_unaria(lambda x: 10**x),
            "eˣ": lambda: self.funcion_unaria(math.exp),
            "sin": lambda: self.funcion_unaria(lambda x: math.sin(math.radians(x))),
            "cos": lambda: self.funcion_unaria(lambda x: math.cos(math.radians(x))),
            "tan": lambda: self.funcion_unaria(lambda x: math.tan(math.radians(x))),
            "log": lambda: self.funcion_unaria(math.log10),
            "ln": lambda: self.funcion_unaria(math.log),
            "π": lambda: self.agregar_a_entrada(str(math.pi))
        }

        if texto in funciones:
            funciones[texto]()
        else:
            self.agregar_a_entrada(texto)

    def agregar_a_entrada(self, valor):
        self.entrada.insert(tk.END, str(valor))

    def borrar(self):
        self.entrada.delete(0, tk.END)

    def calcular(self):
        try:
            expresion = self.entrada.get()
            resultado = eval(expresion)
            self.entrada.delete(0, tk.END)
            self.entrada.insert(tk.END, str(resultado))
        except ZeroDivisionError:
            self.entrada.delete(0, tk.END)
            self.entrada.insert(tk.END, "Error: División por cero")
        except Exception:
            self.entrada.delete(0, tk.END)
            self.entrada.insert(tk.END, "Error")

    def funcion_unaria(self, funcion):
        try:
            valor = float(self.entrada.get())
            resultado = funcion(valor)
            self.entrada.delete(0, tk.END)
            self.entrada.insert(tk.END, str(resultado))
        except Exception:
            self.entrada.delete(0, tk.END)
            self.entrada.insert(tk.END, "Error")

if __name__ == "__main__":
    ventana = tk.Tk()
    app = CalculadoraCientificaAesthetic(ventana)
    ventana.mainloop()
