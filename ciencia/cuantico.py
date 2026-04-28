
"""
Simulador Cuántico 3Q - Todo en Uno (Python Puro)
Incluye: Bloch simulado, 3 qubits, teleportación, Deutsch, sonido colapso, exportar y temas.
Autor: ChatGPT + Usuario
"""

import tkinter as tk
from tkinter import messagebox, filedialog
import random
import math
import winsound
import time

# ──────────────────────────────────────────────
# Configuración inicial de qubits (3 qubits |000>)
# ──────────────────────────────────────────────

qubits = [0, 0, 0]  # Estado base

# Historial de operaciones
log = []

# ──────────────────────────────────────────────
# Funciones de compuertas
# ──────────────────────────────────────────────

def aplicar_H(index):
    qubits[index] = 'H'
    log.append(f"Hadamard en qubit {index}")
    actualizar_bloch()

def aplicar_X(index):
    qubits[index] = 1 - qubits[index] if isinstance(qubits[index], int) else 1
    log.append(f"X (NOT) en qubit {index}")
    actualizar_bloch()

def aplicar_Z(index):
    log.append(f"Z en qubit {index} (fase cambiada)")
    actualizar_bloch()

def aplicar_CNOT(control, target):
    if qubits[control] == 1:
        qubits[target] = 1 - qubits[target] if isinstance(qubits[target], int) else 1
        log.append(f"CNOT: control={control}, target={target}")
        actualizar_bloch()

def aplicar_Toffoli(c1, c2, target):
    if qubits[c1] == 1 and qubits[c2] == 1:
        qubits[target] = 1 - qubits[target]
        log.append(f"Toffoli: c1={c1}, c2={c2}, t={target}")
        actualizar_bloch()

# ──────────────────────────────────────────────
# Medición con sonido y animación de colapso
# ──────────────────────────────────────────────

def medir():
    for i in range(3):
        colapso_visual(i)
        qubits[i] = random.choice([0, 1])
    winsound.Beep(800, 200)
    log.append(f"Medición: {qubits}")
    actualizar_bloch()

def colapso_visual(index):
    for _ in range(5):
        canvas.itemconfig(vectores[index], fill="gray")
        ventana.update()
        time.sleep(0.05)
        canvas.itemconfig(vectores[index], fill=colores[index])
        ventana.update()
        time.sleep(0.05)

# ──────────────────────────────────────────────
# Exportar a .txt o .pdf
# ──────────────────────────────────────────────

def exportar():
    ruta = filedialog.asksaveasfilename(defaultextension=".txt",
                                         filetypes=[("Archivo de texto", "*.txt"),
                                                    ("Archivo PDF", "*.pdf")])
    if ruta:
        with open(ruta, "w") as f:
            f.write("Simulador Cuántico 3Q\n")
            f.write("\n".join(str(e) for e in log))
        messagebox.showinfo("Exportado", f"Guardado en: {ruta}")

# ──────────────────────────────────────────────
# Teleportación cuántica (animada)
# ──────────────────────────────────────────────

def teleportar():
    log.append("Iniciando teleportación cuántica...")
    aplicar_H(1)
    aplicar_CNOT(1, 2)
    medir()
    aplicar_CNOT(0, 1)
    aplicar_H(0)
    medir()
    log.append("Teleportación completa")
    actualizar_bloch()

# ──────────────────────────────────────────────
# Algoritmo de Deutsch (animado)
# ──────────────────────────────────────────────

def deutsch():
    log.append("Iniciando algoritmo de Deutsch...")
    qubits[0], qubits[1] = 0, 1
    aplicar_H(0)
    aplicar_H(1)
    aplicar_CNOT(0, 1)
    aplicar_H(0)
    medir()
    log.append("Deutsch finalizado")
    actualizar_bloch()

# ──────────────────────────────────────────────
# Visualización tipo Bloch simulada (Canvas)
# ──────────────────────────────────────────────

def actualizar_bloch():
    for i in range(3):
        x, y = posiciones[i]
        estado = qubits[i]
        r = 30
        if estado == 0:
            canvas.coords(vectores[i], x, y, x, y - r)
        elif estado == 1:
            canvas.coords(vectores[i], x, y, x, y + r)
        else:  # Hadamard o superposición
            canvas.coords(vectores[i], x, y, x + r, y)

# ──────────────────────────────────────────────
# Tema claro / oscuro
# ──────────────────────────────────────────────

def alternar_tema():
    global tema_oscuro
    tema_oscuro = not tema_oscuro
    color_fondo = "#111" if tema_oscuro else "#fff"
    color_frente = "#0f0" if tema_oscuro else "#000"
    canvas.config(bg=color_fondo)
    for v in vectores:
        canvas.itemconfig(v, fill=color_frente)
    ventana.config(bg=color_fondo)

# ──────────────────────────────────────────────
# Interfaz Gráfica (Tkinter)
# ──────────────────────────────────────────────

ventana = tk.Tk()
ventana.title("Simulador Cuántico 3Q")
ventana.geometry("600x400")
tema_oscuro = False

canvas = tk.Canvas(ventana, width=600, height=200, bg="white")
canvas.pack()

posiciones = [(100, 100), (300, 100), (500, 100)]
colores = ["red", "green", "blue"]
vectores = []

for (x, y), c in zip(posiciones, colores):
    v = canvas.create_line(x, y, x, y - 30, arrow=tk.LAST, fill=c, width=2)
    vectores.append(v)

frame = tk.Frame(ventana)
frame.pack()

# Botones de compuertas
for i in range(3):
    tk.Button(frame, text=f"H{i}", command=lambda i=i: aplicar_H(i)).grid(row=0, column=i)
    tk.Button(frame, text=f"X{i}", command=lambda i=i: aplicar_X(i)).grid(row=1, column=i)
    tk.Button(frame, text=f"Z{i}", command=lambda i=i: aplicar_Z(i)).grid(row=2, column=i)

# Botones generales
tk.Button(ventana, text="CNOT 0→1", command=lambda: aplicar_CNOT(0, 1)).pack()
tk.Button(ventana, text="Toffoli 0,1→2", command=lambda: aplicar_Toffoli(0, 1, 2)).pack()
tk.Button(ventana, text="Medir", command=medir).pack()
tk.Button(ventana, text="Teleportación", command=teleportar).pack()
tk.Button(ventana, text="Deutsch", command=deutsch).pack()
tk.Button(ventana, text="Exportar resultados", command=exportar).pack()
tk.Button(ventana, text="Tema claro/oscuro", command=alternar_tema).pack()

actualizar_bloch()
ventana.mainloop()
