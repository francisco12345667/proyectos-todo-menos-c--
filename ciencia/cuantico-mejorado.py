import sys
import numpy as np
import json
import csv
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QSlider, QCheckBox, QRadioButton, QFileDialog,
    QGroupBox, QGridLayout, QButtonGroup, QTabWidget, QMessageBox, QTextEdit,
    QScrollArea
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure

# === UTILIDADES FÍSICAS === #

def state_to_bloch_angles(psi):
    if np.abs(psi[0]) < 1e-10:
        theta = np.pi
        phi = 0
    else:
        theta = 2 * np.arccos(np.clip(np.abs(psi[0]),0,1))
        phase = np.angle(psi[1]) - np.angle(psi[0])
        phi = (phase + 2*np.pi) % (2*np.pi)
    return theta, phi

def pauli_x():
    return np.array([[0,1],[1,0]], dtype=complex)

def pauli_z():
    return np.array([[1,0],[0,-1]], dtype=complex)

# === CANVAS ESFERA DE BLOCH === #

class BlochSphereCanvas(FigureCanvas):
    def __init__(self, parent=None):
        fig = Figure(figsize=(5,5))
        super().__init__(fig)
        self.setParent(parent)
        self.ax = fig.add_subplot(111, projection='3d')
        self.ax.set_box_aspect([1,1,1])
        self.ax.axis('off')
        self.draw_sphere()

    def draw_sphere(self):
        self.ax.cla()
        u, v = np.mgrid[0:2*np.pi:50j, 0:np.pi:25j]
        x = np.cos(u)*np.sin(v)
        y = np.sin(u)*np.sin(v)
        z = np.cos(v)
        self.ax.plot_surface(x, y, z, color='lightblue', alpha=0.3, edgecolor='k')
        self.ax.quiver(0,0,0,1,0,0,color='r', length=1.0, normalize=True)
        self.ax.quiver(0,0,0,0,1,0,color='g', length=1.0, normalize=True)
        self.ax.quiver(0,0,0,0,0,1,color='b', length=1.0, normalize=True)
        self.ax.text(1.1,0,0,"X", color='r', fontsize=10)
        self.ax.text(0,1.1,0,"Y", color='g', fontsize=10)
        self.ax.text(0,0,1.1,"Z", color='b', fontsize=10)
        self.draw()

    def plot_state_vector(self, theta, phi):
        self.draw_sphere()
        x = np.sin(theta) * np.cos(phi)
        y = np.sin(theta) * np.sin(phi)
        z = np.cos(theta)
        self.ax.quiver(0,0,0,x,y,z, color='k', length=1.0, arrow_length_ratio=0.1)
        self.draw()

# === WIDGET CONTROL BÁSICO QUBIT === #

class QuantumControlWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_psi = np.array([1+0j, 0+0j])  # Estado |0>
        self.initUI()

    def initUI(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        self.bloch_canvas = BlochSphereCanvas(self)
        layout.addWidget(self.bloch_canvas)

        btn_layout = QHBoxLayout()
        btn_x = QPushButton("Pauli X")
        btn_x.setToolTip("Aplica la puerta Pauli X (NOT) al qubit")
        btn_x.clicked.connect(self.apply_pauli_x)
        btn_layout.addWidget(btn_x)

        btn_z = QPushButton("Pauli Z")
        btn_z.setToolTip("Aplica la puerta Pauli Z al qubit")
        btn_z.clicked.connect(self.apply_pauli_z)
        btn_layout.addWidget(btn_z)

        btn_collapse = QPushButton("Colapsar (medición)")
        btn_collapse.setToolTip("Realiza una medición proyectiva, colapsando el estado")
        btn_collapse.clicked.connect(self.collapse_state)
        btn_layout.addWidget(btn_collapse)

        layout.addLayout(btn_layout)

        self.lbl_state = QLabel(f"Estado: [{self.current_psi[0]:.2f}, {self.current_psi[1]:.2f}]")
        self.lbl_state.setFont(QFont("Consolas", 11))
        layout.addWidget(self.lbl_state)

        theta, phi = state_to_bloch_angles(self.current_psi)
        self.bloch_canvas.plot_state_vector(theta, phi)

    def apply_pauli_x(self):
        X = pauli_x()
        self.current_psi = X @ self.current_psi
        self.update_display()

    def apply_pauli_z(self):
        Z = pauli_z()
        self.current_psi = Z @ self.current_psi
        self.update_display()

    def collapse_state(self):
        p0 = np.abs(self.current_psi[0])**2
        p1 = np.abs(self.current_psi[1])**2
        outcome = np.random.choice([0,1], p=[p0,p1])
        self.current_psi = np.array([1+0j, 0+0j]) if outcome==0 else np.array([0+0j, 1+0j])
        self.update_display()

    def update_display(self):
        self.lbl_state.setText(f"Estado: [{self.current_psi[0]:.2f}, {self.current_psi[1]:.2f}]")
        theta, phi = state_to_bloch_angles(self.current_psi)
        self.bloch_canvas.plot_state_vector(theta, phi)

# === WIDGET SIMULADOR ONDA === #

class QuantumWaveSim(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        # Parámetros físicos y discretización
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

        # Parámetros ajustables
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

        # Gráfica matplotlib
        self.fig = Figure(figsize=(10,6))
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
        self.info = self.ax.text(0.02, 0.95, '', transform=self.ax.transAxes,
                                 fontsize=10, verticalalignment='top',
                                 bbox=dict(facecolor='white', alpha=0.8))

        layout.addWidget(self.canvas)

        # Controles
        controls = QGridLayout()

        # Sliders k0, sigma, masa
        controls.addWidget(QLabel("k₀"), 0, 0)
        self.s_k0 = QSlider(Qt.Horizontal)
        self.s_k0.setMinimum(5)
        self.s_k0.setMaximum(100)
        self.s_k0.setValue(int(self.k0*10))
        self.s_k0.setToolTip("Número de onda inicial k₀")
        self.s_k0.valueChanged.connect(self.slider_changed)
        controls.addWidget(self.s_k0, 0, 1)

        controls.addWidget(QLabel("σ"), 1, 0)
        self.s_sigma = QSlider(Qt.Horizontal)
        self.s_sigma.setMinimum(1)
        self.s_sigma.setMaximum(50)
        self.s_sigma.setValue(int(self.sigma*10))
        self.s_sigma.setToolTip("Ancho de la onda sigma")
        self.s_sigma.valueChanged.connect(self.slider_changed)
        controls.addWidget(self.s_sigma, 1, 1)

        controls.addWidget(QLabel("masa m"), 2, 0)
        self.s_mass = QSlider(Qt.Horizontal)
        self.s_mass.setMinimum(1)
        self.s_mass.setMaximum(50)
        self.s_mass.setValue(int(self.m*10))
        self.s_mass.setToolTip("Masa del campo")
        self.s_mass.valueChanged.connect(self.slider_changed)
        controls.addWidget(self.s_mass, 2, 1)

        # Botones pausa y exportar
        self.btn_pause = QPushButton("Pausar")
        self.btn_pause.setToolTip("Pausa / Reanuda la simulación")
        self.btn_pause.clicked.connect(self.toggle_pause)
        controls.addWidget(self.btn_pause, 3, 0)

        self.btn_export = QPushButton("Exportar Estado CSV")
        self.btn_export.setToolTip("Exporta el estado actual a un archivo CSV")
        self.btn_export.clicked.connect(self.export_state)
        controls.addWidget(self.btn_export, 3, 1)

        # Modo Klein-Gordon / Schrödinger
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

        # Efectos: colapso, interferencia
        self.chk_colapso = QCheckBox("Colapso")
        self.chk_colapso.stateChanged.connect(self.toggle_colapso)
        self.chk_colapso.setToolTip("Simula colapso de función de onda")

        self.chk_interf = QCheckBox("Interferencia")
        self.chk_interf.stateChanged.connect(self.toggle_interferencia)
        self.chk_interf.setToolTip("Simula interferencia entre ondas")

        effect_group = QGroupBox("Efectos")
        effect_layout = QVBoxLayout()
        effect_layout.addWidget(self.chk_colapso)
        effect_layout.addWidget(self.chk_interf)
        effect_group.setLayout(effect_layout)
        controls.addWidget(effect_group, 3, 2)

        # Módulo educativo (textos)
        edu_group = QGroupBox("Módulo Educativo")
        edu_layout = QVBoxLayout()
        self.edu_text = QTextEdit()
        self.edu_text.setReadOnly(True)
        self.edu_text.setMinimumHeight(150)
        self.edu_text.setFont(QFont("Arial", 10))
        edu_layout.addWidget(self.edu_text)

        # Botones para explicar conceptos
        btns_edu = QHBoxLayout()
        btn_super = QPushButton("Superposición")
        btn_super.clicked.connect(lambda: self.show_explanation("superposicion"))
        btn_collapse = QPushButton("Colapso")
        btn_collapse.clicked.connect(lambda: self.show_explanation("colapso"))
        btn_interf = QPushButton("Interferencia")
        btn_interf.clicked.connect(lambda: self.show_explanation("interferencia"))
        btn_meas = QPushButton("Medición")
        btn_meas.clicked.connect(lambda: self.show_explanation("medicion"))
        btns_edu.addWidget(btn_super)
        btns_edu.addWidget(btn_collapse)
        btns_edu.addWidget(btn_interf)
        btns_edu.addWidget(btn_meas)
        edu_layout.addLayout(btns_edu)
        edu_group.setLayout(edu_layout)
        controls.addWidget(edu_group, 4, 0, 1, 3)

        # Guardar / cargar configuración
        self.btn_save_config = QPushButton("Guardar Configuración")
        self.btn_save_config.setToolTip("Guarda parámetros y estado en JSON")
        self.btn_save_config.clicked.connect(self.save_configuration)
        controls.addWidget(self.btn_save_config, 5, 0)

        self.btn_load_config = QPushButton("Cargar Configuración")
        self.btn_load_config.setToolTip("Carga configuración guardada")
        self.btn_load_config.clicked.connect(self.load_configuration)
        controls.addWidget(self.btn_load_config, 5, 1)

        # Generar informe PDF
        self.btn_pdf_report = QPushButton("Generar Informe PDF")
        self.btn_pdf_report.setToolTip("Genera un informe científico en PDF")
        self.btn_pdf_report.clicked.connect(self.generate_pdf_report)
        controls.addWidget(self.btn_pdf_report, 5, 2)

        layout.addLayout(controls)

    def show_explanation(self, topic):
        explanations = {
            "superposicion": "La superposición es el principio fundamental de la mecánica cuántica en el que un sistema puede existir en múltiples estados simultáneamente.",
            "colapso": "El colapso de la función de onda es el proceso mediante el cual, tras una medición, el sistema cuántico queda en un estado definido.",
            "interferencia": "La interferencia ocurre cuando dos o más ondas se combinan, dando lugar a patrones de refuerzo y cancelación.",
            "medicion": "La medición proyectiva es una interacción que colapsa el estado cuántico y extrae un resultado con probabilidades determinadas por el estado.",
        }
        self.edu_text.setText(explanations.get(topic, "No hay explicación disponible para este tema."))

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
        self.k0 = self.s_k0.value()/10
        self.sigma = self.s_sigma.value()/10
        self.m = self.s_mass.value()/10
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
            QMessageBox.information(self, "Éxito", f"Archivo guardado en:\n{filename}")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo guardar el archivo:\n{e}")

    def save_configuration(self):
        options = QFileDialog.Options()
        filename, _ = QFileDialog.getSaveFileName(self, "Guardar Configuración JSON", "",
                                                  "JSON Files (*.json)", options=options)
        if not filename:
            return
        config = {
            "k0": self.k0,
            "sigma": self.sigma,
            "m": self.m,
            "modo_rel": self.modo_rel,
            "colapso": self.colapso,
            "interferencia": self.interferencia,
            "t_total": self.t_total,
            "phi": self.phi.tolist(),
            "phi_old": self.phi_old.tolist(),
            "psi_real": np.real(self.psi).tolist(),
            "psi_imag": np.imag(self.psi).tolist()
        }
        try:
            with open(filename, "w") as f:
                json.dump(config, f, indent=4)
            QMessageBox.information(self, "Éxito", f"Configuración guardada en:\n{filename}")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo guardar la configuración:\n{e}")

    def load_configuration(self):
        options = QFileDialog.Options()
        filename, _ = QFileDialog.getOpenFileName(self, "Cargar Configuración JSON", "",
                                                  "JSON Files (*.json)", options=options)
        if not filename:
            return
        try:
            with open(filename, "r") as f:
                config = json.load(f)
            self.k0 = config.get("k0", 3.0)
            self.sigma = config.get("sigma", 1.0)
            self.m = config.get("m", 1.0)
            self.modo_rel = config.get("modo_rel", True)
            self.colapso = config.get("colapso", False)
            self.interferencia = config.get("interferencia", False)
            self.t_total = config.get("t_total", 0)
            self.phi = np.array(config.get("phi", self.onda_inicial(self.k0, self.sigma).tolist()))
            self.phi_old = np.array(config.get("phi_old", self.phi.tolist()))
            psi_real = np.array(config.get("psi_real", np.real(self.phi).tolist()))
            psi_imag = np.array(config.get("psi_imag", np.imag(self.phi).tolist()))
            self.psi = psi_real + 1j*psi_imag
            # Actualizar sliders y controles
            self.s_k0.setValue(int(self.k0*10))
            self.s_sigma.setValue(int(self.sigma*10))
            self.s_mass.setValue(int(self.m*10))
            self.radio_rel.setChecked(self.modo_rel)
            self.radio_sch.setChecked(not self.modo_rel)
            self.chk_colapso.setChecked(self.colapso)
            self.chk_interf.setChecked(self.interferencia)
            self.update_plot_initial()
            QMessageBox.information(self, "Éxito", "Configuración cargada correctamente.")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo cargar la configuración:\n{e}")

    def generate_pdf_report(self):
        options = QFileDialog.Options()
        filename, _ = QFileDialog.getSaveFileName(self, "Guardar Informe PDF", "",
                                                  "PDF Files (*.pdf)", options=options)
        if not filename:
            return
        try:
            with PdfPages(filename) as pdf:
                # Página 1: Parámetros y explicación
                fig1 = Figure(figsize=(8.27, 11.69))  # A4
                ax1 = fig1.add_subplot(111)
                ax1.axis('off')
                text = (f"Informe de Simulación Cuántica\n\n"
                        f"Parámetros:\n"
                        f"Modo: {'Klein-Gordon' if self.modo_rel else 'Schrödinger'}\n"
                        f"k₀ = {self.k0:.2f}\n"
                        f"σ = {self.sigma:.2f}\n"
                        f"masa m = {self.m:.2f}\n"
                        f"Colapso: {'Sí' if self.colapso else 'No'}\n"
                        f"Interferencia: {'Sí' if self.interferencia else 'No'}\n"
                        f"Tiempo total: {self.t_total:.2f} s\n\n"
                        "Explicación de conceptos:\n"
                        "- Superposición: Principio fundamental que permite múltiples estados.\n"
                        "- Colapso: Reducción del estado tras medición.\n"
                        "- Interferencia: Patrón de ondas resultante de la suma.\n"
                        "- Medición: Proceso que extrae un resultado cuántico.\n")
                ax1.text(0.05, 0.95, text, fontsize=12, va='top')
                pdf.savefig(fig1)
                plt.close(fig1)

                # Página 2: Gráfica actual
                fig2 = Figure(figsize=(8.27, 11.69))
                ax2 = fig2.add_subplot(111)
                ax2.set_title("Estado Cuántico Actual")
                ax2.plot(self.x, np.real(self.psi) if not self.modo_rel else self.phi, label='Real / φ')
                if not self.modo_rel:
                    ax2.plot(self.x, np.imag(self.psi), label='Imaginario')
                ax2.plot(self.x, (np.abs(self.psi)**2) if not self.modo_rel else self.phi**2,
                         label='Densidad de probabilidad', color='magenta', alpha=0.7)
                ax2.legend()
                ax2.grid()
                pdf.savefig(fig2)
                plt.close(fig2)

            QMessageBox.information(self, "Informe PDF", f"Informe guardado en:\n{filename}")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo generar el PDF:\n{e}")

    def update_plot_initial(self):
        # Actualiza las líneas sin avanzar en tiempo
        real = np.real(self.psi) if not self.modo_rel else self.phi
        imag = np.imag(self.psi) if not self.modo_rel else np.zeros_like(self.phi)
        prob = (np.abs(self.psi)**2) if not self.modo_rel else self.phi**2

        self.line_real.set_data(self.x, real)
        self.line_imag.set_data(self.x, imag)
        self.line_prob.set_data(self.x, prob)

        self.info.set_text(f"t = {self.t_total:.2f} s\nm = {self.m:.2f}\nk₀ = {self.k0:.2f}")
        self.canvas.draw_idle()

    def animate(self):
        if self.paused:
            return

        if self.modo_rel:
            if self.colapso and self.t_total > 3:
                self.phi *= np.exp(-100 * (self.x - 0)**2)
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

# === VENTANA PRINCIPAL CON PESTAÑAS === #

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Plataforma Computacional Cuántica Avanzada")
        self.setMinimumSize(1000, 700)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.tab_qubit = QuantumControlWidget()
        self.tabs.addTab(self.tab_qubit, "Control Qubit")

        self.tab_wave = QuantumWaveSim()
        self.tabs.addTab(self.tab_wave, "Simulación Ondas")

def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
