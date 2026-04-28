import numpy as np
import matplotlib.pyplot as plt
from matplotlib import animation
from mpl_toolkits.mplot3d import Axes3D
from qiskit import QuantumCircuit, Aer, execute
from qiskit.quantum_info import Statevector
import tkinter as tk
from tkinter import simpledialog, messagebox, filedialog

# ========================
# Utilidades Bloch
# ========================

def bloch_coords(state):
    """Convierte un estado de qubit en coordenadas Bloch (x, y, z)."""
    alpha, beta = state
    x = 2 * np.real(np.conj(alpha)*beta)
    y = 2 * np.imag(np.conj(alpha)*beta)
    z = np.abs(alpha)**2 - np.abs(beta)**2
    return np.array([x, y, z])

def animate_bloch(states, interval=1000):
    """Animación 3D de la evolución de qubits."""
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    ax.set_xlim([-1,1])
    ax.set_ylim([-1,1])
    ax.set_zlim([-1,1])
    ax.set_xlabel('X'); ax.set_ylabel('Y'); ax.set_zlabel('Z')
    ax.set_title('Evolución de Qubits (Esfera de Bloch)')
    
    def update(num):
        ax.cla()
        ax.set_xlim([-1,1]); ax.set_ylim([-1,1]); ax.set_zlim([-1,1])
        ax.set_xlabel('X'); ax.set_ylabel('Y'); ax.set_zlabel('Z')
        ax.set_title('Evolución de Qubits (Esfera de Bloch)')
        coords = bloch_coords(states[num])
        ax.quiver(0,0,0, coords[0], coords[1], coords[2], color='r', arrow_length_ratio=0.2)
        # esfera
        u, v = np.mgrid[0:2*np.pi:30j, 0:np.pi:15j]
        x = np.cos(u)*np.sin(v); y = np.sin(u)*np.sin(v); z = np.cos(v)
        ax.plot_wireframe(x, y, z, color='lightblue', alpha=0.2)
        return ax
    
    ani = animation.FuncAnimation(fig, update, frames=len(states), interval=interval, repeat=False)
    plt.show()

# ========================
# Simulador Cuántico
# ========================

class QubitSimulator:
    def __init__(self, num_qubits=3):
        self.num_qubits = num_qubits
        self.circuit = QuantumCircuit(num_qubits)
        self.state_sequence = [np.array([1,0])]  # Inicial |0>
        self.current_state = Statevector.from_label('0'*num_qubits)

    # Aplicar puerta simple (H, X, Y, Z)
    def apply_gate(self, gate, qubit=0):
        qc = QuantumCircuit(1)
        gate = gate.lower()
        if gate=='h': qc.h(0)
        elif gate=='x': qc.x(0)
        elif gate=='y': qc.y(0)
        elif gate=='z': qc.z(0)
        else: raise ValueError("Puerta desconocida")
        backend = Aer.get_backend('statevector_simulator')
        result = execute(qc, backend, initial_statevector=[1,0]).result()
        state = result.get_statevector()
        self.state_sequence.append(state)
        self.current_state = Statevector(state)

    # Medición con colapso
    def measure_qubit(self, qubit=0):
        backend = Aer.get_backend('qasm_simulator')
        qc = QuantumCircuit(1,1)
        qc.initialize(self.state_sequence[-1], 0)
        qc.measure(0,0)
        result = execute(qc, backend, shots=1).result()
        counts = result.get_counts()
        measured = list(counts.keys())[0]
        new_state = np.array([1,0]) if measured=='0' else np.array([0,1])
        self.state_sequence.append(new_state)
        self.current_state = Statevector(new_state)
        return measured

    # Teleportación paso a paso
    def teleportation(self):
        qc = QuantumCircuit(3,3)
        qc.h(1)
        qc.cx(1,2)  # Entanglement
        qc.cx(0,1)
        qc.h(0)
        qc.measure([0,1],[0,1])
        qc.cx(1,2)
        qc.cz(0,2)
        backend = Aer.get_backend('statevector_simulator')
        result = execute(qc, backend).result()
        state = result.get_statevector()
        self.state_sequence.append(state)
        self.current_state = Statevector(state)

    # Algoritmo de Deutsch interactivo
    def deutsch_algorithm(self, f):
        qc = QuantumCircuit(2,1)
        qc.x(1); qc.h(0); qc.h(1)
        # Oracle
        if f(0)^f(1):
            qc.cx(0,1)
        qc.h(0); qc.measure(0,0)
        backend = Aer.get_backend('qasm_simulator')
        result = execute(qc, backend, shots=1).result()
        counts = result.get_counts()
        self.state_sequence.append(np.array([1,0]) if '0' in counts else np.array([0,1]))
        self.current_state = Statevector(self.state_sequence[-1])

    # Algoritmo de Grover interactivo
    def grover_algorithm(self, n=2, target=1):
        qc = QuantumCircuit(n,n)
        qc.h(range(n))
        # Oracle simple
        qc.x(target)
        qc.h(n-1)
        qc.mct(list(range(n-1)), n-1)
        qc.h(n-1)
        qc.x(target)
        # Difusión
        qc.h(range(n)); qc.x(range(n)); qc.h(n-1)
        qc.mct(list(range(n-1)), n-1)
        qc.h(n-1); qc.x(range(n)); qc.h(range(n))
        qc.measure(range(n), range(n))
        backend = Aer.get_backend('qasm_simulator')
        result = execute(qc, backend, shots=1).result()
        counts = result.get_counts()
        state = np.zeros(2**n)
        state[int(list(counts.keys())[0],2)] = 1
        self.state_sequence.append(state)
        self.current_state = Statevector(state)

    # Exportar resultados
    def export_results(self, filename):
        with open(filename, "w") as f:
            for i, state in enumerate(self.state_sequence):
                f.write(f"Paso {i}: {state}\n")
        messagebox.showinfo("Exportación", f"Resultados exportados a {filename}")

# ========================
# Interfaz Tkinter Completa
# ========================

sim = QubitSimulator()

root = tk.Tk()
root.title("Simulador Cuántico Profesional")
root.geometry("600x450")

def apply_gate_dialog():
    gate = simpledialog.askstring("Puerta Cuántica", "Ingrese puerta (H, X, Y, Z):")
    qubit = simpledialog.askinteger("Qubit", f"Ingrese número de qubit (0-{sim.num_qubits-1}):", minvalue=0, maxvalue=sim.num_qubits-1)
    if gate is not None and qubit is not None:
        sim.apply_gate(gate, qubit)
        messagebox.showinfo("Puerta aplicada", f"Puerta {gate.upper()} aplicada al qubit {qubit}")

def measure_qubit_dialog():
    qubit = simpledialog.askinteger("Medir Qubit", f"Ingrese número de qubit (0-{sim.num_qubits-1}):", minvalue=0, maxvalue=sim.num_qubits-1)
    if qubit is not None:
        result = sim.measure_qubit(qubit)
        messagebox.showinfo("Medición", f"Resultado de la medición: {result}")

def teleportation_dialog():
    sim.teleportation()
    messagebox.showinfo("Teleportación", "Teleportación cuántica realizada con animación")

def deutsch_dialog():
    def f_choice(x):
        return simpledialog.askinteger("Función f", f"Ingrese f({x})=0 o 1:", minvalue=0, maxvalue=1)
    sim.deutsch_algorithm(f_choice)
    messagebox.showinfo("Deutsch", "Algoritmo de Deutsch ejecutado")

def grover_dialog():
    n = simpledialog.askinteger("Grover", "Número de qubits (2-4):", minvalue=2, maxvalue=4)
    target = simpledialog.askinteger("Grover", f"Target (0-{2**n-1}):", minvalue=0, maxvalue=2**n-1)
    sim.grover_algorithm(n, target)
    messagebox.showinfo("Grover", f"Algoritmo de Grover ejecutado con {n} qubits, target={target}")

def animate_dialog():
    animate_bloch(sim.state_sequence)

def export_dialog():
    filename = filedialog.asksaveasfilename(defaultextension=".txt")
    if filename:
        sim.export_results(filename)

# Botones
tk.Button(root, text="Aplicar Puerta", command=apply_gate_dialog).pack(pady=5)
tk.Button(root, text="Medir Qubit", command=measure_qubit_dialog).pack(pady=5)
tk.Button(root, text="Teleportación Cuántica", command=teleportation_dialog).pack(pady=5)
tk.Button(root, text="Algoritmo Deutsch", command=deutsch_dialog).pack(pady=5)
tk.Button(root, text="Algoritmo Grover", command=grover_dialog).pack(pady=5)
tk.Button(root, text="Animar Qubits", command=animate_dialog).pack(pady=5)
tk.Button(root, text="Exportar Resultados", command=export_dialog).pack(pady=5)

root.mainloop()
