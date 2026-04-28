import sys
import numpy as np
import matplotlib.pyplot as plt
import csv
import json
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from matplotlib.animation import FuncAnimation
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QPushButton, QSlider, QLabel, QHBoxLayout, QRadioButton,
                             QButtonGroup, QCheckBox, QFileDialog, QMessageBox,
                             QTabWidget, QComboBox, QLineEdit, QGridLayout)
from PyQt5.QtCore import Qt, QTimer

# Qiskit imports
from qiskit import QuantumCircuit, Aer, execute
from qiskit.visualization import plot_bloch_multivector

# --------------------------------------
# --- SIMULACIÓN CUÁNTICA ONDAS --------
# --------------------------------------

class QuantumWaveSim(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        # Parámetros base para ondas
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

        # Estado inicial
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

        # Gráfico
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

        # Controles - sliders para parámetros
        controls_layout = QGridLayout()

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

        controls_layout.addWidget(QLabel("k₀"), 0, 0)
        controls_layout.addWidget(self.slider_k0, 0, 1)
        controls_layout.addWidget(QLabel("σ"), 1, 0)
        controls_layout.addWidget(self.slider_sigma, 1, 1)
        controls_layout.addWidget(QLabel("masa m"), 2, 0)
        controls_layout.addWidget(self.slider_mass, 2, 1)

        layout.addLayout(controls_layout)

        # Botones Pausar / Exportar / Resetear
        btn_layout = QHBoxLayout()
        self.btn_pause = QPushButton("Pausar / Reanudar")
        self.btn_pause.clicked.connect(self.toggle_pause)
        btn_layout.addWidget(self.btn_pause)

        self.btn_export = QPushButton("Exportar Estado CSV")
        self.btn_export.clicked.connect(self.export_state)
        btn_layout.addWidget(self.btn_export)

        self.btn_reset = QPushButton("Resetear Estado")
        self.btn_reset.clicked.connect(self.reset_state)
        btn_layout.addWidget(self.btn_reset)

        layout.addLayout(btn_layout)

        # Radios para modo
        self.radio_kg = QRadioButton("Klein-Gordon")
        self.radio_sch = QRadioButton("Schrödinger")
        self.radio_kg.setChecked(True)
        self.radio_kg.toggled.connect(self.change_mode)

        radio_layout = QHBoxLayout()
        radio_layout.addWidget(self.radio_kg)
        radio_layout.addWidget(self.radio_sch)
        layout.addLayout(radio_layout)

        # Checkboxes para Colapso e Interferencia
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

    def animate(self):
        if self.paused:
            return

        if self.modo_rel:
            if self.colapso and self.t_total > 3:
                self.phi *= np.exp(-100 * (self.x - 0) ** 2)
            if self.interferencia:
                self.phi = self.onda_inicial(self.k0, self.sigma, desplazamiento=5) + self.onda_inicial(-self.k0, self.sigma, desplazamiento=-5)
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
                self.psi = (self.onda_inicial(self.k0, self.sigma, 5) + 1j * self.onda_inicial(-self.k0, self.sigma, -5)).astype(np.complex128)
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
        self.info.set_text(f"""t = {self.t_total:.2f} s
m = {self.m:.2f}
k₀ = {self.k0:.2f}
Energía ≈ {energia:.2f}
Vel. grupo ≈ {v_g:.2f} c""")

        self.canvas.draw_idle()


# --------------------------------------
# --- WIDGET QISKIT CIRCUITOS ----------
# --------------------------------------

class QiskitCircuitSim(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.n_qubits = 3
        self.circuit = QuantumCircuit(self.n_qubits, self.n_qubits)

        self.initUI()

    def initUI(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        # Control puertas
        grid = QGridLayout()

        self.gates = {
            'H': lambda qc, q: qc.h(q),
            'X': lambda qc, q: qc.x(q),
            'Y': lambda qc, q: qc.y(q),
            'Z': lambda qc, q: qc.z(q),
            'S': lambda qc, q: qc.s(q),
            'T': lambda qc, q: qc.t(q),
            'Rx': lambda qc, q, angle: qc.rx(angle, q),
            'Ry': lambda qc, q, angle: qc.ry(angle, q),
            'Rz': lambda qc, q, angle: qc.rz(angle, q),
        }

        # Selector puerta
        grid.addWidget(QLabel("Puerta:"), 0, 0)
        self.combo_gate = QComboBox()
        self.combo_gate.addItems(list(self.gates.keys()) + ['CNOT', 'Toffoli'])
        grid.addWidget(self.combo_gate, 0, 1)

        # Selector qubit control
        grid.addWidget(QLabel("Qubit 1:"), 1, 0)
        self.spin_q0 = QComboBox()
        self.spin_q0.addItems([str(i) for i in range(self.n_qubits)])
        grid.addWidget(self.spin_q0, 1, 1)

        # Selector qubit target (para multi-qubit gates)
        grid.addWidget(QLabel("Qubit 2 (target):"), 2, 0)
        self.spin_q1 = QComboBox()
        self.spin_q1.addItems([str(i) for i in range(self.n_qubits)])
        grid.addWidget(self.spin_q1, 2, 1)

        # Ángulo para rotaciones
        grid.addWidget(QLabel("Ángulo (rad):"), 3, 0)
        self.angle_input = QLineEdit("0.0")
        grid.addWidget(self.angle_input, 3, 1)

        layout.addLayout(grid)

        # Botones
        btn_layout = QHBoxLayout()
        self.btn_add = QPushButton("Añadir Puerta")
        self.btn_add.clicked.connect(self.add_gate)
        btn_layout.addWidget(self.btn_add)

        self.btn_measure = QPushButton("Medir")
        self.btn_measure.clicked.connect(self.add_measurement)
        btn_layout.addWidget(self.btn_measure)

        self.btn_run = QPushButton("Ejecutar circuito")
        self.btn_run.clicked.connect(self.run_circuit)
        btn_layout.addWidget(self.btn_run)

        self.btn_reset = QPushButton("Resetear circuito")
        self.btn_reset.clicked.connect(self.reset_circuit)
        btn_layout.addWidget(self.btn_reset)

        layout.addLayout(btn_layout)

        # Canvas Bloch
        self.fig = Figure(figsize=(6, 6))
        self.canvas = FigureCanvas(self.fig)
        layout.addWidget(self.canvas)
        self.ax = self.fig.add_subplot(111, projection='3d')
        self.ax.axis('off')

        # Resultados
        self.lbl_results = QLabel("Resultados:")
        layout.addWidget(self.lbl_results)

    def add_gate(self):
        gate = self.combo_gate.currentText()
        q0 = int(self.spin_q0.currentText())
        q1 = int(self.spin_q1.currentText())
        angle = 0.0
        try:
            angle = float(self.angle_input.text())
        except:
            angle = 0.0

        if gate in ['H', 'X', 'Y', 'Z', 'S', 'T']:
            self.gates[gate](self.circuit, q0)
            self.lbl_results.setText(f"Puerta {gate} añadida en qubit {q0}")
        elif gate == 'CNOT':
            self.circuit.cx(q0, q1)
            self.lbl_results.setText(f"Puerta CNOT añadida (control: {q0}, target: {q1})")
        elif gate == 'Toffoli':
            # Control doble sobre qubit 2
            if self.n_qubits < 3:
                self.lbl_results.setText("Se requieren al menos 3 qubits para Toffoli")
                return
            controls = [q0, q1]
            target = 2 if 2 not in controls else 1
            self.circuit.ccx(controls[0], controls[1], target)
            self.lbl_results.setText(f"Puerta Toffoli añadida (controles: {controls}, target: {target})")
        elif gate in ['Rx', 'Ry', 'Rz']:
            if gate == 'Rx':
                self.circuit.rx(angle, q0)
            elif gate == 'Ry':
                self.circuit.ry(angle, q0)
            elif gate == 'Rz':
                self.circuit.rz(angle, q0)
            self.lbl_results.setText(f"Puerta {gate}({angle:.2f}) añadida en qubit {q0}")

        else:
            self.lbl_results.setText("Puerta no reconocida")

    def add_measurement(self):
        self.circuit.measure(range(self.n_qubits), range(self.n_qubits))
        self.lbl_results.setText("Medición añadida")

    def run_circuit(self):
        backend = Aer.get_backend('statevector_simulator')
        job = execute(self.circuit, backend)
        result = job.result()
        statevector = result.get_statevector()
        self.lbl_results.setText(f"Estado final:\n{statevector}")
        self.plot_bloch(statevector)

    def plot_bloch(self, statevector):
        self.ax.cla()
        self.ax.axis('off')
        plot_bloch_multivector(statevector, fig=self.fig)
        self.canvas.draw_idle()

    def reset_circuit(self):
        self.circuit = QuantumCircuit(self.n_qubits, self.n_qubits)
        self.ax.cla()
        self.ax.axis('off')
        self.canvas.draw_idle()
        self.lbl_results.setText("Circuito reseteado")


# --------------------------------------
# --- OSCILADOR ARMÓNICO CLÁSICO -------
# --------------------------------------

class OsciladorArmonico(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.m = 1.0
        self.k = 1.0
        self.x0 = 1.0
        self.v0 = 0.0
        self.dt = 0.05
        self.t = 0
        self.paused = False

        self.x = self.x0
        self.v = self.v0

        self.initUI()
        self.initTimer()

    def initUI(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        # Gráfico matplotlib
        self.fig, self.ax = plt.subplots(figsize=(8, 5))
        self.canvas = FigureCanvas(self.fig)
        layout.addWidget(self.canvas)

        self.ax.set_xlim(0, 20)
        self.ax.set_ylim(-2, 2)
        self.ax.set_title("Oscilador Armónico Clásico")
        self.ax.set_xlabel("Tiempo")
        self.ax.set_ylabel("Posición x(t)")

        self.t_data = []
        self.x_data = []

        self.line, = self.ax.plot([], [], 'b-')

        # Controles
        btn_layout = QHBoxLayout()
        self.btn_pause = QPushButton("Pausar / Reanudar")
        self.btn_pause.clicked.connect(self.toggle_pause)
        btn_layout.addWidget(self.btn_pause)

        self.btn_reset = QPushButton("Resetear")
        self.btn_reset.clicked.connect(self.reset_osc)
        btn_layout.addWidget(self.btn_reset)

        layout.addLayout(btn_layout)

    def initTimer(self):
        self.timer = QTimer()
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.step)
        self.timer.start()

    def toggle_pause(self):
        self.paused = not self.paused

    def reset_osc(self):
        self.t = 0
        self.x = self.x0
        self.v = self.v0
        self.t_data = []
        self.x_data = []
        self.line.set_data([], [])
        self.canvas.draw_idle()

    def step(self):
        if self.paused:
            return

        # Ecuación diferencial oscilador armónico: m dv/dt = -k x
        a = -self.k * self.x / self.m
        self.v += a * self.dt
        self.x += self.v * self.dt
        self.t += self.dt

        self.t_data.append(self.t)
        self.x_data.append(self.x)

        # Mostrar solo últimos 400 puntos para no sobrecargar gráfico
        if len(self.t_data) > 400:
            self.t_data.pop(0)
            self.x_data.pop(0)

        self.line.set_data(self.t_data, self.x_data)
        self.ax.set_xlim(max(0, self.t - 20), self.t + 1)
        self.canvas.draw_idle()


# --------------------------------------
# --- DOBLE RENDIJA --------------------
# --------------------------------------

class DobleRendijaSim(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.paused = False
        self.t = 0
        self.dt = 0.05

        self.interf_clasica = True
        self.interf_cuantica = False

        self.L = 10
        self.N = 400
        self.x = np.linspace(-self.L / 2, self.L / 2, self.N)
        self.y = np.linspace(-self.L / 2, self.L / 2, self.N)
        self.X, self.Y = np.meshgrid(self.x, self.y)

        self.initUI()
        self.initTimer()

    def initUI(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        # Gráfico 2D
        self.fig, self.ax = plt.subplots(figsize=(7, 7))
        self.canvas = FigureCanvas(self.fig)
        layout.addWidget(self.canvas)

        self.ax.set_title("Simulación Doble Rendija")
        self.ax.set_xlabel("x")
        self.ax.set_ylabel("y")

        # Controles
        ctrl_layout = QHBoxLayout()
        self.chk_clasica = QCheckBox("Interferencia Clásica")
        self.chk_clasica.setChecked(True)
        self.chk_clasica.stateChanged.connect(self.toggle_interf_clasica)
        ctrl_layout.addWidget(self.chk_clasica)

        self.chk_cuantica = QCheckBox("Interferencia Cuántica")
        self.chk_cuantica.stateChanged.connect(self.toggle_interf_cuantica)
        ctrl_layout.addWidget(self.chk_cuantica)

        layout.addLayout(ctrl_layout)

    def toggle_interf_clasica(self, state):
        self.interf_clasica = (state == Qt.Checked)

    def toggle_interf_cuantica(self, state):
        self.interf_cuantica = (state == Qt.Checked)

    def initTimer(self):
        self.timer = QTimer()
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.animate)
        self.timer.start()

    def animate(self):
        if self.paused:
            return

        self.ax.cla()

        # Parámetros para las rendijas
        d = 1.0  # separación entre rendijas
        k = 10.0  # número de onda
        sigma = 0.1

        # Posición rendijas
        slit1_x, slit1_y = -d / 2, 0
        slit2_x, slit2_y = d / 2, 0

        Z = np.zeros_like(self.X)

        if self.interf_clasica:
            # Suma ondas esféricas clásicas
            r1 = np.sqrt((self.X - slit1_x) ** 2 + (self.Y - slit1_y) ** 2)
            r2 = np.sqrt((self.X - slit2_x) ** 2 + (self.Y - slit2_y) ** 2)
            wave1 = np.cos(k * r1) * np.exp(-r1 ** 2 / (2 * sigma ** 2))
            wave2 = np.cos(k * r2) * np.exp(-r2 ** 2 / (2 * sigma ** 2))
            Z += wave1 + wave2

        if self.interf_cuantica:
            # Función de onda cuántica (simplificada)
            r1 = np.sqrt((self.X - slit1_x) ** 2 + (self.Y - slit1_y) ** 2)
            r2 = np.sqrt((self.X - slit2_x) ** 2 + (self.Y - slit2_y) ** 2)
            psi1 = np.exp(1j * k * r1) * np.exp(-r1 ** 2 / (2 * sigma ** 2))
            psi2 = np.exp(1j * k * r2) * np.exp(-r2 ** 2 / (2 * sigma ** 2))
            psi = psi1 + psi2
            Z += np.abs(psi) ** 2

        self.ax.imshow(Z, extent=[-self.L / 2, self.L / 2, -self.L / 2, self.L / 2], cmap='inferno')
        self.ax.set_title("Patrón de Interferencia (Doble Rendija)")
        self.ax.set_xlabel("x")
        self.ax.set_ylabel("y")
        self.canvas.draw_idle()


# --------------------------------------
# --- VENTANA PRINCIPAL ----------------
# --------------------------------------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Plataforma Computacional Cuántica Avanzada")
        self.setMinimumSize(1200, 800)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # Añadir pestañas
        self.tab_wave = QuantumWaveSim()
        self.tabs.addTab(self.tab_wave, "Simulación Ondas")

        self.tab_qiskit = QiskitCircuitSim()
        self.tabs.addTab(self.tab_qiskit, "Circuitos Qiskit")

        self.tab_osc = OsciladorArmonico()
        self.tabs.addTab(self.tab_osc, "Oscilador Armónico")

        self.tab_rendija = DobleRendijaSim()
        self.tabs.addTab(self.tab_rendija, "Doble Rendija")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
