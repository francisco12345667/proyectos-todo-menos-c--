import sys
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QSlider, QCheckBox, QRadioButton, QFileDialog,
    QGroupBox, QGridLayout, QButtonGroup
)
from PyQt5.QtCore import Qt, QTimer
import csv

class QuantumWaveSim(QWidget):
    """
    Simulador de ondas cuánticas relativista (Klein-Gordon)
    y no relativista (Schrödinger), con controles GUI integrados.
    """
    def __init__(self, parent=None):
        super().__init__(parent)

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

        # Estado inicial
        self.k0 = 3.0
        self.sigma = 1.0
        self.m = 1.0

        self.phi = self.onda_inicial(self.k0, self.sigma)
        self.phi_old = self.phi.copy()
        self.psi = self.onda_inicial(self.k0, self.sigma) + 1j * np.zeros_like(self.x)

        self.initUI()
        self.initTimer()

    def initUI(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        # Figura matplotlib
        self.fig = Figure(figsize=(10, 6))
        self.canvas = FigureCanvas(self.fig)
        self.ax = self.fig.add_subplot(111)
        self.ax.set_xlim(-self.L/2, self.L/2)
        self.ax.set_ylim(-1.5, 1.5)
        self.ax.set_title("Simulador Cuántico Relativista y No Relativista")
        self.ax.grid()

        self.line_real, = self.ax.plot([], [], label="Parte real")
        self.line_imag, = self.ax.plot([], [], label="Parte imaginaria")
        self.line_prob, = self.ax.plot([], [], label="Densidad φ² / |ψ|²", alpha=0.6, color="magenta")
        self.ax.legend(loc="upper right")
        self.info = self.ax.text(0.02, 0.95, '', transform=self.ax.transAxes, fontsize=10,
                                 verticalalignment='top', bbox=dict(facecolor='white', alpha=0.8))

        layout.addWidget(self.canvas)

        # Controles
        controls = QGridLayout()

        # Sliders para k0, sigma, m
        controls.addWidget(QLabel("k₀"), 0, 0)
        self.s_k0 = QSlider(Qt.Horizontal)
        self.s_k0.setMinimum(5)
        self.s_k0.setMaximum(100)
        self.s_k0.setValue(int(self.k0 * 10))
        self.s_k0.valueChanged.connect(self.slider_changed)
        controls.addWidget(self.s_k0, 0, 1)

        controls.addWidget(QLabel("σ"), 1, 0)
        self.s_sigma = QSlider(Qt.Horizontal)
        self.s_sigma.setMinimum(1)
        self.s_sigma.setMaximum(50)
        self.s_sigma.setValue(int(self.sigma * 10))
        self.s_sigma.valueChanged.connect(self.slider_changed)
        controls.addWidget(self.s_sigma, 1, 1)

        controls.addWidget(QLabel("masa m"), 2, 0)
        self.s_mass = QSlider(Qt.Horizontal)
        self.s_mass.setMinimum(1)
        self.s_mass.setMaximum(50)
        self.s_mass.setValue(int(self.m * 10))
        self.s_mass.valueChanged.connect(self.slider_changed)
        controls.addWidget(self.s_mass, 2, 1)

        # Botón Pausa / Reanudar
        self.btn_pause = QPushButton("Pausar")
        self.btn_pause.clicked.connect(self.toggle_pause)
        controls.addWidget(self.btn_pause, 3, 0)

        # Botón Exportar CSV
        self.btn_export = QPushButton("Exportar Estado")
        self.btn_export.clicked.connect(self.export_state)
        controls.addWidget(self.btn_export, 3, 1)

        # Radio Buttons para modo
        self.radio_rel = QRadioButton("Klein-Gordon")
        self.radio_sch = QRadioButton("Schrödinger")
        self.radio_rel.setChecked(True)
        self.radio_rel.toggled.connect(self.change_mode)
        self.radio_sch.toggled.connect(self.change_mode)

        mode_group = QGroupBox("Modo")
        mode_layout = QVBoxLayout()
        mode_layout.addWidget(self.radio_rel)
        mode_layout.addWidget(self.radio_sch)
        mode_group.setLayout(mode_layout)
        controls.addWidget(mode_group, 0, 2, 3, 1)

        # Checkboxes para Colapso e Interferencia
        self.chk_colapso = QCheckBox("Colapso")
        self.chk_colapso.stateChanged.connect(self.toggle_colapso)
        self.chk_interf = QCheckBox("Interferencia")
        self.chk_interf.stateChanged.connect(self.toggle_interferencia)

        effect_group = QGroupBox("Efectos")
        effect_layout = QVBoxLayout()
        effect_layout.addWidget(self.chk_colapso)
        effect_layout.addWidget(self.chk_interf)
        effect_group.setLayout(effect_layout)
        controls.addWidget(effect_group, 3, 2)

        layout.addLayout(controls)

    def initTimer(self):
        self.timer = QTimer()
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.animate)
        self.timer.start()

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

    def slider_changed(self):
        self.k0 = self.s_k0.value() / 10
        self.sigma = self.s_sigma.value() / 10
        self.m = self.s_mass.value() / 10
        self.reset_state()

    def reset_state(self):
        self.phi = self.onda_inicial(self.k0, self.sigma)
        self.phi_old = self.phi.copy()
        self.psi = self.onda_inicial(self.k0, self.sigma) + 1j * np.zeros_like(self.x)
        self.t_total = 0

    def toggle_pause(self):
        self.paused = not self.paused
        self.btn_pause.setText("Reanudar" if self.paused else "Pausar")

    def change_mode(self):
        self.modo_rel = self.radio_rel.isChecked()
        self.reset_state()

    def toggle_colapso(self, state):
        self.colapso = (state == Qt.Checked)

    def toggle_interferencia(self, state):
        self.interferencia = (state == Qt.Checked)

    def export_state(self):
        options = QFileDialog.Options()
        filename, _ = QFileDialog.getSaveFileName(self, "Guardar Estado CSV", "",
                                                  "CSV Files (*.csv)", options=options)
        if not filename:
            return

        data = np.vstack([self.x,
                          self.phi if self.modo_rel else np.real(self.psi)]).T
        try:
            with open(filename, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["x", "phi"])
                writer.writerows(data)
            print(f"Exportado: {filename}")
        except Exception as e:
            print(f"Error exportando archivo: {e}")

    def animate(self):
        if self.paused:
            return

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

        self.canvas.draw_idle()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = QuantumWaveSim()
    win.show()
    sys.exit(app.exec_())
