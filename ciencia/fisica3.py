import tkinter as tk
from tkinter import ttk, messagebox
import math
import time
from datetime import datetime
import matplotlib.pyplot as plt

# Constantes físicas
R = 8.314  # J/(mol·K)
Cv = 5 * R / 2  # Capacidad calorífica molar aire (aprox)
g = 9.81  # gravedad (m/s²)
P0 = 101325  # Presión al nivel del mar (Pa)
T0 = 288.15  # Temperatura estándar (K)
L = 0.0065   # Gradiente térmico (K/m)
M = 0.029    # Masa molar aire (kg/mol)
R_universal = 8.31447  # J/(mol K)

canvas_width = 400
canvas_height = 300
num_particles = 30

# Variables globales
particles = []
velocidad_px = 5  # velocidad de partículas por defecto

def calcular_altitud(p):
    if p <= 0:
        return 0
    try:
        h = (T0 / L) * (1 - (p / P0) ** (R_universal * L / (g * M)))
        return max(0, h)
    except:
        return 0

def inicializar_particulas():
    global particles
    particles.clear()
    for i in range(num_particles):
        x = i * (canvas_width / num_particles)
        y = 20 + (i * 12) % (canvas_height - 40)
        particles.append([x, y])

def mover_particulas():
    global particles, velocidad_px
    canvas.delete("all")

    # Dibujar ala simple
    canvas.create_oval(140, 120, 260, 180, fill='lightblue', outline='black')

    nuevas = []
    for x, y in particles:
        nuevo_x = x + velocidad_px
        if nuevo_x > canvas_width:
            nuevo_x = 0
        nuevas.append([nuevo_x, y])
        canvas.create_oval(nuevo_x, y, nuevo_x+5, y+5, fill='blue', outline='blue')

    particles[:] = nuevas

    actualizar_instrumentos()
    canvas.after(50, mover_particulas)

def simular(event=None):
    global velocidad_px
    try:
        V = scale_velocidad.get()
        T = scale_temperatura.get()
        P = scale_presion.get()
        n = 1.0  # mol fijo para simplificar
        A = 3.5  # área ala (m²)
        Cl = 1.1
        Cd = 0.04
        modo = modo_var.get()

        rho = 1.225 if modo == "Subsónico" else 0.5

        q = 0.5 * rho * V**2  # presión dinámica
        L_force = Cl * q * A
        D_force = Cd * q * A

        U = n * Cv * T
        V_gas = n * R * T / P

        result_text = (
            f"Modo: {modo}\n"
            f"Velocidad del aire: {V:.1f} m/s\n"
            f"Temperatura: {T:.1f} K\n"
            f"Presión: {P:.0f} Pa\n\n"
            f"Presión dinámica (q): {q:.2f} Pa\n"
            f"Sustentación (L): {L_force:.2f} N\n"
            f"Arrastre (D): {D_force:.2f} N\n"
            f"Volumen del gas (V): {V_gas:.4f} m³\n"
            f"Energía interna (U): {U:.2f} J\n"
        )
        result_var.set(result_text)

        altitud = calcular_altitud(P)
        altitud_var.set(f"{altitud:.1f} m")

        velocidad_px = max(2, min(15, int(V / 10)))

        temperaturas = list(range(200, 1001, 50))
        energias = [n * Cv * temp for temp in temperaturas]
        plt.figure(figsize=(5,3))
        plt.plot(temperaturas, energias, 'r-', linewidth=2)
        plt.title("Temperatura vs Energía Interna")
        plt.xlabel("Temperatura (K)")
        plt.ylabel("Energía Interna (J)")
        plt.grid(True)
        plt.tight_layout()
        plt.savefig("grafico_termodinamico.png")
        plt.close()

    except Exception as e:
        messagebox.showerror("Error", f"Entrada inválida: {e}")

def actualizar_instrumentos():
    hora = time.strftime("%H:%M:%S")
    reloj_var.set(hora)

    try:
        V = scale_velocidad.get()
        modo = modo_var.get()
        rho = 1.225 if modo == "Subsónico" else 0.5
        q = 0.5 * rho * V**2
        presion_dinamica_var.set(int(q))
        barra_presion.config(value=int(q))
    except:
        presion_dinamica_var.set(0)
        barra_presion.config(value=0)

root = tk.Tk()
root.title("Simulador Aerodinámica y Termodinámica Avanzado")
root.config(bg="black")
root.geometry("900x520")

frame_control = tk.Frame(root, bg="black")
frame_control.pack(side=tk.LEFT, padx=10, pady=10, fill=tk.Y)

tk.Label(frame_control, text="Velocidad (m/s)", fg="white", bg="black").pack()
scale_velocidad = tk.Scale(frame_control, from_=10, to=300, orient=tk.HORIZONTAL,
                           length=250, bg="black", fg="white", troughcolor="gray",
                           command=lambda e: simular())
scale_velocidad.set(60)
scale_velocidad.pack(pady=5)

tk.Label(frame_control, text="Temperatura (K)", fg="white", bg="black").pack()
scale_temperatura = tk.Scale(frame_control, from_=200, to=1000, orient=tk.HORIZONTAL,
                             length=250, bg="black", fg="white", troughcolor="gray",
                             command=lambda e: simular())
scale_temperatura.set(288)
scale_temperatura.pack(pady=5)

tk.Label(frame_control, text="Presión (Pa)", fg="white", bg="black").pack()
scale_presion = tk.Scale(frame_control, from_=20000, to=120000, orient=tk.HORIZONTAL,
                         length=250, bg="black", fg="white", troughcolor="gray",
                         command=lambda e: simular())
scale_presion.set(101325)
scale_presion.pack(pady=5)

tk.Label(frame_control, text="Modo de Simulación", fg="white", bg="black").pack(pady=10)
modo_var = tk.StringVar(value="Subsónico")
modo_menu = ttk.OptionMenu(frame_control, modo_var, "Subsónico", "Subsónico", "Supersónico",
                          command=lambda e: simular())
modo_menu.pack()

result_var = tk.StringVar()
tk.Label(frame_control, textvariable=result_var, fg="white", bg="black", justify=tk.LEFT).pack(pady=10)

frame_instr = tk.Frame(root, bg="black")
frame_instr.pack(side=tk.RIGHT, padx=10, pady=10, fill=tk.Y)

tk.Label(frame_instr, text="Reloj", fg="white", bg="black").pack()
reloj_var = tk.StringVar()
tk.Label(frame_instr, textvariable=reloj_var, fg="lime", bg="black", font=("Consolas", 24)).pack(pady=5)

tk.Label(frame_instr, text="Altímetro (m)", fg="white", bg="black").pack(pady=(15,0))
altitud_var = tk.StringVar(value="0.0 m")
tk.Label(frame_instr, textvariable=altitud_var, fg="cyan", bg="black", font=("Consolas", 20)).pack()

tk.Label(frame_instr, text="Presión Dinámica (Pa)", fg="white", bg="black").pack(pady=(15,0))
presion_dinamica_var = tk.IntVar()
barra_presion = ttk.Progressbar(frame_instr, orient='horizontal', length=200,
                               mode='determinate', maximum=30000,
                               variable=presion_dinamica_var)
barra_presion.pack(pady=5)

canvas = tk.Canvas(root, width=canvas_width, height=canvas_height, bg="white")
canvas.pack(side=tk.RIGHT, padx=10, pady=10)

inicializar_particulas()
mover_particulas()
simular()

root.mainloop()
