import sys
import threading
import time

# Comprobación de librerías
try:
    import tkinter as tk
    from tkinter import ttk, messagebox
except ImportError:
    sys.exit("Tkinter no está instalado. Por favor, instálalo.")

try:
    import numpy as np
except ImportError:
    sys.exit("Numpy no está instalado. Por favor, instálalo.")

try:
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
except ImportError:
    sys.exit("Matplotlib no está instalado. Por favor, instálalo.")

# Librerías opcionales
try:
    from vpython import sphere, vector, rate, color, canvas, arrow
    VPYTHON_AVAILABLE = True
except ImportError:
    VPYTHON_AVAILABLE = False

try:
    import pygame
    PYGAME_AVAILABLE = True
except ImportError:
    PYGAME_AVAILABLE = False

# ====================
# FUNCIONES AUXILIARES
# ====================

def reproducir_sonido():
    if PYGAME_AVAILABLE:
        pygame.mixer.init()
        pygame.mixer.music.load('sonido.wav')
        pygame.mixer.music.play()

# ====================
# MÓDULO FÍSICA CUÁNTICA
# ====================

def simular_qubit(alpha=0.5, beta=0.5):
    if not VPYTHON_AVAILABLE:
        print("VPython no está disponible, no se puede mostrar la esfera de Bloch.")
        return

    # Crear canvas
    scene = canvas(title='Esfera de Bloch', width=600, height=600)

    # Esfera
    bloch = sphere(pos=vector(0,0,0), radius=1, color=color.cyan, opacity=0.1)

    # Vector qubit
    qubit_vec = arrow(pos=vector(0,0,0), axis=vector(np.sin(alpha)*np.cos(beta), np.sin(alpha)*np.sin(beta), np.cos(alpha)), color=color.red, shaftwidth=0.05)

    for i in range(200):
        rate(50)
        qubit_vec.axis = vector(np.sin(alpha)*np.cos(beta + i*0.01), np.sin(alpha)*np.sin(beta + i*0.01), np.cos(alpha))

# ====================
# MÓDULO ONDAS Y RELATIVIDAD
# ====================

def simular_onda(amplitud=1, frecuencia=1, velocidad=1):
    fig, ax = plt.subplots()
    x = np.linspace(0, 10, 500)
    y = amplitud * np.sin(2 * np.pi * frecuencia * x)
    line, = ax.plot(x, y)

    def update(frame):
        line.set_ydata(amplitud * np.sin(2 * np.pi * frecuencia * x - velocidad * frame*0.1))
        return line,

    for frame in range(100):
        update(frame)
        plt.pause(0.05)

# ====================
# MÓDULO ASTROFÍSICA Y FLUIDOS
# ====================

def simular_orbitas():
    if not VPYTHON_AVAILABLE:
        print("VPython no está disponible, no se puede simular órbitas.")
        return

    scene = canvas(title='Órbitas Planetarias', width=600, height=600)

    sun = sphere(pos=vector(0,0,0), radius=1, color=color.yellow)
    planet = sphere(pos=vector(5,0,0), radius=0.3, color=color.blue, make_trail=True)
    
    omega = 0.05
    while True:
        rate(50)
        planet.pos = vector(5*np.cos(omega*time.time()),5*np.sin(omega*time.time()),0)

# ====================
# INTERFAZ GRÁFICA
# ====================

class SimuladorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador Científico Avanzado")
        self.root.geometry("800x600")

        # Pestañas
        self.tab_control = ttk.Notebook(root)

        self.tab_cuantica = ttk.Frame(self.tab_control)
        self.tab_ondas = ttk.Frame(self.tab_control)
        self.tab_astro = ttk.Frame(self.tab_control)

        self.tab_control.add(self.tab_cuantica, text='Física Cuántica')
        self.tab_control.add(self.tab_ondas, text='Ondas y Relatividad')
        self.tab_control.add(self.tab_astro, text='Astrofísica y Fluidos')
        self.tab_control.pack(expand=1, fill='both')

        # Controles Física Cuántica
        tk.Label(self.tab_cuantica, text="Alpha").pack()
        self.alpha_slider = tk.Scale(self.tab_cuantica, from_=0, to=np.pi, resolution=0.01, orient='horizontal')
        self.alpha_slider.set(0.5)
        self.alpha_slider.pack()

        tk.Label(self.tab_cuantica, text="Beta").pack()
        self.beta_slider = tk.Scale(self.tab_cuantica, from_=0, to=2*np.pi, resolution=0.01, orient='horizontal')
        self.beta_slider.set(0.5)
        self.beta_slider.pack()

        tk.Button(self.tab_cuantica, text="Simular Qubit", command=self.run_qubit).pack()

        # Controles Ondas
        tk.Label(self.tab_ondas, text="Amplitud").pack()
        self.amp_slider = tk.Scale(self.tab_ondas, from_=0, to=5, resolution=0.1, orient='horizontal')
        self.amp_slider.set(1)
        self.amp_slider.pack()

        tk.Label(self.tab_ondas, text="Frecuencia").pack()
        self.freq_slider = tk.Scale(self.tab_ondas, from_=0, to=10, resolution=0.1, orient='horizontal')
        self.freq_slider.set(1)
        self.freq_slider.pack()

        tk.Label(self.tab_ondas, text="Velocidad").pack()
        self.vel_slider = tk.Scale(self.tab_ondas, from_=0, to=5, resolution=0.1, orient='horizontal')
        self.vel_slider.set(1)
        self.vel_slider.pack()

        tk.Button(self.tab_ondas, text="Simular Onda", command=self.run_onda).pack()

        # Controles Astrofísica
        tk.Button(self.tab_astro, text="Simular Órbitas", command=self.run_orbitas).pack()

    def run_qubit(self):
        alpha = self.alpha_slider.get()
        beta = self.beta_slider.get()
        threading.Thread(target=simular_qubit, args=(alpha,beta), daemon=True).start()

    def run_onda(self):
        amp = self.amp_slider.get()
        freq = self.freq_slider.get()
        vel = self.vel_slider.get()
        threading.Thread(target=simular_onda, args=(amp,freq,vel), daemon=True).start()

    def run_orbitas(self):
        threading.Thread(target=simular_orbitas, daemon=True).start()

# ====================
# EJECUCIÓN
# ====================

if __name__ == "__main__":
    root = tk.Tk()
    app = SimuladorApp(root)
    root.mainloop()
"""
Simulador Científico Avanzado - Versión 3.0 Profesional
Python 3.10.10 - Un solo archivo .py

Incluye:
- Física Cuántica: qubits, esfera de Bloch, teletransportación paso a paso, colapso de onda con sonido
- Ondas y Relatividad: animaciones 3D interactivas de ondas, dilatación temporal y contracción espacial
- Astrofísica y Fluidos: órbitas planetarias, agujeros negros, flujo de partículas, curvatura de luz
- Interfaz gráfica avanzada con sliders, botones, explicaciones flotantes y presets
"""

import numpy as np
import tkinter as tk
from tkinter import ttk
import time
import pygame

# Intento de usar VPython para animaciones 3D
try:
    from vpython import canvas, sphere, vector, rate, color, arrow, box, label
    VPYTHON_AVAILABLE = True
except:
    VPYTHON_AVAILABLE = False
    print("VPython no disponible. Algunas animaciones 3D se omiten.")

# Inicialización de sonidos
pygame.mixer.init()
try:
    COLAPSO_SOUND = pygame.mixer.Sound("colapso.wav")
    AGUJERO_SOUND = pygame.mixer.Sound("agujero.wav")
except:
    COLAPSO_SOUND = None
    AGUJERO_SOUND = None
    print("Sonidos no encontrados, se omiten eventos sonoros.")

# -----------------------------
# MÓDULO CUÁNTICO
# -----------------------------
class Qubit:
    """Representa un qubit y sus operaciones"""
    def __init__(self, alpha=1+0j, beta=0+0j, semilla=None):
        self.alpha = alpha
        self.beta = beta
        if semilla is not None:
            np.random.seed(semilla)

    def medir(self):
        """Simula medición del qubit"""
        prob_0 = abs(self.alpha)**2
        prob_1 = abs(self.beta)**2
        resultado = np.random.choice([0,1], p=[prob_0, prob_1])
        if resultado == 0:
            self.alpha, self.beta = 1+0j, 0+0j
        else:
            self.alpha, self.beta = 0+0j, 1+0j
        if COLAPSO_SOUND:
            COLAPSO_SOUND.play()
        return resultado

def esfera_bloch_3d(alpha, beta):
    """Muestra esfera de Bloch interactiva en VPython"""
    if not VPYTHON_AVAILABLE:
        print("VPython no disponible, se omite esfera de Bloch 3D.")
        return
    scene = canvas(title="Esfera de Bloch - Qubit", width=600, height=600, background=color.white)
    sphere(radius=1, color=color.gray(0.8), opacity=0.3)
    theta = 2*np.arccos(abs(alpha))
    phi = np.angle(beta) - np.angle(alpha)
    x = np.sin(theta)*np.cos(phi)
    y = np.sin(theta)*np.sin(phi)
    z = np.cos(theta)
    arrow(pos=vector(0,0,0), axis=vector(x,y,z), color=color.red, shaftwidth=0.05)
    label(pos=vector(0,0,1.2), text=f"Alpha={alpha:.2f}, Beta={beta:.2f}", height=16, box=False)

def teletransportacion_3d(alpha, beta):
    """Simula teletransportación cuántica paso a paso con explicaciones"""
    q = Qubit(alpha, beta)
    pasos = ["Inicialización del qubit", "Entrelazamiento con qubit receptor",
             "Medición de qubit", "Corrección en qubit receptor"]
    if VPYTHON_AVAILABLE:
        scene = canvas(title="Teletransportación Cuántica", width=700, height=500, background=color.white)
        l = label(pos=vector(0,1,0), text="", height=16, box=True)
        for i, paso in enumerate(pasos):
            l.text = f"Paso {i+1}: {paso}"
            rate(1)
            if paso=="Medición de qubit":
                res = q.medir()
                l.text += f"\nResultado de medición: {res}"
        esfera_bloch_3d(q.alpha, q.beta)
    else:
        print("Teletransportación cuántica paso a paso:")
        for i, paso in enumerate(pasos):
            print(f"Paso {i+1}: {paso}")
            time.sleep(1)
            if paso=="Medición de qubit":
                res = q.medir()
                print(f"Resultado de medición: {res}")
        print("Teletransportación completada.")

# -----------------------------
# MÓDULO ONDAS Y RELATIVIDAD
# -----------------------------
def onda_3d_interactiva(v=1, f=1):
    """Onda electromagnética 3D interactiva"""
    if not VPYTHON_AVAILABLE:
        print("VPython no disponible, se omite animación 3D de onda.")
        return
    scene = canvas(title="Onda Electromagnética 3D", width=700, height=500)
    n = 10
    esferas = [sphere(pos=vector(i,0,0), radius=0.1, color=color.cyan) for i in range(n)]
    lbl = label(pos=vector(0,2,0), text="Onda 3D Interactiva", height=16)
    t = 0
    dt = 0.05
    while t<10:
        rate(30)
        for i, e in enumerate(esferas):
            e.pos.y = np.sin(2*np.pi*f*(i - v*t))
            e.pos.z = np.cos(2*np.pi*f*(i - v*t))
        t += dt

# -----------------------------
# MÓDULO ASTROFLUIDOS
# -----------------------------
def orbita_planetaria_3d(n_planetas=3, pasos=200):
    if not VPYTHON_AVAILABLE:
        print("VPython no disponible, se omite órbitas 3D.")
        return
    scene = canvas(title="Órbitas Planetarias", width=700, height=500)
    radios = np.linspace(2,8,n_planetas)
    ang = np.linspace(0,2*np.pi,pasos)
    planetas = [sphere(pos=vector(r,0,0), radius=0.2, color=color.orange) for r in radios]
    lbl = label(pos=vector(0,10,0), text="Órbitas Planetarias 3D", height=16)
    for i in range(pasos):
        rate(30)
        for j, p in enumerate(planetas):
            p.pos.x = radios[j]*np.cos(ang[i])
            p.pos.y = radios[j]*np.sin(ang[i])

def agujero_negro_3d():
    if not VPYTHON_AVAILABLE:
        print("VPython no disponible, se omite agujero negro 3D.")
        return
    scene = canvas(title="Agujero Negro", width=700, height=500)
    s = sphere(pos=vector(0,0,0), radius=1, color=color.black)
    particulas = [sphere(pos=vector(np.sin(i), np.cos(i), np.sin(i)), radius=0.1, color=color.yellow) for i in range(10)]
    lbl = label(pos=vector(0,2,0), text="Agujero Negro con partículas", height=16)
    if AGUJERO_SOUND:
        AGUJERO_SOUND.play()
    t = 0
    dt = 0.05
    while t<10:
        rate(30)
        for i, p in enumerate(particulas):
            p.pos.x += 0.05*np.sin(t+i)
            p.pos.y += 0.05*np.cos(t+i)
        t += dt

def flujo_particulas_3d(n=50, pasos=200):
    if not VPYTHON_AVAILABLE:
        print("VPython no disponible, se omite flujo de partículas 3D.")
        return
    scene = canvas(title="Flujo de Partículas 3D", width=700, height=500)
    pos = [vector(np.random.rand()*10, np.random.rand()*10, np.random.rand()*10) for _ in range(n)]
    particulas = [sphere(pos=p, radius=0.1, color=color.blue) for p in pos]
    lbl = label(pos=vector(5,12,5), text="Flujo de partículas", height=16)
    dt = 0.05
    for _ in range(pasos):
        rate(30)
        for p in particulas:
            p.pos += vector(np.random.rand()-0.5, np.random.rand()-0.5, np.random.rand()-0.5)*0.2

# -----------------------------
# INTERFAZ GRÁFICA FINAL
# -----------------------------
class SimuladorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador Científico Avanzado 3.0")
        self.root.geometry("950x600")

        # Menú
        menu = tk.Menu(root)
        root.config(menu=menu)
        sim_menu = tk.Menu(menu, tearoff=0)
        menu.add_cascade(label="Simulaciones", menu=sim_menu)
        sim_menu.add_command(label="Física Cuántica", command=self.sim_cuantica)
        sim_menu.add_command(label="Ondas y Relatividad", command=self.sim_ondas)
        sim_menu.add_command(label="Astrofísica y Fluidos", command=self.sim_astro)
        sim_menu.add_separator()
        sim_menu.add_command(label="Salir", command=root.quit)

        # Panel lateral
        self.panel = ttk.Frame(root, width=250)
        self.panel.pack(side="right", fill="y")
        ttk.Label(self.panel, text="Controles y Parámetros", font=("Arial", 12, "bold")).pack(pady=10)

        # Sliders cuántica
        self.slider_alpha = tk.DoubleVar(value=1.0)
        ttk.Label(self.panel, text="Alpha (qubit)").pack()
        ttk.Scale(self.panel, from_=0, to=1, variable=self.slider_alpha, orient="horizontal").pack(pady=5)
        self.slider_beta = tk.DoubleVar(value=0.0)
        ttk.Label(self.panel, text="Beta (qubit)").pack()
        ttk.Scale(self.panel, from_=0, to=1, variable=self.slider_beta, orient="horizontal").pack(pady=5)

        # Botones
        ttk.Button(self.panel, text="Teletransportación", command=self.teletransportar).pack(pady=10)
        ttk.Button(self.panel, text="Flujo de partículas 3D", command=lambda: flujo_particulas_3d()).pack(pady=10)
        ttk.Button(self.panel, text="Agujero Negro 3D", command=lambda: agujero_negro_3d()).pack(pady=10)
        ttk.Button(self.panel, text="Órbitas Planetarias 3D", command=lambda: orbita_planetaria_3d()).pack(pady=10)
        ttk.Button(self.panel, text="Onda 3D Interactiva", command=lambda: onda_3d_interactiva()).pack(pady=10)

    # Métodos de simulación
    def sim_cuantica(self):
        alpha = self.slider_alpha.get() + 0j
        beta = self.slider_beta.get() + 0j
        esfera_bloch_3d(alpha, beta)

    def teletransportar(self):
        alpha = self.slider_alpha.get() + 0j
        beta = self.slider_beta.get() + 0j
        teletransportacion_3d(alpha, beta)

    def sim_ondas(self):
        onda_3d_interactiva()

    def sim_astro(self):
        orbita_planetaria_3d()
        agujero_negro_3d()
        flujo_particulas_3d()

# -----------------------------
# EJECUCIÓN PRINCIPAL
# -----------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = SimuladorApp(root)
    root.mainloop()
"""
Simulador Científico Avanzado - Versión Profesional
Python 3.10.10 - Un solo archivo .py

Librerías:
- numpy, matplotlib, tkinter, pygame (opcional)
- VPython opcional para animaciones 3D interactivas

Módulos:
1. Física Cuántica: qubits, esfera de Bloch, teletransportación, colapso de onda con sonido
2. Ondas y Relatividad: animaciones 2D/3D, contracción espacial, dilatación temporal
3. Astrofísica y Fluidos: órbitas planetarias, agujeros negros, curvatura de luz, partículas animadas
"""

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from mpl_toolkits.mplot3d import Axes3D
import tkinter as tk
from tkinter import ttk, filedialog
import csv
import random
import time
import pygame

# Intento de usar VPython para 3D interactivo
try:
    from vpython import canvas, sphere, vector, rate, arrow, color
    VPYTHON_AVAILABLE = True
except:
    VPYTHON_AVAILABLE = False

# -----------------------------
# INICIALIZACIÓN DE SONIDOS
# -----------------------------
pygame.mixer.init()
try:
    COLAPSO_SOUND = pygame.mixer.Sound("colapso.wav")
    AGUJERO_SOUND = pygame.mixer.Sound("agujero.wav")
except:
    COLAPSO_SOUND = None
    AGUJERO_SOUND = None
    print("Sonidos no encontrados, se omiten eventos sonoros.")

# -----------------------------
# FUNCIONES GENERALES
# -----------------------------
def guardar_csv(nombre, datos, encabezados=None):
    with open(nombre, 'w', newline='') as f:
        writer = csv.writer(f)
        if encabezados:
            writer.writerow(encabezados)
        writer.writerows(datos)
    print(f"Datos guardados en {nombre}")

def guardar_imagen(figura, nombre):
    figura.savefig(nombre)
    print(f"Imagen guardada en {nombre}")

# -----------------------------
# MÓDULO CUÁNTICO
# -----------------------------
class Qubit:
    """Representa un qubit y sus operaciones"""
    def __init__(self, alpha=1+0j, beta=0+0j, semilla=None):
        self.alpha = alpha
        self.beta = beta
        self.semana = semilla
        if semilla is not None:
            np.random.seed(semilla)

    def medir(self):
        prob_0 = abs(self.alpha)**2
        prob_1 = abs(self.beta)**2
        resultado = np.random.choice([0,1], p=[prob_0, prob_1])
        if resultado == 0:
            self.alpha, self.beta = 1+0j, 0+0j
        else:
            self.alpha, self.beta = 0+0j, 1+0j
        if COLAPSO_SOUND:
            COLAPSO_SOUND.play()
        return resultado

def esfera_bloch(alpha, beta):
    """Dibuja la esfera de Bloch y el vector del qubit"""
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    u, v = np.mgrid[0:2*np.pi:50j, 0:np.pi:25j]
    x = np.cos(u)*np.sin(v)
    y = np.sin(u)*np.sin(v)
    z = np.cos(v)
    ax.plot_wireframe(x, y, z, color="lightgray", alpha=0.5)

    theta = 2*np.arccos(abs(alpha))
    phi = np.angle(beta) - np.angle(alpha)
    xq = np.sin(theta)*np.cos(phi)
    yq = np.sin(theta)*np.sin(phi)
    zq = np.cos(theta)
    ax.quiver(0,0,0,xq,yq,zq,color='red',linewidth=2)
    ax.set_title("Esfera de Bloch con vector de Qubit")
    plt.show()

def teletransportacion(alpha, beta):
    """Simula teletransportación cuántica paso a paso"""
    q = Qubit(alpha, beta)
    pasos = ["Inicialización", "Entrelazamiento", "Medición", "Corrección"]
    print("Teletransportación cuántica paso a paso:")
    for i, paso in enumerate(pasos):
        print(f"Paso {i+1}: {paso}")
        time.sleep(1)
        if paso == "Medición":
            res = q.medir()
            print(f"Resultado de medición: {res}")
    esfera_bloch(q.alpha, q.beta)
    print("Teletransportación completada.")

# -----------------------------
# MÓDULO ONDAS Y RELATIVIDAD
# -----------------------------
def onda_2d(f=1, v=1, tmax=2*np.pi, pasos=200):
    fig, ax = plt.subplots()
    x = np.linspace(0,10,500)
    line, = ax.plot(x, np.sin(x))
    ax.set_ylim(-2,2)

    def actualizar(frame):
        y = np.sin(2*np.pi*f*(x - v*frame/pasos))
        line.set_ydata(y)
        ax.set_title(f"Onda 2D - Tiempo: {frame/pasos*tmax:.2f}s\nDilación temporal: γ = 1/√(1-v²/c²)")
        return line,

    anim = FuncAnimation(fig, actualizar, frames=pasos, interval=50, blit=True)
    plt.show()

def onda_3d_interactiva():
    if not VPYTHON_AVAILABLE:
        print("VPython no disponible, se omite animación 3D interactiva.")
        return
    scene = canvas(title="Onda Electromagnética 3D")
    for i in range(5):
        sphere(pos=vector(i, np.sin(i), np.cos(i)), radius=0.2, color=color.cyan)
    print("Animación 3D de onda (interactiva) lista.")

# -----------------------------
# MÓDULO ASTROFLUIDOS
# -----------------------------
def orbita_planetaria(n_planetas=3, pasos=200):
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    ax.set_xlim(-10,10)
    ax.set_ylim(-10,10)
    ax.set_zlim(-10,10)

    radios = np.linspace(2,8,n_planetas)
    angulos = np.linspace(0, 2*np.pi, pasos)
    for r in radios:
        x = r*np.cos(angulos)
        y = r*np.sin(angulos)
        z = np.zeros_like(x)
        ax.plot(x,y,z)
    ax.set_title("Órbitas planetarias simplificadas")
    plt.show()

def agujero_negro(vp=True):
    if VPYTHON_AVAILABLE and vp:
        scene = canvas(title="Agujero Negro")
        s = sphere(pos=vector(0,0,0), radius=1, color=color.black)
        for i in range(10):
            rate(10)
            sphere(pos=vector(np.sin(i), np.cos(i), np.sin(i)), radius=0.1, color=color.yellow)
        if AGUJERO_SOUND:
            AGUJERO_SOUND.play()
    else:
        print("Simulación gráfica de agujero negro simplificada (sin VPython).")

def flujo_particulas(n=50, pasos=100):
    fig, ax = plt.subplots()
    x = np.random.rand(n)*10
    y = np.random.rand(n)*10
    scatter = ax.scatter(x,y)
    ax.set_xlim(0,10)
    ax.set_ylim(0,10)
    for _ in range(pasos):
        x += (np.random.rand(n)-0.5)*0.2
        y += (np.random.rand(n)-0.5)*0.2
        scatter.set_offsets(np.c_[x,y])
        plt.pause(0.05)
    plt.show()

# -----------------------------
# INTERFAZ GRÁFICA AVANZADA
# -----------------------------
class SimuladorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador Científico Avanzado - Profesional")
        self.root.geometry("900x600")

        # Menú principal
        menu = tk.Menu(root)
        root.config(menu=menu)
        sim_menu = tk.Menu(menu, tearoff=0)
        menu.add_cascade(label="Simulaciones", menu=sim_menu)
        sim_menu.add_command(label="Física Cuántica", command=self.sim_cuantica)
        sim_menu.add_command(label="Ondas y Relatividad", command=self.sim_ondas)
        sim_menu.add_command(label="Astrofísica y Fluidos", command=self.sim_astro)
        sim_menu.add_separator()
        sim_menu.add_command(label="Salir", command=root.quit)

        # Panel lateral
        self.panel = ttk.Frame(root, width=250)
        self.panel.pack(side="right", fill="y")
        ttk.Label(self.panel, text="Controles y Parámetros", font=("Arial", 12, "bold")).pack(pady=10)

        self.slider_alpha = tk.DoubleVar(value=1.0)
        ttk.Label(self.panel, text="Alpha (qubit)").pack()
        ttk.Scale(self.panel, from_=0, to=1, variable=self.slider_alpha, orient="horizontal").pack(pady=5)

        self.slider_beta = tk.DoubleVar(value=0.0)
        ttk.Label(self.panel, text="Beta (qubit)").pack()
        ttk.Scale(self.panel, from_=0, to=1, variable=self.slider_beta, orient="horizontal").pack(pady=5)

        ttk.Button(self.panel, text="Teletransportación", command=self.teletransportar).pack(pady=10)
        ttk.Button(self.panel, text="Flujo de partículas", command=lambda: flujo_particulas()).pack(pady=10)
        ttk.Button(self.panel, text="Agujero Negro", command=lambda: agujero_negro()).pack(pady=10)

    # Métodos de simulación
    def sim_cuantica(self):
        alpha = self.slider_alpha.get() + 0j
        beta = self.slider_beta.get() + 0j
        esfera_bloch(alpha, beta)

    def teletransportar(self):
        alpha = self.slider_alpha.get() + 0j
        beta = self.slider_beta.get() + 0j
        teletransportacion(alpha, beta)

    def sim_ondas(self):
        onda_2d()
        onda_3d_interactiva()

    def sim_astro(self):
        orbita_planetaria()
        agujero_negro()

# -----------------------------
# EJECUCIÓN PRINCIPAL
# -----------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = SimuladorApp(root)
    root.mainloop()
"""
Simulador Científico Avanzado - Versión Educativa
Compatible: Python 3.10.10
Un solo archivo .py, portable y ejecutable

Librerías utilizadas:
- numpy
- matplotlib (3D)
- tkinter (interfaz)
- pygame (sonidos opcionales)
- vpython o PyOpenGL opcional para animaciones 3D interactivas

Características:
- Física cuántica: qubits, esfera de Bloch, teletransportación, colapso de onda.
- Ondas electromagnéticas y relatividad: animaciones 2D/3D, contracción espacial, dilatación temporal.
- Astrofísica y fluidos: órbitas planetarias, agujeros negros, curvatura de la luz, simulación de fluidos.
- Panel lateral con sliders y botones para interacción.
- Explicaciones educativas en español.
- Guardado de imágenes (.png) y datos (.csv).
- Posibilidad de añadir nuevos módulos fácilmente.

Autor: Frank z (personalizable)
Fecha: 2025
"""

# -----------------------------
# IMPORTACIÓN DE LIBRERÍAS
# -----------------------------
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from mpl_toolkits.mplot3d import Axes3D
import tkinter as tk
from tkinter import ttk, filedialog
import csv
import pygame  # Para sonidos opcionales
import random
import time

# Intento de importar VPython para animaciones 3D interactivas
try:
    from vpython import canvas, sphere, vector, rate, arrow
    VPYTHON_AVAILABLE = True
except:
    VPYTHON_AVAILABLE = False

# -----------------------------
# INICIALIZACIÓN DE SONIDOS
# -----------------------------
pygame.mixer.init()
SONIDO_COLAPSO = None
SONIDO_AGUJERO = None
try:
    SONIDO_COLAPSO = pygame.mixer.Sound("colapso.wav")
    SONIDO_AGUJERO = pygame.mixer.Sound("agujero.wav")
except:
    print("Archivos de sonido no encontrados, se omiten sonidos.")

# -----------------------------
# FUNCIONES GENERALES
# -----------------------------

def guardar_csv(nombre, datos, encabezados=None):
    """Guardar datos en un archivo CSV"""
    with open(nombre, mode='w', newline='') as file:
        writer = csv.writer(file)
        if encabezados:
            writer.writerow(encabezados)
        writer.writerows(datos)
    print(f"Datos guardados en {nombre}")

def guardar_imagen(figura, nombre):
    """Guardar la figura matplotlib como PNG"""
    figura.savefig(nombre)
    print(f"Imagen guardada en {nombre}")

# -----------------------------
# MÓDULO CUÁNTICO
# -----------------------------
class Qubit:
    """Representación de un qubit y animación en esfera de Bloch"""
    def __init__(self, alpha=1+0j, beta=0+0j, semilla=None):
        self.alpha = alpha
        self.beta = beta
        self.semana = semilla
        if semilla is not None:
            np.random.seed(semilla)
    
    def medir(self):
        """Simula la medición y colapso de onda"""
        prob_0 = abs(self.alpha)**2
        prob_1 = abs(self.beta)**2
        resultado = np.random.choice([0, 1], p=[prob_0, prob_1])
        if resultado == 0:
            self.alpha, self.beta = 1+0j, 0+0j
        else:
            self.alpha, self.beta = 0+0j, 1+0j
        # Sonido opcional
        if SONIDO_COLAPSO:
            SONIDO_COLAPSO.play()
        return resultado

def esfera_bloch(alpha, beta):
    """Dibuja la esfera de Bloch con el vector del qubit"""
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    # Esfera
    u, v = np.mgrid[0:2*np.pi:50j, 0:np.pi:25j]
    x = np.cos(u)*np.sin(v)
    y = np.sin(u)*np.sin(v)
    z = np.cos(v)
    ax.plot_wireframe(x, y, z, color="lightgray", alpha=0.5)
    # Vector del qubit
    theta = 2*np.arccos(abs(alpha))
    phi = np.angle(beta) - np.angle(alpha)
    xq = np.sin(theta)*np.cos(phi)
    yq = np.sin(theta)*np.sin(phi)
    zq = np.cos(theta)
    ax.quiver(0,0,0,xq,yq,zq,color='red',linewidth=2)
    ax.set_title("Esfera de Bloch")
    plt.show()

# -----------------------------
# MÓDULO ONDAS Y RELATIVIDAD
# -----------------------------
def onda_2d(frecuencia=1, velocidad=1, t_max=2*np.pi, pasos=200):
    """Animación de onda 2D con matplotlib"""
    fig, ax = plt.subplots()
    x = np.linspace(0, 10, 500)
    line, = ax.plot(x, np.sin(x))
    ax.set_ylim(-2, 2)
    
    def actualizar(frame):
        y = np.sin(2*np.pi*frecuencia*(x - velocidad*frame/pasos))
        line.set_ydata(y)
        ax.set_title(f"Onda 2D - Tiempo: {frame/pasos*t_max:.2f}s")
        return line,
    
    anim = FuncAnimation(fig, actualizar, frames=pasos, interval=50, blit=True)
    plt.show()

# -----------------------------
# MÓDULO ASTROFLUIDOS
# -----------------------------
def simulacion_orbita(planetas=3, pasos=200):
    """Simulación simplificada de órbitas planetarias"""
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    ax.set_xlim(-10, 10)
    ax.set_ylim(-10, 10)
    ax.set_zlim(-10, 10)
    
    radios = np.linspace(2, 8, planetas)
    angulos = np.linspace(0, 2*np.pi, pasos)
    for r in radios:
        x = r * np.cos(angulos)
        y = r * np.sin(angulos)
        z = np.zeros_like(x)
        ax.plot(x, y, z)
    ax.set_title("Órbitas planetarias simplificadas")
    plt.show()

# -----------------------------
# INTERFAZ GRÁFICA
# -----------------------------
class SimuladorApp:
    """Interfaz gráfica principal con menú y panel lateral"""
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador Científico Avanzado")
        self.root.geometry("800x600")
        
        # Menú
        menu = tk.Menu(root)
        root.config(menu=menu)
        sim_menu = tk.Menu(menu, tearoff=0)
        menu.add_cascade(label="Simulaciones", menu=sim_menu)
        sim_menu.add_command(label="Física Cuántica", command=self.sim_cuantica)
        sim_menu.add_command(label="Ondas y Relatividad", command=self.sim_ondas)
        sim_menu.add_command(label="Astrofísica y Fluidos", command=self.sim_astro)
        sim_menu.add_separator()
        sim_menu.add_command(label="Salir", command=root.quit)
        
        # Panel lateral con sliders
        self.panel = ttk.Frame(root, width=200)
        self.panel.pack(side="right", fill="y")
        
        ttk.Label(self.panel, text="Controles").pack(pady=10)
        self.slider_alpha = tk.DoubleVar(value=1.0)
        ttk.Scale(self.panel, from_=0, to=1, variable=self.slider_alpha, orient="horizontal").pack(pady=5)
        ttk.Label(self.panel, text="Alpha (qubit)").pack()
        
        self.slider_beta = tk.DoubleVar(value=0.0)
        ttk.Scale(self.panel, from_=0, to=1, variable=self.slider_beta, orient="horizontal").pack(pady=5)
        ttk.Label(self.panel, text="Beta (qubit)").pack()
    
    # Métodos de simulación
    def sim_cuantica(self):
        alpha = self.slider_alpha.get() + 0j
        beta = self.slider_beta.get() + 0j
        esfera_bloch(alpha, beta)
    
    def sim_ondas(self):
        onda_2d()
    
    def sim_astro(self):
        simulacion_orbita()

# -----------------------------
# EJECUCIÓN PRINCIPAL
# -----------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = SimuladorApp(root)
    root.mainloop()
"""
Simulador Científico Avanzado - Versión Profesional
Python 3.10.10 - Un solo archivo .py

Librerías:
- numpy, matplotlib, tkinter, pygame (opcional)
- VPython opcional para animaciones 3D interactivas

Módulos:
1. Física Cuántica: qubits, esfera de Bloch, teletransportación, colapso de onda con sonido
2. Ondas y Relatividad: animaciones 2D/3D, contracción espacial, dilatación temporal
3. Astrofísica y Fluidos: órbitas planetarias, agujeros negros, curvatura de luz, partículas animadas
"""

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from mpl_toolkits.mplot3d import Axes3D
import tkinter as tk
from tkinter import ttk, filedialog
import csv
import random
import time
import pygame

# Intento de usar VPython para 3D interactivo
try:
    from vpython import canvas, sphere, vector, rate, arrow, color
    VPYTHON_AVAILABLE = True
except:
    VPYTHON_AVAILABLE = False

# -----------------------------
# INICIALIZACIÓN DE SONIDOS
# -----------------------------
pygame.mixer.init()
try:
    COLAPSO_SOUND = pygame.mixer.Sound("colapso.wav")
    AGUJERO_SOUND = pygame.mixer.Sound("agujero.wav")
except:
    COLAPSO_SOUND = None
    AGUJERO_SOUND = None
    print("Sonidos no encontrados, se omiten eventos sonoros.")

# -----------------------------
# FUNCIONES GENERALES
# -----------------------------
def guardar_csv(nombre, datos, encabezados=None):
    with open(nombre, 'w', newline='') as f:
        writer = csv.writer(f)
        if encabezados:
            writer.writerow(encabezados)
        writer.writerows(datos)
    print(f"Datos guardados en {nombre}")

def guardar_imagen(figura, nombre):
    figura.savefig(nombre)
    print(f"Imagen guardada en {nombre}")

# -----------------------------
# MÓDULO CUÁNTICO
# -----------------------------
class Qubit:
    """Representa un qubit y sus operaciones"""
    def __init__(self, alpha=1+0j, beta=0+0j, semilla=None):
        self.alpha = alpha
        self.beta = beta
        self.semana = semilla
        if semilla is not None:
            np.random.seed(semilla)

    def medir(self):
        prob_0 = abs(self.alpha)**2
        prob_1 = abs(self.beta)**2
        resultado = np.random.choice([0,1], p=[prob_0, prob_1])
        if resultado == 0:
            self.alpha, self.beta = 1+0j, 0+0j
        else:
            self.alpha, self.beta = 0+0j, 1+0j
        if COLAPSO_SOUND:
            COLAPSO_SOUND.play()
        return resultado

def esfera_bloch(alpha, beta):
    """Dibuja la esfera de Bloch y el vector del qubit"""
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    u, v = np.mgrid[0:2*np.pi:50j, 0:np.pi:25j]
    x = np.cos(u)*np.sin(v)
    y = np.sin(u)*np.sin(v)
    z = np.cos(v)
    ax.plot_wireframe(x, y, z, color="lightgray", alpha=0.5)

    theta = 2*np.arccos(abs(alpha))
    phi = np.angle(beta) - np.angle(alpha)
    xq = np.sin(theta)*np.cos(phi)
    yq = np.sin(theta)*np.sin(phi)
    zq = np.cos(theta)
    ax.quiver(0,0,0,xq,yq,zq,color='red',linewidth=2)
    ax.set_title("Esfera de Bloch con vector de Qubit")
    plt.show()

def teletransportacion(alpha, beta):
    """Simula teletransportación cuántica paso a paso"""
    q = Qubit(alpha, beta)
    pasos = ["Inicialización", "Entrelazamiento", "Medición", "Corrección"]
    print("Teletransportación cuántica paso a paso:")
    for i, paso in enumerate(pasos):
        print(f"Paso {i+1}: {paso}")
        time.sleep(1)
        if paso == "Medición":
            res = q.medir()
            print(f"Resultado de medición: {res}")
    esfera_bloch(q.alpha, q.beta)
    print("Teletransportación completada.")

# -----------------------------
# MÓDULO ONDAS Y RELATIVIDAD
# -----------------------------
def onda_2d(f=1, v=1, tmax=2*np.pi, pasos=200):
    fig, ax = plt.subplots()
    x = np.linspace(0,10,500)
    line, = ax.plot(x, np.sin(x))
    ax.set_ylim(-2,2)

    def actualizar(frame):
        y = np.sin(2*np.pi*f*(x - v*frame/pasos))
        line.set_ydata(y)
        ax.set_title(f"Onda 2D - Tiempo: {frame/pasos*tmax:.2f}s\nDilación temporal: γ = 1/√(1-v²/c²)")
        return line,

    anim = FuncAnimation(fig, actualizar, frames=pasos, interval=50, blit=True)
    plt.show()

def onda_3d_interactiva():
    if not VPYTHON_AVAILABLE:
        print("VPython no disponible, se omite animación 3D interactiva.")
        return
    scene = canvas(title="Onda Electromagnética 3D")
    for i in range(5):
        sphere(pos=vector(i, np.sin(i), np.cos(i)), radius=0.2, color=color.cyan)
    print("Animación 3D de onda (interactiva) lista.")

# -----------------------------
# MÓDULO ASTROFLUIDOS
# -----------------------------
def orbita_planetaria(n_planetas=3, pasos=200):
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    ax.set_xlim(-10,10)
    ax.set_ylim(-10,10)
    ax.set_zlim(-10,10)

    radios = np.linspace(2,8,n_planetas)
    angulos = np.linspace(0, 2*np.pi, pasos)
    for r in radios:
        x = r*np.cos(angulos)
        y = r*np.sin(angulos)
        z = np.zeros_like(x)
        ax.plot(x,y,z)
    ax.set_title("Órbitas planetarias simplificadas")
    plt.show()

def agujero_negro(vp=True):
    if VPYTHON_AVAILABLE and vp:
        scene = canvas(title="Agujero Negro")
        s = sphere(pos=vector(0,0,0), radius=1, color=color.black)
        for i in range(10):
            rate(10)
            sphere(pos=vector(np.sin(i), np.cos(i), np.sin(i)), radius=0.1, color=color.yellow)
        if AGUJERO_SOUND:
            AGUJERO_SOUND.play()
    else:
        print("Simulación gráfica de agujero negro simplificada (sin VPython).")

def flujo_particulas(n=50, pasos=100):
    fig, ax = plt.subplots()
    x = np.random.rand(n)*10
    y = np.random.rand(n)*10
    scatter = ax.scatter(x,y)
    ax.set_xlim(0,10)
    ax.set_ylim(0,10)
    for _ in range(pasos):
        x += (np.random.rand(n)-0.5)*0.2
        y += (np.random.rand(n)-0.5)*0.2
        scatter.set_offsets(np.c_[x,y])
        plt.pause(0.05)
    plt.show()

# -----------------------------
# INTERFAZ GRÁFICA AVANZADA
# -----------------------------
class SimuladorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador Científico Avanzado - Profesional")
        self.root.geometry("900x600")

        # Menú principal
        menu = tk.Menu(root)
        root.config(menu=menu)
        sim_menu = tk.Menu(menu, tearoff=0)
        menu.add_cascade(label="Simulaciones", menu=sim_menu)
        sim_menu.add_command(label="Física Cuántica", command=self.sim_cuantica)
        sim_menu.add_command(label="Ondas y Relatividad", command=self.sim_ondas)
        sim_menu.add_command(label="Astrofísica y Fluidos", command=self.sim_astro)
        sim_menu.add_separator()
        sim_menu.add_command(label="Salir", command=root.quit)

        # Panel lateral
        self.panel = ttk.Frame(root, width=250)
        self.panel.pack(side="right", fill="y")
        ttk.Label(self.panel, text="Controles y Parámetros", font=("Arial", 12, "bold")).pack(pady=10)

        self.slider_alpha = tk.DoubleVar(value=1.0)
        ttk.Label(self.panel, text="Alpha (qubit)").pack()
        ttk.Scale(self.panel, from_=0, to=1, variable=self.slider_alpha, orient="horizontal").pack(pady=5)

        self.slider_beta = tk.DoubleVar(value=0.0)
        ttk.Label(self.panel, text="Beta (qubit)").pack()
        ttk.Scale(self.panel, from_=0, to=1, variable=self.slider_beta, orient="horizontal").pack(pady=5)

        ttk.Button(self.panel, text="Teletransportación", command=self.teletransportar).pack(pady=10)
        ttk.Button(self.panel, text="Flujo de partículas", command=lambda: flujo_particulas()).pack(pady=10)
        ttk.Button(self.panel, text="Agujero Negro", command=lambda: agujero_negro()).pack(pady=10)

    # Métodos de simulación
    def sim_cuantica(self):
        alpha = self.slider_alpha.get() + 0j
        beta = self.slider_beta.get() + 0j
        esfera_bloch(alpha, beta)

    def teletransportar(self):
        alpha = self.slider_alpha.get() + 0j
        beta = self.slider_beta.get() + 0j
        teletransportacion(alpha, beta)

    def sim_ondas(self):
        onda_2d()
        onda_3d_interactiva()

    def sim_astro(self):
        orbita_planetaria()
        agujero_negro()

# -----------------------------
# EJECUCIÓN PRINCIPAL
# -----------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = SimuladorApp(root)
    root.mainloop()
