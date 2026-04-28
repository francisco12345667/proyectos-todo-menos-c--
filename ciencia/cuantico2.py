import sys
import numpy as np
import matplotlib.pyplot as plt
import csv
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from matplotlib.backends.backend_pdf import PdfPages
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QPushButton, QSlider, QLabel, QHBoxLayout, QRadioButton,
    QCheckBox, QFileDialog, QMessageBox,
    QTabWidget, QComboBox, QLineEdit, QGridLayout, QTextEdit
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont

# Qiskit imports
from qiskit import QuantumCircuit, Aer, execute
from qiskit.visualization import plot_bloch_multivector

# --- Módulo educativo ---
class EducationalModule(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout()
        self.setLayout(layout)

        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setFont(QFont("Times New Roman", 12))
        layout.addWidget(self.text_edit)

        self.load_content()

    def load_content(self):
        contenido = """
        <h1>Fundamentos de Mecánica Cuántica</h1>
        <p>La mecánica cuántica describe fenómenos a escala microscópica, tales como:</p>
        <ul>
            <li><b>Superposición:</b> estados que pueden combinarse linealmente.</li>
            <li><b>Entrelazamiento:</b> correlación cuántica entre partículas.</li>
            <li><b>Decoherencia:</b> pérdida de coherencia cuántica debido al entorno.</li>
            <li><b>Colapso de función de onda:</b> proceso de medición que determina un estado.</li>
        </ul>
        <h2>Ecuación de Schrödinger</h2>
        <p>
            $$ i \hbar \\frac{\\partial}{\\partial t} \\Psi(\\mathbf{r}, t) = \\hat{H} \\Psi(\\mathbf{r}, t) $$
        </p>
        <h2>Espacio de Hilbert y Estado Cuántico</h2>
        <p>Los estados cuánticos se representan como vectores en un espacio complejo llamado espacio de Hilbert.</p>
        """
        self.text_edit.setHtml(contenido)

# --- Simulación de ondas relativista y no relativista ---
class QuantumWaveSim(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.L = 20.0
        self.N = 500
        self.dx = self.L / self.N
        self.x = np.linspace(-self.L / 2, self.L / 2, self.N)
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
        self.initUI()
        self.initTimer()

    def onda_inicial(self, k0, sigma, desplazamiento=0):
        return np.exp(-(self.x + desplazamiento) ** 2 / (2 * sigma ** 2)) * np.cos(k0 * self.x)

    def energia_kg(self, phi, phi_old):
        pi = (phi - phi_old) / self.dt
        kinetic = 0.5 * np.sum((np.gradient(phi, self.dx)) ** 2)
        mass = 0.5 * self.m ** 2 * np.sum(phi ** 2)
        time = 0.5 * np.sum(pi ** 2)
        return self.dx * (kinetic + mass + time)

    def energia_sch(self, psi):
        dpsi_dx = np.gradient(psi, self.dx)
        return self.dx * np.sum(np.abs(dpsi_dx) ** 2 + self.m ** 2 * np.abs(psi) ** 2)

    def paso_kg(self, phi, phi_old):
        lap = (np.roll(phi, -1) - 2 * phi + np.roll(phi, 1)) / self.dx ** 2
        return 2 * phi - phi_old + self.dt ** 2 * (lap - self.m ** 2 * phi)

    def paso_sch(self, psi):
        lap = (np.roll(psi, -1) - 2 * psi + np.roll(psi, 1)) / self.dx ** 2
        return psi - 1j * self.dt * (-0.5 * lap + 0.5 * self.m ** 2 * psi)

    def initUI(self):
        layout = QVBoxLayout()
        self.setLayout(layout)
        self.fig, self.ax = plt.subplots(figsize=(10, 6))
        self.canvas = FigureCanvas(self.fig)
        layout.addWidget(self.canvas)
        self.ax.set_xlim(-self.L / 2, self.L / 2)
        self.ax.set_ylim(-1.5, 1.5)
        self.ax.set_title("Simulación Cuántica Ondas (Klein-Gordon / Schrödinger)")
        self.ax.grid()
        self.line_real, = self.ax.plot([], [], label="Parte real")
        self.line_imag, = self.ax.plot([], [], label="Parte imaginaria")
        self.line_prob, = self.ax.plot([], [], label="Densidad φ² / |ψ|²", alpha=0.6, color="magenta")
        self.ax.legend(loc="upper right")
        self.info = self.ax.text(0.02, 0.95, '', transform=self.ax.transAxes, fontsize=10,
                                 verticalalignment='top', bbox=dict(facecolor='white', alpha=0.8))

        grid = QGridLayout()
        self.slider_k0 = QSlider(Qt.Horizontal)
        self.slider_k0.setMinimum(5)
        self.slider_k0.setMaximum(100)
        self.slider_k0.setValue(int(self.k0 * 10))
        self.slider_k0.valueChanged.connect(self.update_params)

        self.slider_sigma = QSlider(Qt.Horizontal)
        self.slider_sigma.setMinimum(1)
        self.slider_sigma.setMaximum(50)
        self.slider_sigma.setValue(int(self.sigma * 10))
        self.slider_sigma.valueChanged.connect(self.update_params)

        self.slider_mass = QSlider(Qt.Horizontal)
        self.slider_mass.setMinimum(1)
        self.slider_mass.setMaximum(50)
        self.slider_mass.setValue(int(self.m * 10))
        self.slider_mass.valueChanged.connect(self.update_params)

        grid.addWidget(QLabel("k₀"), 0, 0)
        grid.addWidget(self.slider_k0, 0, 1)
        grid.addWidget(QLabel("σ"), 1, 0)
        grid.addWidget(self.slider_sigma, 1, 1)
        grid.addWidget(QLabel("masa m"), 2, 0)
        grid.addWidget(self.slider_mass, 2, 1)

        layout.addLayout(grid)

        btn_layout = QHBoxLayout()
        self.btn_pause = QPushButton("Pausar / Reanudar")
        self.btn_pause.clicked.connect(self.toggle_pause)
        btn_layout.addWidget(self.btn_pause)

        self.btn_export = QPushButton("Exportar Estado CSV")
        self.btn_export.clicked.connect(self.export_state)
        btn_layout.addWidget(self.btn_export)

        self.btn_pdf = QPushButton("Generar Reporte PDF")
        self.btn_pdf.clicked.connect(self.generate_pdf)
        btn_layout.addWidget(self.btn_pdf)

        self.btn_reset = QPushButton("Resetear Estado")
        self.btn_reset.clicked.connect(self.reset_state)
        btn_layout.addWidget(self.btn_reset)

        layout.addLayout(btn_layout)

        self.radio_kg = QRadioButton("Klein-Gordon")
        self.radio_sch = QRadioButton("Schrödinger")
        self.radio_kg.setChecked(True)
        self.radio_kg.toggled.connect(self.change_mode)

        radio_layout = QHBoxLayout()
        radio_layout.addWidget(self.radio_kg)
        radio_layout.addWidget(self.radio_sch)
        layout.addLayout(radio_layout)

        chk_layout = QHBoxLayout()
        self.chk_colapso = QCheckBox("Colapso")
        self.chk_colapso.stateChanged.connect(self.toggle_colapso)
        chk_layout.addWidget(self.chk_colapso)

        self.chk_interf = QCheckBox("Interferencia")
        self.chk_interf.stateChanged.connect(self.toggle_interferencia)
        chk_layout.addWidget(self.chk_interf)

        layout.addLayout(chk_layout)

    def initTimer(self):
        self.timer = QTimer()
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.animate)
        self.timer.start()

    def update_params(self):
        self.k0 = self.slider_k0.value() / 10
        self.sigma = self.slider_sigma.value() / 10
        self.m = self.slider_mass.value() / 10
        self.reset_state()

    def toggle_pause(self):
        self.paused = not self.paused

    def change_mode(self):
        self.modo_rel = self.radio_kg.isChecked()
        self.reset_state()

    def toggle_colapso(self, state):
        self.colapso = (state == Qt.Checked)

    def toggle_interferencia(self, state):
        self.interferencia = (state == Qt.Checked)

    def reset_state(self):
        self.phi = self.onda_inicial(self.k0, self.sigma)
        self.phi_old = self.phi.copy()
        self.psi = self.onda_inicial(self.k0, self.sigma) + 1j * np.zeros_like(self.x)
        self.t_total = 0

    def export_state(self):
        filename, _ = QFileDialog.getSaveFileName(self, "Guardar Estado CSV", "", "CSV Files (*.csv)")
        if not filename:
            return
        data = np.vstack([self.x, self.phi if self.modo_rel else np.real(self.psi)]).T
        try:
            with open(filename, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["x", "phi"])
                writer.writerows(data)
            QMessageBox.information(self, "Éxito", f"Archivo guardado en:\n{filename}")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo guardar el archivo:\n{e}")

    def generate_pdf(self):
        filename, _ = QFileDialog.getSaveFileName(self, "Guardar Reporte PDF", "", "PDF Files (*.pdf)")
        if not filename:
            return
        try:
            with PdfPages(filename) as pdf:
                # Gráfico actual
                fig = plt.figure(figsize=(10, 6))
                ax = fig.add_subplot(111)
                real_data = self.phi if self.modo_rel else np.real(self.psi)
                imag_data = np.zeros_like(real_data) if self.modo_rel else np.imag(self.psi)
                prob_data = real_data ** 2 if self.modo_rel else np.abs(self.psi) ** 2
                ax.plot(self.x, real_data, label='Parte real')
                ax.plot(self.x, imag_data, label='Parte imaginaria')
                ax.plot(self.x, prob_data, label='Densidad φ² / |ψ|²', color='magenta', alpha=0.6)
                ax.legend()
                ax.set_title('Simulación Ondas Cuánticas')
                ax.grid()
                pdf.savefig(fig)
                plt.close(fig)

            QMessageBox.information(self, "Reporte PDF", f"Reporte guardado en:\n{filename}")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo generar PDF:\n{e}")

    def animate(self):
        if self.paused:
            return

        if self.modo_rel:
            if self.colapso and self.t_total > 3:
                self.phi *= np.exp(-100 * (self.x - 0) ** 2)  # colapso simulado
            if self.interferencia:
                self.phi = (self.onda_inicial(self.k0, self.sigma, desplazamiento=5) +
                            self.onda_inicial(-self.k0, self.sigma, desplazamiento=-5))
                self.phi_old = self.phi.copy()
            phi_new = self.paso_kg(self.phi, self.phi_old)
            self.phi_old, self.phi = self.phi, phi_new
            real = self.phi
            imag = np.zeros_like(self.phi)
            prob = self.phi ** 2
            energia = self.energia_kg(self.phi, self.phi_old)
            v_g = self.k0 / np.sqrt(self.k0 ** 2 + self.m ** 2)
        else:
            if self.interferencia:
                self.psi = (self.onda_inicial(self.k0, self.sigma, 5) +
                            1j * self.onda_inicial(-self.k0, self.sigma, -5)).astype(np.complex128)
            self.psi = self.paso_sch(self.psi)
            real = np.real(self.psi)
            imag = np.imag(self.psi)
            prob = np.abs(self.psi) ** 2
            energia = self.energia_sch(self.psi)
            v_g = self.k0 / self.m

        self.t_total += self.dt

        self.line_real.set_data(self.x, real)
        self.line_imag.set_data(self.x, imag)
        self.line_prob.set_data(self.x, prob)
        self.info.set_text(f"t = {self.t_total:.2f} s\nm = {self.m:.2f}\nk₀ = {self.k0:.2f}\nEnergía ≈ {energia:.2f}\nVel. grupo ≈ {v_g:.2f} c")
        self.canvas.draw_idle()

# --- Simulación circuito cuántico con Qiskit ---
class QiskitSim(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.n_qubits = 2
        self.circuit = QuantumCircuit(self.n_qubits)
        self.backend = Aer.get_backend('statevector_simulator')
        self.initUI()

    def initUI(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        self.canvas_fig = Figure(figsize=(5, 4))
        self.canvas = FigureCanvas(self.canvas_fig)
        layout.addWidget(self.canvas)

        controls = QHBoxLayout()

        self.gate_combo = QComboBox()
        self.gate_combo.addItems([
            'X', 'Y', 'Z', 'H', 'S', 'T',
            'RX', 'RY', 'RZ',
            'CX', 'CY', 'CZ',
            'CCX', 'SWAP'
        ])
        controls.addWidget(QLabel("Puerta"))
        controls.addWidget(self.gate_combo)

        self.qubit_input = QLineEdit("0")
        self.qubit_input.setFixedWidth(40)
        controls.addWidget(QLabel("Qubit(s)"))
        controls.addWidget(self.qubit_input)

        self.angle_input = QLineEdit("0")
        self.angle_input.setFixedWidth(60)
        controls.addWidget(QLabel("Ángulo (rad)"))
        controls.addWidget(self.angle_input)

        self.btn_add_gate = QPushButton("Añadir Puerta")
        self.btn_add_gate.clicked.connect(self.add_gate)
        controls.addWidget(self.btn_add_gate)

        self.btn_reset = QPushButton("Resetear Circuito")
        self.btn_reset.clicked.connect(self.reset_circuit)
        controls.addWidget(self.btn_reset)

        self.btn_run = QPushButton("Ejecutar y Visualizar")
        self.btn_run.clicked.connect(self.run_circuit)
        controls.addWidget(self.btn_run)

        layout.addLayout(controls)

    def add_gate(self):
        gate = self.gate_combo.currentText()
        try:
            qubits = list(map(int, self.qubit_input.text().split(',')))
        except Exception:
            QMessageBox.warning(self, "Error", "Qubit(s) inválido(s). Use coma para múltiples.")
            return

        angle = 0
        try:
            angle = float(self.angle_input.text())
        except Exception:
            angle = 0

        try:
            if gate in ['X', 'Y', 'Z', 'H', 'S', 'T']:
                for q in qubits:
                    getattr(self.circuit, gate.lower())(q)
            elif gate in ['RX', 'RY', 'RZ']:
                for q in qubits:
                    getattr(self.circuit, gate.lower())(q, angle)
            elif gate in ['CX', 'CY', 'CZ', 'SWAP']:
                if len(qubits) != 2:
                    QMessageBox.warning(self, "Error", f"{gate} requiere 2 qubits.")
                    return
                getattr(self.circuit, gate.lower())(qubits[0], qubits[1])
            elif gate == 'CCX':
                if len(qubits) != 3:
                    QMessageBox.warning(self, "Error", "CCX requiere 3 qubits.")
                    return
                self.circuit.ccx(qubits[0], qubits[1], qubits[2])
            else:
                QMessageBox.warning(self, "Error", "Puerta desconocida.")
                return
            QMessageBox.information(self, "Añadido", f"Puerta {gate} añadida.")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Error al añadir puerta: {e}")

    def reset_circuit(self):
        self.circuit = QuantumCircuit(self.n_qubits)
        self.canvas_fig.clear()
        self.canvas.draw()

    def run_circuit(self):
        try:
            job = execute(self.circuit, self.backend)
            result = job.result()
            state = result.get_statevector()
            self.canvas_fig.clear()
            ax = self.canvas_fig.add_subplot(111, projection='3d')
            plot_bloch_multivector(state, ax=ax)
            self.canvas.draw()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Error ejecutando circuito: {e}")

# --- Oscilador armónico clásico ---
class HarmonicOscillatorSim(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.x0 = 1.0
        self.v0 = 0.0
        self.k = 1.0
        self.m = 1.0
        self.t = 0.0
        self.dt = 0.02
        self.paused = False
        self.initUI()
        self.initTimer()

    def initUI(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        self.fig, self.ax = plt.subplots(figsize=(6, 4))
        self.canvas = FigureCanvas(self.fig)
        layout.addWidget(self.canvas)

        self.ax.set_xlim(0, 10)
        self.ax.set_ylim(-2, 2)
        self.ax.grid()
        self.ax.set_title("Oscilador Armónico Clásico")
        self.line, = self.ax.plot([], [], lw=2)

        controls = QHBoxLayout()

        self.btn_pause = QPushButton("Pausar / Reanudar")
        self.btn_pause.clicked.connect(self.toggle_pause)
        controls.addWidget(self.btn_pause)

        self.btn_reset = QPushButton("Resetear")
        self.btn_reset.clicked.connect(self.reset_sim)
        controls.addWidget(self.btn_reset)

        layout.addLayout(controls)

        self.t_data = []
        self.x_data = []

    def initTimer(self):
        self.timer = QTimer()
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.animate)
        self.timer.start()

    def toggle_pause(self):
        self.paused = not self.paused

    def reset_sim(self):
        self.t = 0.0
        self.t_data = []
        self.x_data = []
        self.canvas.draw_idle()

    def animate(self):
        if self.paused:
            return

        # Posición analítica del oscilador armónico
        x_t = self.x0 * np.cos(np.sqrt(self.k / self.m) * self.t) + \
              (self.v0 / np.sqrt(self.k / self.m)) * np.sin(np.sqrt(self.k / self.m) * self.t)

        self.t_data.append(self.t)
        self.x_data.append(x_t)

        self.line.set_data(self.t_data, self.x_data)
        self.ax.set_xlim(max(0, self.t - 10), self.t + 1)
        self.ax.set_ylim(min(self.x_data) - 0.5, max(self.x_data) + 0.5)
        self.canvas.draw_idle()

        self.t += self.dt

# --- Doble rendija ---
class DoubleSlitSim(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.L = 10.0
        self.N = 400
        self.x = np.linspace(-self.L / 2, self.L / 2, self.N)
        self.paused = False
        self.t = 0.0
        self.dt = 0.02
        self.mode = 'clásico'  # o 'cuántico'
        self.initUI()
        self.initTimer()

    def initUI(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        self.fig, self.ax = plt.subplots(figsize=(8, 4))
        self.canvas = FigureCanvas(self.fig)
        layout.addWidget(self.canvas)

        self.ax.set_xlim(-self.L / 2, self.L / 2)
        self.ax.set_ylim(0, 1)
        self.ax.set_title("Simulación Doble Rendija")
        self.line, = self.ax.plot([], [], lw=2)

        controls = QHBoxLayout()

        self.btn_pause = QPushButton("Pausar / Reanudar")
        self.btn_pause.clicked.connect(self.toggle_pause)
        controls.addWidget(self.btn_pause)

        self.btn_reset = QPushButton("Resetear")
        self.btn_reset.clicked.connect(self.reset_sim)
        controls.addWidget(self.btn_reset)

        self.combo_mode = QComboBox()
        self.combo_mode.addItems(['clásico', 'cuántico'])
        self.combo_mode.currentTextChanged.connect(self.change_mode)
        controls.addWidget(QLabel("Modo"))
        controls.addWidget(self.combo_mode)

        layout.addLayout(controls)

    def initTimer(self):
        self.timer = QTimer()
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.animate)
        self.timer.start()

    def toggle_pause(self):
        self.paused = not self.paused

    def reset_sim(self):
        self.t = 0.0
        self.canvas.draw_idle()

    def change_mode(self, text):
        self.mode = text
        self.reset_sim()

    def animate(self):
        if self.paused:
            return

        d = 1.0  # distancia entre rendijas
        wavelength = 0.5
        k = 2 * np.pi / wavelength

        if self.mode == 'clásico':
            # Interferencia clásica (intensidad = 4 cos²(k d x / L))
            intensity = 4 * (np.cos(k * d * self.x / self.L)) ** 2
            intensity /= intensity.max()
        else:
            # Interferencia cuántica (simplificada)
            psi1 = np.exp(1j * k * (self.x + d/2))
            psi2 = np.exp(1j * k * (self.x - d/2))
            psi = psi1 + psi2
            intensity = np.abs(psi) ** 2
            intensity /= intensity.max()

        self.line.set_data(self.x, intensity)
        self.canvas.draw_idle()
        self.t += self.dt

# --- Ventana principal con pestañas ---
class MainApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Plataforma Computacional Cuántica Avanzada")
        self.resize(1200, 800)
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # Pestañas
        self.tab_wave = QuantumWaveSim()
        self.tab_qiskit = QiskitSim()
        self.tab_oscillator = HarmonicOscillatorSim()
        self.tab_double_slit = DoubleSlitSim()
        self.tab_edu = EducationalModule()

        self.tabs.addTab(self.tab_wave, "Ondas Cuánticas")
        self.tabs.addTab(self.tab_qiskit, "Circuitos Qiskit")
        self.tabs.addTab(self.tab_oscillator, "Oscilador Armónico")
        self.tabs.addTab(self.tab_double_slit, "Doble Rendija")
        self.tabs.addTab(self.tab_edu, "Módulo Educativo")

def main():
    app = QApplication(sys.argv)
    main_window = MainApp()
    main_window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
