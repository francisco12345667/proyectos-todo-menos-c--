import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from matplotlib.widgets import Button, Slider
from matplotlib.animation import FuncAnimation
import tkinter as tk
from tkinter import ttk
import pygame

# =========================
# Inicializar sonido interno
# =========================
pygame.init()
pygame.mixer.init()

def beep(frequency=440, duration_ms=150, volume=0.2):
    sr = 44100
    t = np.linspace(0, duration_ms/1000, int(sr*duration_ms/1000), False)
    wave = np.sin(frequency*2*np.pi*t)*32767
    sound_array = np.array(wave, dtype=np.int16)
    sound = pygame.sndarray.make_sound(sound_array)
    sound.set_volume(volume)
    sound.play()

# =========================
# Variables globales
# =========================
paused = False
theta = np.pi/4
phi = np.pi/4
wave_speed = 0.1
fluid_speed = 0.05
bh_mass = 1.0
time_factor = 1.0  # dilatación temporal

# =========================
# Funciones de control
# =========================
def toggle_pause(event):
    global paused
    paused = not paused

# =========================
# ---------------------- CUÁNTICA ----------------------
# =========================
def collapse_qubit():
    global theta, phi
    theta = np.random.uniform(0, np.pi)
    phi = np.random.uniform(0, 2*np.pi)
    beep(frequency=600)
    update_qubit()

def update_qubit():
    qubit_point.set_data([np.sin(phi)*np.cos(theta)], [np.sin(phi)*np.sin(theta)])
    qubit_point.set_3d_properties([np.cos(phi)])
    fig.canvas.draw_idle()

def teleport_qubit_step(step):
    global theta, phi
    # Simulación simplificada paso a paso
    if step == 0:
        beep(500)
        theta, phi = np.pi/6, np.pi/3
    elif step == 1:
        beep(550)
        theta, phi = np.pi/3, np.pi/2
    elif step == 2:
        beep(600)
        theta, phi = np.pi/2, np.pi
    update_qubit()

def start_quantum():
    global fig, ax, qubit_point
    fig = plt.figure("Cuántica - Esfera de Bloch")
    ax = fig.add_subplot(111, projection='3d')
    ax.set_xlim([-1,1]); ax.set_ylim([-1,1]); ax.set_zlim([-1,1])
    ax.set_xlabel('X'); ax.set_ylabel('Y'); ax.set_zlabel('Z')
    ax.set_title('Esfera de Bloch - Teletransportación de Qubits')
    # Esfera de Bloch con gradiente de color
    u, v = np.mgrid[0:2*np.pi:100j, 0:np.pi:50j]
    x = np.cos(u)*np.sin(v)
    y = np.sin(u)*np.sin(v)
    z = np.cos(v)
    ax.plot_surface(x, y, z, facecolors=plt.cm.plasma((z+1)/2), alpha=0.5)
    # Qubit
    global qubit_point
    qubit_point, = ax.plot([np.sin(phi)*np.cos(theta)],
                           [np.sin(phi)*np.sin(theta)],
                           [np.cos(phi)], 'ro', markersize=12)
    # Botones
    axpause = plt.axes([0.7, 0.05, 0.1, 0.075])
    bpause = Button(axpause, 'Pausar/Resumir')
    bpause.on_clicked(toggle_pause)
    axcollapse = plt.axes([0.81, 0.05, 0.1, 0.075])
    bcollapse = Button(axcollapse, 'Colapsar')
    bcollapse.on_clicked(lambda event: collapse_qubit())
    axtele = plt.axes([0.59, 0.05, 0.1, 0.075])
    btele = Button(axtele, 'Teleportar')
    step_counter = {'step':0}
    def tele(event):
        teleport_qubit_step(step_counter['step'])
        step_counter['step'] = (step_counter['step']+1)%3
    btele.on_clicked(tele)
    # Sliders
    axtheta = plt.axes([0.1, 0.02, 0.3, 0.02])
    stheta = Slider(axtheta, 'Theta', 0, np.pi, valinit=theta)
    axphi = plt.axes([0.5, 0.02, 0.15, 0.02])
    sphi = Slider(axphi, 'Phi', 0, 2*np.pi, valinit=phi)
    def slider_update(val):
        global theta, phi
        theta = stheta.val
        phi = sphi.val
        update_qubit()
    stheta.on_changed(slider_update)
    sphi.on_changed(slider_update)
    ani = FuncAnimation(fig, lambda f: update_qubit() if not paused else None, interval=50)
    plt.show()

# =========================
# ---------------------- ONDAS/RELATIVIDAD ----------------------
# =========================
def update_wave(frame):
    global wave_speed, time_factor
    z_wave = np.sin(X_wave + frame*wave_speed*time_factor) * np.cos(Y_wave + frame*wave_speed*time_factor)
    ax_wave.clear()
    ax_wave.plot_surface(X_wave, Y_wave, z_wave, cmap='viridis', alpha=0.7, edgecolor='k')
    ax_wave.set_zlim([-1,1])
    ax_wave.set_title("Ondas Electromagnéticas - Efectos Relativistas")
    ax_wave.set_xlabel('X'); ax_wave.set_ylabel('Y'); ax_wave.set_zlabel('Z')

def start_waves():
    global fig_wave, ax_wave, X_wave, Y_wave
    fig_wave = plt.figure("Ondas Electromagnéticas")
    ax_wave = fig_wave.add_subplot(111, projection='3d')
    X_wave = np.linspace(-2,2,50)
    Y_wave = np.linspace(-2,2,50)
    X_wave, Y_wave = np.meshgrid(X_wave,Y_wave)
    ani_wave = FuncAnimation(fig_wave, update_wave, interval=50)
    plt.show()

# =========================
# ---------------------- ASTROFÍSICA/FLUIDOS ----------------------
# =========================
def update_blackhole(frame):
    global fluid_speed, bh_mass, time_factor
    ax_bh.clear()
    # Agujero negro con luz simulada
    u, v = np.mgrid[0:2*np.pi:50j, 0:np.pi:25j]
    x = bh_mass*np.sin(v)*np.cos(u)
    y = bh_mass*np.sin(v)*np.sin(u)
    z = bh_mass*np.cos(v)
    ax_bh.plot_surface(x, y, z, color='black', alpha=0.8)
    # Estrella con órbita elíptica
    angle = frame*fluid_speed*time_factor
    x_star = 3*np.cos(angle)
    y_star = 2*np.sin(angle)
    z_star = np.sin(angle/2)*0.5
    ax_bh.scatter(x_star, y_star, z_star, color='yellow', s=70)
    # Flujos de partículas
    for i in range(10):
        x_f = 2*np.cos(angle + i*0.5)
        y_f = 2*np.sin(angle + i*0.3)
        z_f = np.sin(angle + i*0.2)
        ax_bh.scatter(x_f, y_f, z_f, color='cyan', s=25)
    ax_bh.set_title("Agujero Negro, Estrella y Flujos de Fluidos")
    ax_bh.set_xlim([-5,5]); ax_bh.set_ylim([-5,5]); ax_bh.set_zlim([-5,5])
    ax_bh.set_xlabel('X'); ax_bh.set_ylabel('Y'); ax_bh.set_zlabel('Z')

def start_blackhole():
    global fig_bh, ax_bh
    fig_bh = plt.figure("Astrofísica y Fluidos")
    ax_bh = fig_bh.add_subplot(111, projection='3d')
    ani_bh = FuncAnimation(fig_bh, update_blackhole, interval=50)
    plt.show()

# =========================
# Interfaz principal Tkinter
# =========================
root = tk.Tk()
root.title("Simulador Científico Avanzado - ULTRA REALISTA")
ttk.Button(root, text="Simulación Cuántica", command=start_quantum).pack(padx=10, pady=10)
ttk.Button(root, text="Ondas Electromagnéticas", command=start_waves).pack(padx=10, pady=10)
ttk.Button(root, text="Astrofísica y Fluidos", command=start_blackhole).pack(padx=10, pady=10)
ttk.Label(root, text="Animaciones interactivas, explicaciones en español.\nColapsos cuánticos, teletransportación, relatividad y agujeros negros con partículas.").pack(padx=10, pady=20)
root.mainloop()
pygame.quit()
