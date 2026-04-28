import pygame
import pygame_gui
from pygame.locals import *
import sys
import math
import threading

import numpy as np
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.widgets import Slider, Button, RadioButtons, CheckButtons
import csv

# ----- CONSTANTES Y CONFIGURACIÓN -----
WIDTH, HEIGHT = 900, 600
FPS = 60
MARGIN = 20
FONT_NAME = 'freesansbold.ttf'

UI_BG = (30, 30, 30)
UI_ACCENT = (0, 150, 255)
UI_TEXT = (220, 220, 220)

# ----- FUNCIONES AUXILIARES -----
def crear_boton(manager, texto, pos, size=(200, 50)):
    boton = pygame_gui.elements.UIButton(relative_rect=pygame.Rect(pos, size),
                                         text=texto,
                                         manager=manager,
                                         object_id="#boton")
    return boton

def crear_label(manager, texto, pos, size):
    label = pygame_gui.elements.UILabel(relative_rect=pygame.Rect(pos, size),
                                       text=texto,
                                       manager=manager,
                                       object_id="#label")
    return label

def crear_input(manager, pos, texto, ancho=100):
    input_text = pygame_gui.elements.UITextEntryLine(relative_rect=pygame.Rect(pos, (ancho, 30)),
                                                    manager=manager,
                                                    object_id="#input")
    input_text.set_text(texto)
    return input_text

# ----- CLASE BASE SIMULADOR -----
class SimuladorBase:
    def __init__(self, app):
        self.app = app
        self.manager = app.manager
        self.ui_elements = []
        self.active = True
        self.title = "Simulación física"
        self.error = None
        self.info_text = ""
    def init_ui(self):
        pass
    def manejar_eventos(self, event):
        pass
    def actualizar(self, dt):
        pass
    def dibujar(self):
        pass
    def limpiar_ui(self):
        for elem in self.ui_elements:
            elem.kill()
        self.ui_elements.clear()
    def mostrar_info(self):
        if self.error:
            fuente = pygame.font.SysFont(FONT_NAME, 22)
            self.app.screen.blit(fuente.render(f"Error: {self.error}", True, (255, 100, 100)), (MARGIN, HEIGHT - 60))
        if self.info_text:
            fuente = pygame.font.SysFont(FONT_NAME, 20)
            y = HEIGHT - 100
            for linea in self.info_text.split('\n'):
                self.app.screen.blit(fuente.render(linea, True, UI_TEXT), (MARGIN, y))
                y += 22
    def cerrar(self):
        self.limpiar_ui()
        self.active = False

# ----- SIMULADOR CUÁNTICO CON MATPLOTLIB -----
class SimuladorCuanticoMatplotlib(SimuladorBase):
    """
    Simulador cuántico relativista y no relativista 1D usando matplotlib animado con widgets.
    Implementa evolución de Klein-Gordon y Schrödinger, colapso y interferencia.
    """
    def __init__(self, app):
        super().__init__(app)
        self.title = "🔬 Física Moderna: Simulación Cuántica 1D (matplotlib)"
        # Parámetros base
        self.L = 20.0
        self.N = 500
        self.dx = self.L / self.N
        self.x = np.linspace(-self.L/2, self.L/2, self.N)
        self.dt = 0.01
        self.c = 1
        self.t_total = 0
        self.paused = False
        self.modo_rel = True
        self.colapso = False
        self.interferencia = False
        self.k0 = 3.0
        self.sigma = 1.0
        self.m = 1.0
        self.phi = self.onda_inicial(self.k0, self.sigma)
        self.phi_old = self.phi.copy()
        self.psi = self.onda_inicial(self.k0, self.sigma) + 1j * np.zeros_like(self.x)
        self.fig = None
        self.ax = None
        self.line_real = None
        self.line_imag = None
        self.line_prob = None
        self.info = None
        self.ani = None
        self.thread = None

    def onda_inicial(self, k0, sigma, desplazamiento=0):
        return np.exp(-(self.x + desplazamiento)**2 / (2 * sigma**2)) * np.cos(k0 * self.x)

    def energia_kg(self, phi, phi_old):
        pi = (phi - phi_old)/self.dt
        kinetic = 0.5 * np.sum((np.gradient(phi, self.dx))**2)
        mass = 0.5 * self.m**2 * np.sum(phi**2)
        time = 0.5 * np.sum(pi**2)
        return self.dx * (kinetic + mass + time)

    def energia_sch(self, psi):
        dpsi_dx = np.gradient(psi, self.dx)
        return self.dx * np.sum(np.abs(dpsi_dx)**2 + self.m**2 * np.abs(psi)**2)

    def paso_kg(self, phi, phi_old):
        lap = (np.roll(phi, -1) - 2*phi + np.roll(phi, 1)) / self.dx**2
        return 2*phi - phi_old + self.dt**2 * (lap - self.m**2 * phi)

    def paso_sch(self, psi):
        lap = (np.roll(psi, -1) - 2*psi + np.roll(psi, 1)) / self.dx**2
        return psi - 1j * self.dt * (-0.5 * lap + 0.5 * self.m**2 * psi)

    def run_matplotlib(self):
        # Abrir ventana matplotlib con controles
        self.fig, self.ax = plt.subplots(figsize=(10, 6))
        plt.subplots_adjust(left=0.15, bottom=0.35)
        self.ax.set_xlim(-self.L/2, self.L/2)
        self.ax.set_ylim(-1.5, 1.5)
        self.ax.set_title(self.title)
        self.ax.grid()

        self.line_real, = self.ax.plot([], [], label="Parte real")
        self.line_imag, = self.ax.plot([], [], label="Parte imaginaria")
        self.line_prob, = self.ax.plot([], [], label="Densidad φ² / |ψ|²", alpha=0.6, color="magenta")
        self.ax.legend(loc="upper right")
        self.info = self.ax.text(0.02, 0.95, '', transform=self.ax.transAxes, fontsize=10,
                                verticalalignment='top', bbox=dict(facecolor='white', alpha=0.8))

        # Sliders
        ax_k0 = plt.axes([0.25, 0.25, 0.65, 0.03])
        ax_sigma = plt.axes([0.25, 0.21, 0.65, 0.03])
        ax_mass = plt.axes([0.25, 0.17, 0.65, 0.03])
        self.s_k0 = Slider(ax_k0, 'k₀', 0.5, 10.0, valinit=self.k0)
        self.s_sigma = Slider(ax_sigma, 'σ', 0.1, 5.0, valinit=self.sigma)
        self.s_mass = Slider(ax_mass, 'masa m', 0.1, 5.0, valinit=self.m)

        self.s_k0.on_changed(self.update_params)
        self.s_sigma.on_changed(self.update_params)
        self.s_mass.on_changed(self.update_params)

        # Botones
        axpause = plt.axes([0.15, 0.05, 0.2, 0.05])
        self.bpause = Button(axpause, 'Pausar / Reanudar')
        axexp = plt.axes([0.65, 0.05, 0.25, 0.05])
        self.bexport = Button(axexp, 'Exportar Estado')

        self.bpause.on_clicked(self.toggle)
        self.bexport.on_clicked(self.exportar)

        # Radios
        ax_mode = plt.axes([0.01, 0.65, 0.13, 0.25])
        self.radio = RadioButtons(ax_mode, ('Klein-Gordon', 'Schrödinger'))
        self.radio.on_clicked(self.change_mode)

        # Checks
        ax_checks = plt.axes([0.01, 0.5, 0.13, 0.1])
        self.checks = CheckButtons(ax_checks, ['Colapso', 'Interferencia'], [False, False])
        self.checks.on_clicked(self.toggle_check)

        self.paused = False
        self.t_total = 0

        # Inicializar estado
        self.phi = self.onda_inicial(self.k0, self.sigma)
        self.phi_old = self.phi.copy()
        self.psi = self.onda_inicial(self.k0, self.sigma) + 1j * np.zeros_like(self.x)

        self.ani = FuncAnimation(self.fig, self.animate, interval=30, blit=True)
        plt.show()
        # Al cerrar matplotlib, vuelve el control a pygame
        self.active = False

    def init_ui(self):
        # Lanzar matplotlib en hilo para no bloquear pygame
        self.thread = threading.Thread(target=self.run_matplotlib)
        self.thread.daemon = True
        self.thread.start()

    def update_params(self, val):
        self.m = self.s_mass.val
        self.k0 = self.s_k0.val
        self.sigma = self.s_sigma.val
        self.phi = self.onda_inicial(self.k0, self.sigma)
        self.phi_old = self.phi.copy()
        self.psi = self.onda_inicial(self.k0, self.sigma) + 1j * np.zeros_like(self.x)

    def toggle(self, event):
        self.paused = not self.paused

    def change_mode(self, label):
        self.modo_rel = (label == 'Klein-Gordon')
        self.update_params(None)

    def exportar(self, event):
        filename = f"estado_t{int(self.t_total*100)}.csv"
        data = np.vstack([self.x, self.phi if self.modo_rel else np.real(self.psi)]).T
        with open(filename, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["x", "phi"])
            writer.writerows(data)
        print(f"Exportado: {filename}")

    def toggle_check(self, label):
        if label == 'Colapso':
            self.colapso = not self.colapso
        elif label == 'Interferencia':
            self.interferencia = not self.interferencia
        self.update_params(None)

    def animate(self, frame):
        if not self.paused:
            if self.modo_rel:
                if self.colapso and self.t_total > 3:
                    self.phi *= np.exp(-100 * (self.x - 0)**2)  # colapso simulado
                if self.interferencia:
                    self.phi = self.onda_inicial(self.k0, self.sigma, desplazamiento=5) + self.onda_inicial(-self.k0, self.sigma, desplazamiento=-5)
                    self.phi_old = self.phi.copy()
                phi_new = self.paso_kg(self.phi, self.phi_old)
                self.phi_old, self.phi = self.phi, phi_new
                real = self.phi
                imag = np.zeros_like(self.phi)
                prob = self.phi**2
                energia = self.energia_kg(self.phi, self.phi_old)
                v_g = self.k0 / np.sqrt(self.k0**2 + self.m**2)
            else:
                if self.interferencia:
                    self.psi = (self.onda_inicial(self.k0, self.sigma, 5) + 1j * self.onda_inicial(-self.k0, self.sigma, -5)).astype(np.complex128)
                self.psi = self.paso_sch(self.psi)
                real = np.real(self.psi)
                imag = np.imag(self.psi)
                prob = np.abs(self.psi)**2
                energia = self.energia_sch(self.psi)
                v_g = self.k0 / self.m
            self.t_total += self.dt

            self.line_real.set_data(self.x, real)
            self.line_imag.set_data(self.x, imag)
            self.line_prob.set_data(self.x, prob)
            self.info.set_text(f"""t = {self.t_total:.2f} s
m = {self.m:.2f}
k₀ = {self.k0:.2f}
Energía ≈ {energia:.2f}
Vel. grupo ≈ {v_g:.2f} c""")

            return self.line_real, self.line_imag, self.line_prob, self.info
        else:
            return self.line_real, self.line_imag, self.line_prob, self.info

    def manejar_eventos(self, event):
        # No maneja eventos pygame (todo es matplotlib)
        pass

    def actualizar(self, dt):
        # Actualización ocurre en matplotlib
        if not self.active:
            # Cierra el simulador cuando matplotlib se cierra
            self.cerrar()

    def dibujar(self):
        # Dibujar en pygame solo título
        self.app.screen.fill(UI_BG)
        fuente = pygame.font.SysFont(FONT_NAME, 26)
        self.app.screen.blit(fuente.render(self.title, True, UI_ACCENT), (MARGIN, MARGIN))
        self.mostrar_info()

    def cerrar(self):
        self.active = False
        if self.thread and self.thread.is_alive():
            # No podemos forzar cerrar matplotlib, pero marcamos inactivo
            pass
        self.limpiar_ui()


# ----- MENÚ PRINCIPAL Y APP -----
class PhysicsApp:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Emulador Profesional de Física")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.manager = pygame_gui.UIManager((WIDTH, HEIGHT))

        self.estado_actual = "menu"
        self.simulador_actual = None

        self.init_menu()

    def init_menu(self):
        self.manager.clear_and_reset()
        self.screen.fill(UI_BG)
        self.botones_menu = []

        titulo = crear_label(self.manager, "Emulador Profesional de Física", (WIDTH//2 - 180, 20), (360, 50))
        self.botones_menu.append(titulo)

        opciones = [
            ("Simulador Cuántico 1D (Matplotlib)", "simulador_cuantico"),
            ("Salir", "salir")
        ]
        y = 100
        for texto, estado in opciones:
            btn = crear_boton(self.manager, texto, (WIDTH//2 - 120, y))
            btn.estado_destino = estado
            self.botones_menu.append(btn)
            y += 70

    def cambiar_estado(self, nuevo_estado):
        if self.simulador_actual:
            self.simulador_actual.cerrar()
            self.simulador_actual = None

        if nuevo_estado == "menu":
            self.estado_actual = "menu"
            self.init_menu()
        elif nuevo_estado == "simulador_cuantico":
            self.estado_actual = "simulador_cuantico"
            self.simulador_actual = SimuladorCuanticoMatplotlib(self)
            self.simulador_actual.init_ui()
        elif nuevo_estado == "salir":
            pygame.quit()
            sys.exit()
        else:
            self.estado_actual = "menu"
            self.init_menu()

    def manejar_eventos(self):
        for event in pygame.event.get():
            if event.type == QUIT:
                self.cambiar_estado("salir")
            if event.type == pygame.USEREVENT:
                if event.user_type == pygame_gui.UI_BUTTON_PRESSED:
                    boton = event.ui_element
                    if hasattr(boton, "estado_destino"):
                        self.cambiar_estado(boton.estado_destino)

            if self.estado_actual == "menu":
                self.manager.process_events(event)
            elif self.simulador_actual and self.simulador_actual.active:
                self.simulador_actual.manejar_eventos(event)

    def actualizar(self, dt):
        if self.estado_actual == "menu":
            self.manager.update(dt)
        elif self.simulador_actual and self.simulador_actual.active:
            self.simulador_actual.actualizar(dt)
        else:
            # Si simulador no activo, volver a menú
            if self.estado_actual != "menu":
                self.cambiar_estado("menu")

    def dibujar(self):
        if self.estado_actual == "menu":
            self.screen.fill(UI_BG)
            self.manager.draw_ui(self.screen)
        elif self.simulador_actual and self.simulador_actual.active:
            self.simulador_actual.dibujar()
        pygame.display.flip()

    def correr(self):
        while True:
            dt = self.clock.tick(FPS)/1000
            self.manejar_eventos()
            self.actualizar(dt)
            self.dibujar()


if __name__ == "__main__":
    app = PhysicsApp()
    app.correr()
