

import sys
import os
import json
import numpy as np
from scipy.integrate import solve_ivp
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QTextEdit, QFileDialog, QMessageBox, QTabWidget,
    QLineEdit, QGroupBox
)
from PyQt5.QtCore import Qt
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch

# ---------------------------
# MÓDULOS / CLASES PRINCIPALES
# ---------------------------

class BlochSphereCanvas(FigureCanvas):
    """
    Lienzo para dibujar la esfera de Bloch y el vector de estado.
    """

    def __init__(self, parent=None):
        self.fig = Figure(figsize=(5, 5))
        super().__init__(self.fig)
        self.ax = self.fig.add_subplot(111, projection='3d')
        self.ax.set_box_aspect([1,1,1])
        self.ax.set_xlim([-1,1])
        self.ax.set_ylim([-1,1])
        self.ax.set_zlim([-1,1])
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        self.ax.set_zticks([])
        self.draw_bloch_sphere()
    
    def draw_bloch_sphere(self):
        self.ax.cla()
        # Esfera unitária transparente
        u = np.linspace(0, 2 * np.pi, 100)
        v = np.linspace(0, np.pi, 100)
        x = np.outer(np.cos(u), np.sin(v))
        y = np.outer(np.sin(u), np.sin(v))
        z = np.outer(np.ones(np.size(u)), np.cos(v))
        self.ax.plot_surface(x, y, z, color='c', alpha=0.1)
        # Ejes x,y,z
        self.ax.quiver(0,0,0,1,0,0,color='r',arrow_length_ratio=0.1)
        self.ax.quiver(0,0,0,0,1,0,color='g',arrow_length_ratio=0.1)
        self.ax.quiver(0,0,0,0,0,1,color='b',arrow_length_ratio=0.1)
        self.ax.set_box_aspect([1,1,1])
        self.ax.set_xlim([-1,1])
        self.ax.set_ylim([-1,1])
        self.ax.set_zlim([-1,1])
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        self.ax.set_zticks([])
        self.ax.set_title("Esfera de Bloch")
    
    def plot_state_vector(self, theta, phi):
        """
        Dibuja el vector del estado |ψ⟩ definido por los ángulos theta y phi.
        
        Parameters
        ----------
        theta : float
            Ángulo polar (0 a pi)
        phi : float
            Ángulo azimutal (0 a 2pi)
        """
        self.draw_bloch_sphere()
        x = np.sin(theta)*np.cos(phi)
        y = np.sin(theta)*np.sin(phi)
        z = np.cos(theta)
        self.ax.quiver(0, 0, 0, x, y, z, color='k', linewidth=2, arrow_length_ratio=0.15)
        self.draw()


class ClassicalPendulumSimulation:
    """
    Simula un péndulo simple clásico para comparación.
    Ecuación: θ'' + (g/L) sin(θ) = 0
    """

    def __init__(self, length=1.0, g=9.81):
        self.length = length
        self.g = g
    
    def dynamics(self, t, y):
        theta, omega = y
        dtheta_dt = omega
        domega_dt = -(self.g / self.length) * np.sin(theta)
        return [dtheta_dt, domega_dt]
    
    def simulate(self, t_span=[0, 10], y0=[np.pi/6, 0], t_eval=None):
        if t_eval is None:
            t_eval = np.linspace(t_span[0], t_span[1], 500)
        sol = solve_ivp(self.dynamics, t_span, y0, t_eval=t_eval)
        return sol.t, sol.y[0]


class QubitEvolution:
    """
    Evolución simple de un qubit bajo Hamiltoniano de rotación alrededor del eje Z.
    Hamiltoniano: H = (ω/2) * σ_z
    """

    def __init__(self, omega=1.0):
        self.omega = omega
    
    def hamiltonian(self):
        """Devuelve matriz de Hamiltoniano 2x2"""
        return np.array([[self.omega/2, 0],
                         [0, -self.omega/2]])
    
    def simulate(self, psi0, t_span=[0, 10], t_steps=500):
        """
        Simula evolución unitaria: |ψ(t)⟩ = exp(-i H t) |ψ0⟩
        psi0 : estado inicial 2x1 (normalizado)
        """
        t_vals = np.linspace(t_span[0], t_span[1], t_steps)
        psi_t = []
        H = self.hamiltonian()
        for t in t_vals:
            U = expm(-1j * H * t)
            psi = U @ psi0
            psi_t.append(psi)
        return t_vals, np.array(psi_t)


def expm(A):
    """
    Exponencial de matriz 2x2 usando fórmula analítica para matrices hermitianas 2x2
    """
    # Diagonalización
    w, v = np.linalg.eigh(A)
    D = np.diag(np.exp(w))
    return v @ D @ v.conj().T


def state_to_bloch_angles(psi):
    """
    Convierte vector de estado ψ a coordenadas theta y phi para esfera de Bloch
    
    Parameters
    ----------
    psi : np.array (2,)
        Estado complejo normalizado (amplitudes)
    
    Returns
    -------
    theta : float
        Ángulo polar [0, pi]
    phi : float
        Ángulo azimutal [0, 2pi)
    """
    a, b = psi
    theta = 2 * np.arccos(np.abs(a))
    # Fase relativa
    phi = np.angle(b) - np.angle(a)
    phi = phi % (2*np.pi)
    return theta, phi


# ---------------------------
# INTERFAZ GRÁFICA PRINCIPAL
# ---------------------------

class QuantumControlApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Plataforma Cuántica de Control y Visualización")
        self.setGeometry(100, 100, 1000, 700)
        self.experiments = []  # registro de experimentos
        
        self.initUI()
    
    def initUI(self):
        # Layout principal
        main_widget = QWidget()
        main_layout = QHBoxLayout()
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)
        
        # Panel izquierdo: Tabs para simulaciones y educación
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs, 3)
        
        # Bloch Sphere visual
        bloch_group = QGroupBox("Visualización del Qubit")
        bloch_layout = QVBoxLayout()
        self.bloch_canvas = BlochSphereCanvas()
        bloch_layout.addWidget(self.bloch_canvas)
        bloch_group.setLayout(bloch_layout)
        self.tabs.addTab(bloch_group, "Qubit (Bloch Sphere)")
        
        # Dinámica clásica vs cuántica
        sim_group = QGroupBox("Simulación dinámica")
        sim_layout = QVBoxLayout()
        sim_group.setLayout(sim_layout)
        
        # Botones de simulación
        btn_layout = QHBoxLayout()
        self.btn_run_pendulum = QPushButton("Simular Péndulo Clásico")
        self.btn_run_pendulum.clicked.connect(self.run_pendulum_sim)
        btn_layout.addWidget(self.btn_run_pendulum)
        
        self.btn_run_qubit = QPushButton("Simular Evolución Qubit")
        self.btn_run_qubit.clicked.connect(self.run_qubit_sim)
        btn_layout.addWidget(self.btn_run_qubit)
        
        sim_layout.addLayout(btn_layout)
        
        # Gráfico comparativo
        self.figure_sim = Figure(figsize=(5,3))
        self.canvas_sim = FigureCanvas(self.figure_sim)
        sim_layout.addWidget(self.canvas_sim)
        
        self.tabs.addTab(sim_group, "Dinámica Clásica vs Cuántica")
        
        # Módulo educativo
        edu_group = QGroupBox("Módulo Educativo")
        edu_layout = QVBoxLayout()
        self.text_edu = QTextEdit()
        self.text_edu.setReadOnly(True)
        edu_layout.addWidget(self.text_edu)
        edu_group.setLayout(edu_layout)
        self.tabs.addTab(edu_group, "Educación")
        self.load_educational_content()
        
        # Panel derecho: Control, exportación, guardado
        right_panel = QVBoxLayout()
        main_layout.addLayout(right_panel, 1)
        
        # Exportar informe PDF
        self.btn_export_pdf = QPushButton("Exportar Informe PDF")
        self.btn_export_pdf.clicked.connect(self.export_pdf)
        right_panel.addWidget(self.btn_export_pdf)
        
        # Guardar experimento
        self.btn_save_exp = QPushButton("Guardar Experimento")
        self.btn_save_exp.clicked.connect(self.save_experiment)
        right_panel.addWidget(self.btn_save_exp)
        
        # Cargar experimento
        self.btn_load_exp = QPushButton("Cargar Experimento")
        self.btn_load_exp.clicked.connect(self.load_experiment)
        right_panel.addWidget(self.btn_load_exp)
        
        # Estado actual para simulación qubit
        self.current_psi = np.array([1, 0], dtype=complex)  # |0>
        
        # Etiqueta estado actual
        self.lbl_state = QLabel("Estado actual: |0>")
        right_panel.addWidget(self.lbl_state)
        
        # Input para estado inicial qubit (amplitudes)
        self.input_psi_real = QLineEdit("1, 0")
        self.input_psi_imag = QLineEdit("0, 0")
        right_panel.addWidget(QLabel("Amplitudes reales (ej. 1,0):"))
        right_panel.addWidget(self.input_psi_real)
        right_panel.addWidget(QLabel("Amplitudes imaginarias (ej. 0,0):"))
        right_panel.addWidget(self.input_psi_imag)
        
        self.btn_set_state = QPushButton("Establecer Estado Qubit")
        self.btn_set_state.clicked.connect(self.set_state_from_input)
        right_panel.addWidget(self.btn_set_state)
        
        # Estado inicial pendulum
        self.pendulum = ClassicalPendulumSimulation()
        
        # Qubit evolución
        self.qubit_evolution = QubitEvolution()
    
    def load_educational_content(self):
        content = """
        <h2>Conceptos Básicos de Mecánica Cuántica</h2>
        <ul>
        <li><b>Superposición:</b> Un sistema cuántico puede estar en múltiples estados simultáneamente.</li>
        <li><b>Entrelazamiento:</b> Estados de partículas cuánticas están correlacionados incluso a distancia.</li>
        <li><b>Decoherencia:</b> Pérdida de coherencia cuántica debido a interacción con el ambiente.</li>
        <li><b>Colapso de función de onda:</b> Medición que provoca transición del estado superpuesto a un estado definido.</li>
        <li><b>Mediciones proyectivas:</b> Operaciones que proyectan el estado sobre un subespacio asociado a un valor medido.</li>
        </ul>
        """
        self.text_edu.setHtml(content)
    
    def run_pendulum_sim(self):
        t, theta = self.pendulum.simulate()
        self.figure_sim.clf()
        ax = self.figure_sim.add_subplot(111)
        ax.plot(t, theta, label='Péndulo clásico (θ)')
        ax.set_xlabel("Tiempo [s]")
        ax.set_ylabel("Ángulo [rad]")
        ax.set_title("Simulación de Péndulo Clásico")
        ax.legend()
        self.canvas_sim.draw()
    
    def run_qubit_sim(self):
        psi0 = self.current_psi
        t, psi_t = self.qubit_evolution.simulate(psi0)
        # Calcular theta y phi para cada estado
        thetas = []
        phis = []
        for psi in psi_t:
            theta, phi = state_to_bloch_angles(psi)
            thetas.append(theta)
            phis.append(phi)
        
        thetas = np.array(thetas)
        self.figure_sim.clf()
        ax = self.figure_sim.add_subplot(111)
        ax.plot(t, thetas, label='Ángulo θ (evolución qubit)')
        ax.set_xlabel("Tiempo [s]")
        ax.set_ylabel("θ [rad]")
        ax.set_title("Evolución de Qubit (ángulo θ)")
        ax.legend()
        self.canvas_sim.draw()
        
        # Mostrar vector estado final en esfera Bloch
        self.bloch_canvas.plot_state_vector(thetas[-1], phis[-1])
        self.lbl_state.setText(f"Estado final θ={thetas[-1]:.2f}, φ={phis[-1]:.2f}")
    
    def set_state_from_input(self):
        try:
            real_parts = [float(x.strip()) for x in self.input_psi_real.text().split(",")]
            imag_parts = [float(x.strip()) for x in self.input_psi_imag.text().split(",")]
            if len(real_parts) != 2 or len(imag_parts) != 2:
                raise ValueError("Se requieren 2 valores para reales e imaginarios.")
            psi = np.array([complex(r, i) for r, i in zip(real_parts, imag_parts)])
            norm = np.linalg.norm(psi)
            if norm == 0:
                raise ValueError("El vector no puede ser cero.")
            psi /= norm  # normalizar
            self.current_psi = psi
            self.lbl_state.setText(f"Estado establecido: [{psi[0]:.2f}, {psi[1]:.2f}]")
            # Mostrar en esfera Bloch
            theta, phi = state_to_bloch_angles(psi)
            self.bloch_canvas.plot_state_vector(theta, phi)
        except Exception as e:
            QMessageBox.warning(self, "Error al establecer estado", str(e))
    
    def export_pdf(self):
        options = QFileDialog.Options()
        file_path, _ = QFileDialog.getSaveFileName(self, "Guardar Informe PDF", "", "PDF Files (*.pdf)", options=options)
        if not file_path:
            return
        
        try:
            c = canvas.Canvas(file_path, pagesize=letter)
            width, height = letter
            c.setFont("Helvetica-Bold", 16)
            c.drawString(50, height-50, "Informe Científico - Simulación Cuántica")
            
            c.setFont("Helvetica", 12)
            c.drawString(50, height-80, "Estado Qubit Actual:")
            c.drawString(50, height-100, str(self.current_psi))
            
            # Guardar gráfico simulación como imagen temporal
            tmp_png = "temp_sim.png"
            self.figure_sim.savefig(tmp_png)
            c.drawInlineImage(tmp_png, 50, height-350, width=500, height=250)
            os.remove(tmp_png)
            
            c.drawString(50, height-370, "Explicaciones básicas:")
            text = ("Superposición: Estado simultáneo de varios estados posibles.\n"
                    "Entrelazamiento: Correlación cuántica entre partículas.\n"
                    "Decoherencia: Pérdida de coherencia por interacción.\n"
                    "Colapso de función de onda: Cambio abrupto por medición.\n"
                    "Mediciones proyectivas: Proyección del estado al medir.")
            text_obj = c.beginText(50, height-390)
            for line in text.split("\n"):
                text_obj.textLine(line)
            c.drawText(text_obj)
            
            c.showPage()
            c.save()
            QMessageBox.information(self, "Éxito", f"Informe guardado en:\n{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error PDF", f"No se pudo generar PDF:\n{str(e)}")
    
    def save_experiment(self):
        options = QFileDialog.Options()
        file_path, _ = QFileDialog.getSaveFileName(self, "Guardar Experimento", "", "JSON Files (*.json)", options=options)
        if not file_path:
            return
        exp_data = {
            "current_psi_real": [self.current_psi[0].real, self.current_psi[1].real],
            "current_psi_imag": [self.current_psi[0].imag, self.current_psi[1].imag],
        }
        try:
            with open(file_path, "w") as f:
                json.dump(exp_data, f, indent=4)
            QMessageBox.information(self, "Éxito", "Experimento guardado correctamente.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo guardar:\n{str(e)}")
    
    def load_experiment(self):
        options = QFileDialog.Options()
        file_path, _ = QFileDialog.getOpenFileName(self, "Cargar Experimento", "", "JSON Files (*.json)", options=options)
        if not file_path:
            return
        try:
            with open(file_path, "r") as f:
                exp_data = json.load(f)
            real = exp_data.get("current_psi_real", [1,0])
            imag = exp_data.get("current_psi_imag", [0,0])
            psi = np.array([complex(r,i) for r,i in zip(real, imag)])
            norm = np.linalg.norm(psi)
            if norm == 0:
                raise ValueError("Estado cargado no es válido.")
            psi /= norm
            self.current_psi = psi
            self.input_psi_real.setText(", ".join(f"{r:.4f}" for r in psi.real))
            self.input_psi_imag.setText(", ".join(f"{i:.4f}" for i in psi.imag))
            self.lbl_state.setText(f"Estado cargado: [{psi[0]:.2f}, {psi[1]:.2f}]")
            theta, phi = state_to_bloch_angles(psi)
            self.bloch_canvas.plot_state_vector(theta, phi)
            QMessageBox.information(self, "Éxito", "Experimento cargado correctamente.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo cargar:\n{str(e)}")


# ---------------------------
# TESTS UNITARIOS BÁSICOS
# ---------------------------

def run_tests():
    import unittest

    class QuantumPlatformTests(unittest.TestCase):
        def test_expm_hermitian(self):
            H = np.array([[1,0],[0,-1]])
            expH = expm(-1j*H*np.pi)
            # exp(-i sigma_z pi) = -I
            I = np.eye(2)
            self.assertTrue(np.allclose(expH, -I, atol=1e-7))
        
        def test_state_to_bloch_angles(self):
            psi0 = np.array([1,0])
            theta, phi = state_to_bloch_angles(psi0)
            self.assertAlmostEqual(theta, 0)
            self.assertAlmostEqual(phi, 0)
            psi1 = np.array([1/np.sqrt(2), 1j/np.sqrt(2)])
            theta, phi = state_to_bloch_angles(psi1)
            self.assertAlmostEqual(theta, np.pi/2, places=3)

        def test_pendulum_sim(self):
            pend = ClassicalPendulumSimulation()
            t, theta = pend.simulate()
            self.assertEqual(len(t), len(theta))
            self.assertGreater(len(t), 100)

    suite = unittest.TestLoader().loadTestsFromTestCase(QuantumPlatformTests)
    unittest.TextTestRunner(verbosity=2).run(suite)

# ---------------------------
# PUNTO DE ENTRADA
# ---------------------------

def main():
    app = QApplication(sys.argv)
    window = QuantumControlApp()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    # Para ejecutar tests: python thisfile.py test
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        run_tests()
    else:
        main()
